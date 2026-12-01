# DS2 Hackathon — Greece Precision Agriculture AI Agent (`AGENTS.md`)

This file is the single source of truth for **all coding agents** working on this repository (**Claude Code**, **Codex**, and **Antigravity / `agy`**). `CLAUDE.md` is symlinked to this file.

## 1. Mission
Build a **preprocessing-first AI agent** on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS).
The agent cleans messy sensor telemetry into a trustworthy `obs_long` data product + deterministic micro-actions (English + Greek, with pre-rendered audio) and full DS2 provenance.

## 2. Core Architectural Rules (Non-Negotiable)
1. **Preprocessing First — Deterministic Skeleton, LLM Phrasing Only:**
   - All hygiene, sensor trust scoring, agronomic calculations, verdicts (`NO_WATER | CHECK_SENSOR | WATER`), numeric params (`when`, `mm`, `hours`, `eur`), and `fact_ids[]` are produced deterministically in Python + DuckDB (`services/preprocess/`).
   - The runtime LLM NEVER receives raw IoT dumps and NEVER invents numbers or verdicts—it ONLY phrases `headline_en/el` and `spoken_brief_en/el` from the deterministic `ActionCard` skeleton, with a deterministic template string fallback.
2. **Zero Wall-of-Text Mobile-First UX + Zero-Risk Audio:**
   - Center the product around a **real mobile-first Farmer Field App (`/mobile`)** rendered live inside a phone frame on the 1080p stage view (`/`) alongside a synced **DS2 & Preprocessing X-Ray** panel (see [docs/MOBILE_UI_PLAN.md](docs/MOBILE_UI_PLAN.md)).
   - Every parcel surfaces **3 fixed core KPIs** (`water_tank`, `sensor_trust`, `water_savings`), sorted by `urgency_rank` (`stress_radar` is conditional stretch if VPD/RH exists).
   - `headline <= 8 words`; `spoken_brief` validated by character duration (~8s audio, stricter char limit for Greek).
   - Audio uses **pre-rendered cached TTS MP3s** per card (no live browser STT/Web Speech mic fragility).
   - Plain JSON HTTP endpoints (no SSE streaming needed for <=25-word cards).
   - Technical proof lives in the synced X-Ray / 1-click **"DS2 Proof"** drawer, never as inline farmer prose.
3. **`obs_long` Firewall & Thursday Output-Contract Freeze:**
   - Output `contracts/` (`Observation`, `QCFlag`, `SensorScorecard`, `CapabilityReport`, `KPIValue`, `GroundedFact`, `ActionCard`, `Provenance`) are single-source-of-truth Pydantic v2 models frozen on **Thursday**, auto-generating JSON Schema + TypeScript types + golden fixtures (`contracts/fixtures/*.json`).
   - Friday sandbox schema changes ONLY touch `services/ds2_ingest/` adapters + `schema_map.yaml` mapping into `obs_long`.
4. **Honest DS2 Attribution (`real | aligned`):**
   - Only claim DS2 modules we actually call live; explicitly label local companion implementations as `aligned` in `Provenance` and UI badges. Never mimic uncalled modules (`PAE`/`DRM`) as live API calls.
5. **Token Hygiene for Coding Agents:**
   - NEVER paste raw JSON/CSV data files into agent context. Always run `python scripts/profile_raw.py <file>` (`<2 KB` summary) first.
6. **Snapshot-First Demo with Live Proof + Parquet Handoff:**
   - Never commit or hand off `.duckdb` binaries. Exchange Parquet snapshots + `make db` to rebuild DuckDB deterministically in seconds.
   - Demo runs off a verified fresh snapshot by default (`cached_snapshot` clearly labelled) with an explicit live DS2 call trigger in the DS2 Proof drawer, circuit breaker, and pre-recorded backup video.

## 3. Rebalanced Repository Ownership (2-Person Parallel Workflow)
Person A owns all data, deterministic tools, and evaluation; Person B (Codex only) focuses almost entirely on the judge-facing UI + thin FastAPI wrapper:
- **Shared Contract (`contracts/`):** Person A leads; frozen Thursday; auto-generates TS types + golden fixtures; validated by `pytest tests/test_contracts.py`.
- **Person A (Herdr max 2 active worker lanes + Claude Code / `agy` / Codex):**
  - `mock_sandbox/` (seeded small generator + `faults.json` ground truth + chaos switches + schema variants)
  - `services/ds2_ingest/` (adaptive auth, catalog discovery, `schema_map.yaml`, Parquet snapshots, DCAT cleaned dataset export)
  - `services/preprocess/` (DuckDB hygiene, `QCFlag`, `SensorScorecard`, Hargreaves + Open-Meteo cross-check, 3 deterministic tools `get_farm_status` / `get_parcel_diagnostics` / `simulate_irrigation_plan`, rules engine, verifier)
  - `evals/` (fault-injection precision/recall + 10-item golden Q&A grounding check)
- **Person B (Codex only):**
  - `services/agent_api/` (thin FastAPI layer calling Person A's library + 1 LLM phrasing call + cached TTS)
  - `frontend/` (React + Vite + Tailwind + shadcn/ui + Recharts consuming generated TS types + golden fixtures)

## 4. Shared Custom Skills
Read the relevant skill in `.agents/skills/` before working in its domain:
- `.agents/skills/ds2-api-explorer/SKILL.md` — Auth, DS2 discovery, compact schema profiling.
- `.agents/skills/agri-preprocess-contract/SKILL.md` — `obs_long`, `QCFlag`, `SensorScorecard`, deterministic rules engine, Parquet + `make db`.
- `.agents/skills/contract-sync-workflow/SKILL.md` — Thursday output-contract freeze, TS codegen, Person A (2 Herdr lanes) ↔ Person B (Codex) sync.
- `.agents/skills/demo-grounding-qa/SKILL.md` — Precision/recall evals, 10-item golden Q&A, latency, fallback, backup video check.

## 5. Git & Branching Conventions
- Keep `main` always runnable (`pytest` green).
- Short-lived branches: `feat/ds2-ingest`, `feat/preprocess`, `feat/agent-api`, `feat/frontend`, `feat/eval-qa`.
- Never commit `.env`, API keys, raw multi-MB datasets, or `.duckdb` binaries.
- Use `./scripts/export_to_hackathon_repo.sh <target-clone-dir>` for clean sanitized submission exports.
