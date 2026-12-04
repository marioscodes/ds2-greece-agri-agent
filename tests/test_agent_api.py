import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from contracts.models import AskResponse
from scripts.eval_ask import check_response, read_questions
from services.agent_api import planner
from services.agent_api.app import create_app
from services.preprocess import tools


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_SOURCE", "snapshot")
    monkeypatch.setenv("SNAPSHOT_DIR", "data/snapshots/latest")
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "test.duckdb"))
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    tools.load_bundle.cache_clear()
    try:
        with TestClient(create_app(), root_path="/agrisense") as client:
            yield client
    finally:
        tools.load_bundle.cache_clear()


def test_snapshot_routes(client):
    health = client.get("/agrisense/healthz").json()
    status = client.get("/agrisense/api/status").json()
    assert health["bundle_version"] == status["manifest"]["bundle_version"]
    assert client.get("/agrisense/api/parcels/O11.1").json()["card"]["verdict"] == "CHECK_SENSOR"
    assert client.get("/agrisense/api/parcels").json()["parcels"]
    assert client.get("/agrisense/api/unknown").json()["error"] == "not_found"
    audio = client.get("/agrisense/api/audio/O11.1_el.mp3", headers={"Range": "bytes=0-63"})
    assert audio.status_code == 206 and len(audio.content) == 64
    parquet = client.get("/agrisense/api/ds2/clean.parquet")
    assert parquet.status_code == 200 and parquet.content[:4] == b"PAR1"


@pytest.mark.parametrize("case", read_questions(), ids=lambda case: case["id"])
def test_bilingual_ask(client, case):
    response = client.post("/api/ask", json={"question": case["question"], "locale": case["locale"]})
    assert response.status_code == 200
    errors = check_response(
        case, AskResponse.model_validate(response.json()), tools.load_bundle(),
        response.elapsed.total_seconds() * 1000, "deterministic_fallback",
    )
    assert errors == []


@pytest.mark.parametrize("question", [
    "Should I water parcel X99.1?",
    "Should I water the banana?",
    "Χρειάζεται πότισμα η μπανάνα;",
])
def test_ask_clarifies_an_unknown_target_despite_the_open_parcel(client, monkeypatch, question):
    def unexpected_tool(*_):
        pytest.fail("An unknown target called a parcel tool")

    monkeypatch.setattr(tools, "get_parcel_diagnostics", unexpected_tool)
    payload = client.post("/api/ask", json={"question": question, "parcel_id": "O11.1"}).json()
    assert payload["status"] == "clarification"
    assert payload["tool_call"] is None and payload["clarification_options"]


def test_ask_contextual_hint_and_bilingual_farm_priority(client):
    parcel = client.post("/api/ask", json={
        "question": "Do I need to water this parcel tonight?", "parcel_id": "O11.1",
    }).json()
    assert parcel["tool_call"]["args"]["parcel"] == "O11.1"

    farm = client.post("/api/ask", json={
        "question": "Ποιο αγροτεμάχιο χρειάζεται πότισμα πρώτο;", "parcel_id": "O11.1",
    }).json()
    assert farm["status"] == "answered" and farm["tool_call"]["name"] == "get_farm_status"


def test_ask_clarification_round_trip_keeps_the_simulation_dose(client):
    first = client.post("/api/ask", json={
        "question": "Simulate 25.5 mm on peach or wine grape", "parcel_id": "O11.1",
    }).json()
    assert first["status"] == "clarification" and len(first["clarification_options"]) == 2

    selected = client.post("/api/ask", json={
        "question": "Simulate 25.5 mm on Z1.1 or Z1.1", "parcel_id": "Z1.1",
    }).json()
    assert selected["status"] == "answered"
    assert selected["tool_call"]["name"] == "simulate_irrigation_plan"
    assert selected["tool_call"]["args"] == {"parcel": "Z1.1", "planned_mm": "25.5"}


@pytest.mark.parametrize(("provider_action", "mode", "reason"), [
    ("accept", "llm", None),
    ("wrong_tool", "deterministic_fallback", "invalid_args"),
    ("timeout", "deterministic_fallback", "timeout"),
    ("rate_limit", "deterministic_fallback", "rate_limit"),
])
def test_planner_runs_at_most_one_grounded_tool(client, monkeypatch, provider_action, mode, reason):
    calls = []
    farm_status = tools.get_farm_status

    def counted_tool():
        calls.append("get_farm_status")
        return farm_status()

    async def model(*_):
        if provider_action == "timeout":
            raise TimeoutError
        if provider_action == "rate_limit":
            request = httpx.Request("POST", "https://generativelanguage.googleapis.com")
            raise httpx.HTTPStatusError("Rate limited", request=request, response=httpx.Response(429))
        return "get_parcel_diagnostics" if provider_action == "wrong_tool" else "get_farm_status"

    monkeypatch.setenv("LLM_API_KEY", "local-test-value")
    monkeypatch.setattr(planner, "gemini_tool", model)
    monkeypatch.setattr(tools, "get_farm_status", counted_tool)
    payload = client.post("/api/ask", json={"question": "Which fields need attention?"}).json()
    assert payload["planner_mode"] == mode and payload["fallback_reason"] == reason
    assert payload["status"] == "answered" and payload["fact_ids"]
    assert calls == ["get_farm_status"]


def test_gemini_request_is_limited_to_the_question_and_allowlist(client, monkeypatch):
    real_client = httpx.AsyncClient
    question = "Which fields need attention?"

    def generate(request):
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.headers["x-goog-api-key"] == "local-test-value"
        body = json.loads(request.content)
        assert body["contents"] == [{"role": "user", "parts": [{"text": question}]}]
        assert set(body["generationConfig"]["responseSchema"]["properties"]["tool"]["enum"]) == {
            "get_farm_status", "get_parcel_diagnostics", "simulate_irrigation_plan",
        }
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [
            {"text": '{"tool":"get_farm_status"}'},
        ]}}]})

    def mock_client(**kwargs):
        return real_client(transport=httpx.MockTransport(generate), **kwargs)

    monkeypatch.setenv("LLM_API_KEY", "local-test-value")
    monkeypatch.setattr(planner.httpx, "AsyncClient", mock_client)
    response = client.post("/api/ask", json={"question": question}).json()
    assert response["planner_mode"] == "llm" and response["fact_ids"]


def test_bad_request_and_verify_passthrough(client, monkeypatch):
    from services.ds2_ingest import verify_live as verifier
    from contracts.models import VerifyLiveResponse

    fixture = Path("contracts/fixtures/api/verify_live_unavailable.json").read_text(encoding="utf-8")
    expected = VerifyLiveResponse.model_validate_json(fixture)
    monkeypatch.setattr(verifier, "verify_live", lambda: expected)
    error = client.post("/api/ask", json={"question": "  "})
    assert error.status_code == 400 and error.json()["error"] == "bad_request"
    assert VerifyLiveResponse.model_validate(client.post("/api/ds2/verify-live").json()) == expected
