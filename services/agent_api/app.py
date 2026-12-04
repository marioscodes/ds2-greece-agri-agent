"""HTTP adapter for the field views and the existing deterministic tools."""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from contracts.models import (
    AskRequest,
    AskResponse,
    ErrorResponse,
    HealthResponse,
    Parcel,
    ParcelsResponse,
    StatusResponse,
    VerifyLiveResponse,
)
from services.agent_api.planner import answer
from services.ds2_ingest.client import load_env
from services.preprocess import tools
from services.preprocess.store import DDL, connect

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def parquet_path() -> Path:
    return tools.bundle_path().parent / "obs_long.parquet"


@asynccontextmanager
async def lifespan(_: FastAPI):
    tools.load_bundle()
    with connect() as connection:
        if os.getenv("DATA_SOURCE", "fixtures") == "fixtures":
            connection.execute(DDL)
        else:
            connection.execute("CREATE OR REPLACE TABLE obs_long AS SELECT * FROM read_parquet(?)", [str(parquet_path())])
        yield


def create_app() -> FastAPI:
    load_env()
    api = FastAPI(title="AgriSense DS2", root_path=os.getenv("APP_BASE_PATH", "").rstrip("/"), lifespan=lifespan)

    @api.exception_handler(StarletteHTTPException)
    async def api_error(request: Request, exc: StarletteHTTPException):
        path = request.scope["path"].removeprefix(request.scope.get("root_path", ""))
        if exc.status_code in (400, 404) and path.startswith("/api/"):
            return JSONResponse(
                ErrorResponse(error="not_found" if exc.status_code == 404 else "bad_request",
                              message=str(exc.detail)).model_dump(), status_code=exc.status_code
            )
        return await http_exception_handler(request, exc)

    @api.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse(
            ErrorResponse(error="bad_request", message="The request does not match the API contract.").model_dump(),
            status_code=400,
        )

    @api.get("/healthz")
    def health() -> HealthResponse:
        manifest = tools.load_bundle().manifest
        return HealthResponse(
            status="ok", contract_version=manifest.contract_version, bundle_version=manifest.bundle_version
        )

    @api.get("/api/status")
    def status() -> StatusResponse:
        bundle = tools.load_bundle()
        return StatusResponse(
            manifest=bundle.manifest,
            capability_report=bundle.capability_report,
            provenance=bundle.provenance,
            citations=bundle.citations,
            proof_stats=bundle.proof_stats,
        )

    @api.get("/api/parcels")
    def parcels() -> ParcelsResponse:
        farm = tools.get_farm_status()
        return ParcelsResponse(demo_clock_utc=farm.demo_clock_utc, parcels=farm.parcels)

    @api.get("/api/parcels/{parcel_id}")
    def parcel(parcel_id: str) -> Parcel:
        match = next((p for p in tools.load_bundle().parcels if p.parcel_id == parcel_id), None)
        if match is None:
            raise HTTPException(404, "Parcel not found")
        return match

    @api.get("/api/audio/{filename}")
    def audio(filename: str) -> FileResponse:
        if not any(
            clip.audio_path in (f"api/audio/{filename}", f"./api/audio/{filename}")
            for p in tools.load_bundle().parcels
            for clip in p.card.audio
        ):
            raise HTTPException(404, "Audio not found")
        path = tools.bundle_path().parent / "audio" / filename
        if not path.is_file():
            raise HTTPException(404, "Audio not found")
        return FileResponse(path, media_type="audio/mpeg")

    @api.post("/api/ask")
    async def ask(request: AskRequest) -> AskResponse:
        if not request.question.strip():
            raise HTTPException(400, "Question cannot be blank")
        return await answer(request)

    @api.post("/api/plain")
    async def plain(body: dict) -> dict:
        from services.agent_api.planner import plain_texts

        texts = body.get("texts")
        locale = body.get("locale")
        if (not isinstance(texts, list) or len(texts) > 60 or locale not in ("en", "el")
                or not all(isinstance(t, str) and 0 < len(t) <= 400 for t in texts)):
            raise HTTPException(400, "texts: up to 60 strings of 1-400 chars; locale: en|el")
        rewritten, mode = await plain_texts(texts, locale)
        return {"texts": rewritten, "mode": mode}

    @api.post("/api/ds2/verify-live")
    def verify() -> VerifyLiveResponse:
        from services.ds2_ingest.verify_live import verify_live

        return verify_live()

    @api.get("/api/ds2/clean.parquet")
    def cleaned_observations() -> FileResponse:
        path = parquet_path()
        if not path.is_file():
            raise HTTPException(404, "Cleaned observations are not available for this bundle")
        return FileResponse(path, media_type="application/vnd.apache.parquet", filename="obs_long.parquet")

    @api.get("/", include_in_schema=False)
    @api.get("/mobile", include_in_schema=False)
    def frontend() -> FileResponse:
        index = DIST / "index.html"
        if not index.is_file():
            raise HTTPException(503, "Build the frontend with npm run build in frontend/")
        return FileResponse(index)

    api.mount("/assets", StaticFiles(directory=DIST / "assets", check_dir=False), name="assets")
    return api


app = create_app()
