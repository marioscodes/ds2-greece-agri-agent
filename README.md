# Greench

**Trustworthy irrigation advice from DS2 sensor data, with an AI agronomist that explains it in plain English or Greek.**
Team Greench · DS2 Hackathon 2026 · Greece Precision Agriculture pilot (AgroNIT, Thessaly)

[Submission brief](./docs/SUBMISSION.md) · [Marketplace and sandbox deployment](./docs/MARKETPLACE.md) · [Data findings](./docs/DATA_FINDINGS.md)

## What it does

Farm sensors fail quietly. A soil probe stuck at its dry maximum looks exactly like a field that needs water, so raw data would tell the farmer to irrigate a field that is fine.
Greench checks the sensors first, then gives one clear action per field.

- **Sensor checks before advice:** stuck values, impossible readings, data gaps, spikes, and probes that do not react to watering are flagged. A faulty sensor turns the advice into **Check the sensor** instead of a false **Water**.
- **One action per field:** *Water 25 mm before dawn*, *No need to water*, or *Check the sensor*, plus a farm overview ranked by urgency.
- **AI agronomist (Gemini):** answers questions and follow-ups (“why not today?”, “how much?”, “and the peaches?”) in plain English or Greek and handles greetings and small talk. Python and DuckDB compute every number; Gemini only chooses the tool and words the answer. A guard rejects any answer containing a number that is not in the checked data, and the app falls back to built-in answers without a key.
- **Plain language:** technical labels are reworded for farmers on the fly by Gemini, with the built-in wording as the fallback.
- **Live DS2 check:** fetches recent readings from the DS2 data service and confirms they match the saved data (shown with a `DS2-LIVE` badge only after success).
- **Two views:** a phone field view at `/mobile` and a desktop view at `/` with the phone, evidence chart, sensor health, readings, field setup, farm overview and data sources.

The demo uses real AgroNIT data up to **15 July 2025** for three fields: peach **O11.1** (probe #24 stuck at 200 kPa → check the sensor), wine grape **Z1.1** (water 25 mm before dawn) and potato **D3.1** (no water needed).

## Quick start

```bash
uv sync
npm --prefix frontend ci
npm --prefix frontend run build
DATA_SOURCE=snapshot SNAPSHOT_DIR=data/snapshots/latest uv run uvicorn services.agent_api.app:app --port 8000
```

Open `http://localhost:8000/` (desktop) or `http://localhost:8000/mobile` (phone). Everything works without keys. Optional settings in `.env`:

| Variable | Enables |
|---|---|
| `LLM_PROVIDER=gemini`, `LLM_API_KEY`, `LLM_MODEL_MAIN` (`gemini-3.5-flash-lite`) | AI agronomist and on-the-fly plain wording |
| `DS2_TOKEN_SOIL_WEATHER` | Live DS2 check |

Run `make test` for the test suite and `make final-check` for the full pre-submission check.

## Docker and DS2 Marketplace

```bash
docker build -t greench:0.1.0 .
docker run -p 8000:8000 greench:0.1.0
```

The container listens on port 8000, runs as a non-root user and works on a read-only filesystem. The sandbox Helm chart is `charts/hackathon/greench/` (`app.name: greenchcomponent1`, expected URL `https://greenchcomponent1.hackathon.ds2.icelab.cloud`). See [MARKETPLACE.md](./docs/MARKETPLACE.md).

## Architecture

- `services/ds2_ingest/` fetches AgroNIT records and runs the live DS2 check.
- `services/preprocess/` builds the DuckDB `obs_long` data product, runs the sensor checks and produces verdicts and facts for the three deterministic tools.
- `services/agent_api/` serves the API (`/api/status`, `/api/parcels`, `/api/ask`, `/api/plain`, `/api/ds2/verify-live`) and the Gemini planner.
- `frontend/` is the React app.
- `contracts/` holds the shared schemas (`make contracts` regenerates the TypeScript types).

## Data notes

- `make snapshot-real` fetches AgroNIT field, irrigation and hourly telemetry for 1–15 July 2025 (needs `DS2_TOKEN_SOIL_WEATHER` and `DS2_TOKEN_IRRIGATION`) and builds the three-field snapshot. `make snapshot-synthetic` builds an offline demo snapshot.
- On peach field O11.1, probe #24 sat at its dry maximum for 99.4% of 7,393 hourly readings from 1 April 2024, through 11 irrigations totalling 784.2 mm. The same probe serves 18 fields.
- Hourly means lack uplink IDs, so outages are detected from gaps. Details in [DATA_FINDINGS.md](./docs/DATA_FINDINGS.md).

## Export to the official hackathon repo

```bash
./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone
```

This runs a secret scan and exports a clean tracked snapshot (no `.env`, no raw caches, no history).
