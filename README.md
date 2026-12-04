# DS2 Greece Precision Agriculture AI Agent

[Hackathon submission](./docs/SUBMISSION.md) · [Marketplace publishing and sandbox deployment](./docs/MARKETPLACE.md)

A **preprocessing-first AI agent** built on the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (AgroNIT / DigiAgro DS).

## Architecture

- `services/ds2_ingest/` fetches AgroNIT records and verifies snapshot readings against live DS2.
- `services/preprocess/` builds the DuckDB `obs_long` data product, flags sensor faults, and produces verdicts and evidence for the deterministic tools.
- `services/agent_api/` serves the snapshot and handles English and Greek questions with an optional Gemini planner.
- `frontend/` provides the mobile field view at `/mobile` and the X-Ray evidence view at `/`.
- `contracts/` defines the shared schemas. `Dockerfile` packages the app. `charts/hackathon/greenchagrisense/` targets the DS2 sandbox, and `charts/agrisense-ds2/` is the generic standalone Helm chart.

## Quick Start

From the repository root, start the app with the included AgroNIT snapshot. The frontend build uses Node.js 22, as in the Docker image.

```bash
uv sync
npm --prefix frontend ci
npm --prefix frontend run build
DATA_SOURCE=snapshot SNAPSHOT_DIR=data/snapshots/latest uv run uvicorn services.agent_api.app:app --port 8000
```

Open `http://localhost:8000/` or `http://localhost:8000/mobile`. The bundled snapshot and deterministic English and Greek Ask answers work without keys. Verify Live in X-Ray's **DS2 verification** tab uses `DS2_TOKEN_SOIL_WEATHER`. Optional Gemini planner settings are `LLM_PROVIDER`, `LLM_API_KEY`, and `LLM_MODEL_MAIN` (evaluated model `gemini-3.5-flash-lite`).

Run `make test` for the test suite or `make snapshot-synthetic` to build an offline synthetic snapshot.

To fetch real AgroNIT data, set `DS2_TOKEN_SOIL_WEATHER` and
`DS2_TOKEN_IRRIGATION` in your local `.env` and run `make snapshot-real`.

To generate spoken briefs after building a snapshot, run
`uv run --with edge-tts python scripts/make_audio.py --engine edge-tts`.

## Data pipeline (Person A)

The real feed comes from the AgroNIT DS2 public dataplane. Each dataset has
its own token in `.env`, sent raw in the `Authorization` header.

- `make snapshot-real` fetches field and irrigation records and hourly telemetry for 1–15 July 2025 (end date exclusive), then builds the four-parcel snapshot.
- `make snapshot-synthetic` builds the seeded demo snapshot offline.
- `make audio` generates spoken briefs from the latest snapshot.

On peach parcel O11.1, probe #24 stayed at its dry ceiling for 99.4% of
7,393 hourly readings from 1 April 2024 onward, across 11 irrigations
totalling 784.2 mm. QC changes the raw `WATER` verdict to `CHECK_SENSOR`.

Hourly means lack uplink IDs, so QC detects outages from gaps and flags flat
runs without packet-level confirmation. Fields assigned to the same gateway
and node share readings from one physical sensor. See the [data findings](./docs/DATA_FINDINGS.md).

## Exporting Cleanly to the Official Hackathon Repo
When ready to transfer code to the official DS2 Hackathon submission repository:
```bash
./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone
```
This runs a secret scan and exports a clean tracked snapshot via `git archive` (no `.env`, no raw caches, no private commit history).
