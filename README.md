# DS2 Greece Precision Agriculture AI Agent

A **preprocessing-first AI agent** built on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS).

## Core Principle
Raw IoT sensor feeds (gaps, flatlined probes, unit drift, mixed timestamps) break naive LLM wrappers. This project places a **deterministic Python + DuckDB preprocessing & data-quality layer** (`DINS`/`CUR`/`DDT`-aligned) between the DS2 data space APIs and a fast, grounded runtime AI agent—translating raw telemetry into plain-word, verifiable actions in **English & Greek**.

## Architecture
- `contracts/` — Shared Pydantic v2 schemas, DuckDB DDL, OpenAPI spec, and capability flags.
- `mock_sandbox/` — Local FastAPI DS2 sandbox mock with realistic messy Thessaly/AgroNIT datasets for pre-hackathon E2E testing.
- `services/ds2_ingest/` — Adaptive DS2 client (Keycloak JWT / Basic Auth), catalog discovery (`CAT`), schema profiler, live-first + atomic snapshot fallback.
- `services/preprocess/` — Deterministic data hygiene, sensor fault detection (`SensorQualityScorecard`), capability-gated agronomic KPIs ($ET_0$, VPD, GDD, moisture dry-down, WUE), and 3-tier context builder (`L0` briefs + `L1` DuckDB views + `L2` glossary).
- `services/agent_api/` — FastAPI SSE backend + tool-calling AI agent + numeric citation verifier.
- `frontend/` — React + Vite + Tailwind (TypeScript) demo interface (Raw vs. Preprocessed split view, Glass-Box DS2 lineage drawer, What-If irrigation simulator, bilingual EN/EL farmer briefing card).
- `evals/` — Automated grounding, latency, and fallback verification suite.

## Parallel Team Workflow
See [AGENTS.md](./AGENTS.md) and `.agents/skills/` for ownership boundaries, Herdr multi-worktree orchestration, and Codex sync rules.

## Exporting Cleanly to the Official Hackathon Repo
When ready to transfer code to the official DS2 Hackathon submission repository:
```bash
./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone
```
This runs a secret scan and exports a clean tracked snapshot via `git archive` (no `.env`, no raw caches, no private commit history).
