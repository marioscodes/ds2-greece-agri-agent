# DS2 Greece Precision Agriculture AI Agent

A **preprocessing-first AI agent** built on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS).

## Core Principle
Raw IoT sensor feeds (gaps, flatlined probes, unit drift, mixed timestamps) break naive LLM wrappers. This project places a **deterministic Python + DuckDB preprocessing & data-quality layer** (`DINS`/`CUR`/`DDT`-aligned) between the DS2 data space APIs and a fast, grounded runtime AI agent—translating raw telemetry into plain-word, verifiable actions in **English & Greek**.

## Architecture & Docs
- [docs/FRIDAY_PLAN.md](./docs/FRIDAY_PLAN.md) — Locked Friday Battle Plan (v3), AgroNIT/DigiAgro data profile (Watermark `kPa` + BME280 + optional yield), and unknown-data contingencies.
- [docs/MOBILE_UI_PLAN.md](./docs/MOBILE_UI_PLAN.md) — Mobile-First Farmer App (`/mobile`) + Synced DS2 X-Ray Stage View (`/`) and 3 prototype concepts to explore.
- [docs/SCIENCE_AND_PRESENTATION.md](./docs/SCIENCE_AND_PRESENTATION.md) — Peer-reviewed preprocessing methods (ISMN, WMO, Shock/Watermark, FAO-56, Larissa Hargreaves, Greek RDI, Biggs-Northover/Magarey) and evidence-backed 3-layer visual presentation grammar.
- `contracts/` — Shared Pydantic v2 schemas (frozen Thursday) → generated TS types + golden fixtures.
- `mock_sandbox/` — Local FastAPI DS2 sandbox mock with seeded Thessaly/AgroNIT faults + `faults.json` ground truth + chaos switches.
- `services/ds2_ingest/` — Adaptive DS2 client, `schema_map.yaml` (`scale/offset/invert`), Parquet snapshots, and DCAT cleaned dataset export.
- `services/preprocess/` — DuckDB hygiene (`obs_long`, `QCFlag`, `SensorScorecard`), Hargreaves + Open-Meteo cross-check, 3 deterministic tools, rules engine, and verifier.
- `services/agent_api/` — Thin FastAPI wrapper calling `services/preprocess/` + 1-call LLM phrasing + cached TTS MP3s.
- `frontend/` — React + Vite + Tailwind + shadcn/ui + Recharts (TypeScript) mobile-first farmer UI + synced DS2 X-Ray stage view.
- `evals/` — Fault-injection precision/recall + 10-item golden Q&A grounding verification.

## Parallel Team Workflow
See [AGENTS.md](./AGENTS.md) and `.agents/skills/` for ownership boundaries, Herdr multi-worktree orchestration, and Codex sync rules.

## Exporting Cleanly to the Official Hackathon Repo
When ready to transfer code to the official DS2 Hackathon submission repository:
```bash
./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone
```
This runs a secret scan and exports a clean tracked snapshot via `git archive` (no `.env`, no raw caches, no private commit history).
