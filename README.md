# DS2 Greece Precision Agriculture AI Agent

A **preprocessing-first AI agent** built on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS).

## Core Principle
Raw IoT sensor feeds (gaps, flatlined probes, unit drift, mixed timestamps) break naive LLM wrappers. This project places a **deterministic Python + DuckDB preprocessing & data-quality layer** (`DS2-PATTERN`) between the DS2 data space APIs and a fast, grounded runtime AI agent—translating raw telemetry into plain-word, verifiable actions in **English & Greek**.

## Architecture & Docs
- [AGENTS.md](./AGENTS.md) §0 — **Friday MVP scope, cut list and 2-person split (overrides everything else).**
- [docs/FRIDAY_PLAN.md](./docs/FRIDAY_PLAN.md) — Friday runbook (v7 — MVP), video storyboard; hard deadline **17:30 CET / 18:30 EET**.
- [docs/MOBILE_UI_PLAN.md](./docs/MOBILE_UI_PLAN.md) — Concept 1 (*Sunlight Field App*) `/mobile` mobile web view + `/` Phone & collapsible X-Ray Split (~10 focused deliverables for Person B).
- [docs/SCIENCE_AND_PRESENTATION.md](./docs/SCIENCE_AND_PRESENTATION.md) — Red-team-hardened preprocessing methods (time-indexed Hampel, received-uplink stuck/outage check, Watermark tension reserve, span-gated Larissa Hargreaves + Open-Meteo, Playán sprinkler/drip rules) and 3-badge (`DS2-LIVE` / `DS2-PATTERN` / `METHOD-REF`) visual grammar.
- `contracts/` — **Frozen** Pydantic v2 domain + `/api/*` schemas (`models.py`, frozen **Fri 10:15 EET**) → generated `frontend/src/types/contracts.ts` + worked fixtures in `contracts/fixtures/`.
- `services/preprocess/tools.py` — The 3 deterministic tools (frozen signatures; run on the fixture today).
- `mock_sandbox/` *(planned)* — Local FastAPI DS2 sandbox mock with seeded Thessaly/AgroNIT faults + held-out `faults.json` + chaos switches.
- `services/ds2_ingest/` *(planned)* — Adaptive DS2 client, `services/ds2_ingest/schema_map.yaml` (`scale/offset/invert`), `verify_live()` QC diff, Parquet snapshots, and static DCAT-AP JSON-LD export.
- `services/preprocess/` *(planned)* — DuckDB hygiene (`obs_long`, `QCFlag`, `SensorScorecard`), gated Hargreaves + Open-Meteo, 3 deterministic tools, precomputed 3-stop `mm` slider grid, rules engine, verifier, and 4 cache-locked MP3s + `media_manifest.json`.
- `services/agent_api/` *(planned)* — Thin FastAPI wrapper serving `/healthz`, `/api/*`, live `POST /api/ask` (with zero-key deterministic fallback for IDT deploy), pass-through `POST /api/ds2/verify-live`, static `/api/audio/*` + `/api/ds2/*`, and built `frontend/dist` SPA.
- `frontend/` *(planned)* — React + Vite + Tailwind + shadcn/ui + Recharts (TypeScript): `/mobile` (Concept 1) + `/` Phone + collapsible X-Ray Split Stage.
- `charts/agrisense-ds2/` + `Dockerfile` *(planned)* — Single-container `linux/amd64` non-root image + Helm v3 chart for DS2 Portal Marketplace / IDT Kubernetes deployment (+15 bonus pts).
- `evals/` *(planned)* — Held-out 1-to-1 event-level fault regression, clean-data false-event rate, and 20-item diverse EN/EL Q&A grounding verification (LLM + zero-key fallback).

## Quick Start
```bash
uv sync
make test
make snapshot-synthetic
```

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

On peach parcel O11.1, the probe stayed pinned at 200 kPa despite 94 mm of
irrigation on 4 July 2025. QC flags `AIR_GAP` and the card says `CHECK_SENSOR`.

The telemetry contains hourly means and lacks uplink IDs, so the
received-uplink stuck-vs-outage test is unavailable. Fields using the same
gateway and node share readings from one physical sensor.

## Parallel Team Workflow
See [AGENTS.md](./AGENTS.md) and `.agents/skills/` for ownership boundaries, Herdr multi-worktree orchestration, and Codex sync rules.

## Exporting Cleanly to the Official Hackathon Repo
When ready to transfer code to the official DS2 Hackathon submission repository:
```bash
./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone
```
This runs a secret scan and exports a clean tracked snapshot via `git archive` (no `.env`, no raw caches, no private commit history).
