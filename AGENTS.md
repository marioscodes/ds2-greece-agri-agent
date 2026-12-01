# DS2 Hackathon — Greece Precision Agriculture AI Agent (`AGENTS.md`)

This file is the single source of truth for **all coding agents** working on this repository (**Claude Code**, **Codex**, and **Antigravity / `agy`**). `CLAUDE.md` is symlinked to this file.

## 1. Mission
Build a **preprocessing-first AI agent** on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS).
The system turns messy sensor telemetry into a trustworthy `obs_long` data product, a stripped-down mobile field view (`/mobile`), a live tool-planning agronomic agent over deterministic tools, and verifiable DS2 provenance.

## 2. Core Architectural Rules (Non-Negotiable)
1. **Deterministic Core + Live Tool-Planning Agent:**
   - All hygiene, sensor trust scoring, agronomic calculations, verdicts (`NO_WATER | CHECK_SENSOR | WATER`), numeric params (`when`, `mm`, `hours`, `eur`), and `fact_ids[]` are produced deterministically in Python + DuckDB (`services/preprocess/`).
   - **Pre-baked card phrasing:** Parcel `ActionCard` copy (`headline_en/el`, `spoken_brief_en/el`) is phrased at snapshot build time (with deterministic template fallback) and cache-locked by `card_skeleton_hash`; promote a bundle ONLY when localized copy, EN captions, and MP3 checksums all match the bundle media manifest.
   - **Live agentic loop ("Ask the Agronomist" via `POST /api/ask`):** Free-text questions invoke 1 bounded LLM tool-planner call executing at most 1 allowlisted tool from Person A's **3 deterministic tools** (`get_farm_status`, `get_parcel_diagnostics`, `simulate_irrigation_plan`) within a 3s deadline, rendering numbers directly from tool output, displaying the live tool trace, citing `fact_ids[]`, and refusing off-topic prompts gracefully. The LLM NEVER computes numbers or reads raw IoT dumps.
2. **Zero Wall-of-Text Mobile-First UX + Zero-Risk Audio:**
   - Lock **Concept 1 (Sunlight Field App)** — build ONLY **`/mobile`** (responsive mobile web field view) and **`/`** (2-state stage: **Stage** with Phone + collapsible X-Ray panel, and **Closing** slide; click controls only). Do NOT build `/desktop` or `/proto/*`.
   - Every parcel surfaces **3 fixed core KPIs** (`water_tank` as soil-tension reserve, `sensor_trust` A–D shield with `✓ / ⚠ / ✕`, `water_savings` vs. visible read-only declared baseline), sorted by `urgency_rank`.
   - `headline <= 8 words`; `spoken_brief` validated by character duration (~8s audio, stricter char limit for Greek).
   - **4 pre-rendered MP3s only** (hero + backup × EN/EL) with **live EN captions + animated waveform** bound to media playback time (keep EN transcript visible if playback fails).
   - Plain JSON HTTP endpoints under `/api/*` (no SSE streaming).
3. **`obs_long` Firewall & Wednesday 14:00 Full Contract Freeze:**
   - Freeze BOTH domain models (`Observation`, `QCFlag`, `SensorScorecard`, `CapabilityReport`, `KPIValue`, `GroundedFact`, `ActionCard`, `Provenance`, `Manifest`, `MediaManifest`) AND the canonical `/api/*` request/response/error shapes + Person A's Python adapter signatures on **Wednesday 14:00**, committing generated `frontend/src/types/contracts.ts` + full endpoint fixtures (`contracts/fixtures/*.json`) for BOTH hero narratives (`fault` and `trust_certificate`) plus edge states (missing data, Ask refusal/timeout, Verify unavailable/not-comparable).
   - Friday sandbox schema changes ONLY touch `services/ds2_ingest/` adapters + `services/ds2_ingest/schema_map.yaml` mapping into `obs_long`.
   - Store all timestamps in **UTC**; use `Europe/Athens` for UI display and pre-dawn (`[03:00, 05:00)`) grouping. Pin Python in `.python-version` and DuckDB in `uv.lock`.
4. **3 Distinct Honest Attribution Badges (Never Overload `ALIGNED`):**
   - `DS2-LIVE` — real DS2 endpoint actually called (shown only after a successful call, naming exact component & path)
   - `DS2-PATTERN` — local consumer-side companion following a DS2 architectural pattern
   - `METHOD-REF` — peer-reviewed agronomic/QC reference (max 2 citations shown on screen)
5. **Token Hygiene for Coding Agents:**
   - NEVER paste raw JSON/CSV data files into agent context. Always run `python scripts/profile_raw.py <file>` (`<2 KB` summary) first.
6. **Snapshot-First + Live DS2 QC Diff + Parquet Handoff:**
   - Never commit or hand off `.duckdb` binaries. Exchange Parquet snapshots + `handoff_manifest.json` (with checksums for all bundle artifacts) + `make db` / `make accept-handoff`.
   - Demo loads a verified snapshot by default (`DATA_SOURCE=fixtures|snapshot|live`) AND supports live DS2 verification via `POST /api/ds2/verify-live`: Person A's `verify_live()` owns the 1-retry / 5–10s timeout & circuit breaker, pulls hero probes over the snapshot's UTC comparison window with equal QC warm-up and QC version, diffs matching keys, and reports unmatched coverage (`comparable | not_comparable | unavailable`).

## 3. Rebalanced Repository Ownership (2-Person Parallel Workflow)
Person A owns all data, deterministic tools, precomputed grids, raw/cleaned verdict pairs, proof/closing stats, DCAT output, media manifest, and evals; Person B (Codex only) owns **~12 tight deliverables** across the UI + thin FastAPI layer:
- **Shared Contract (`contracts/`):** Person A leads; frozen **Wed 14:00**; committed `contracts.ts` + full `/api/*` fixtures; enforced by `make contract-check` & `pytest tests/test_contracts.py`.
- **Person A (Herdr max 2 active Friday lanes + Claude Code / `agy` / Codex):**
  - `mock_sandbox/` (seeded small generator + held-out `faults.json` + chaos switches + schema variants)
  - `services/ds2_ingest/` (adaptive auth, catalog discovery, `services/ds2_ingest/schema_map.yaml`, `verify_live()` with timeout/circuit breaker, Parquet snapshots, static DCAT-AP JSON-LD export)
  - `services/preprocess/` (DuckDB hygiene, `QCFlag`, `SensorScorecard`, Hargreaves + gated Open-Meteo cross-check, 3 deterministic tools `get_farm_status` / `get_parcel_diagnostics` / `simulate_irrigation_plan`, precomputed 3-stop `mm` slider grid, raw/cleaned verdict pair, proof/closing stats, rules engine, verifier, template + LLM phrasing + 4 cache-locked MP3s + `media_manifest.json`)
  - `evals/` (held-out 1-to-1 event-level fault regression P/R + independently adjudicated clean-data false events/probe-day + 10-item golden Q&A grounding check)
- **Person B (Codex only — ~12 focused items):**
  - `services/agent_api/` (thin FastAPI serving `/api/status`, `/api/parcels`, `/api/parcels/{id}`, live `POST /api/ask`, pass-through `POST /api/ds2/verify-live`, static `/api/audio/*` & `/api/ds2/*`)
  - `frontend/` (React + Vite + Tailwind + shadcn/ui + Recharts: `/mobile` Concept 1 + `/` 2-state Stage & Closing Slide)

## 4. Shared Custom Skills
Read the relevant skill in `.agents/skills/` before working in its domain:
- `.agents/skills/ds2-api-explorer/SKILL.md` — Auth, DS2 discovery, compact schema profiling.
- `.agents/skills/agri-preprocess-contract/SKILL.md` — `obs_long`, time-indexed Hampel/received-uplink QC, tension reserve Tank, gated ET₀, 3 tools, ActionCard skeleton.
- `.agents/skills/contract-sync-workflow/SKILL.md` — Wed 14:00 output-contract freeze, committed TS types, `uv.lock`, Parquet + `handoff_manifest.json` + `make accept-handoff`.
- `.agents/skills/demo-grounding-qa/SKILL.md` — Held-out fault regression, clean-data false-flag rate, 10-item golden Q&A, live diff test, Linux audio check, backup video check.

## 5. Git & Branching Conventions
- Keep `main` always runnable (`pytest` green).
- Short-lived branches: `feat/ds2-ingest`, `feat/preprocess`, `feat/agent-api`, `feat/frontend`, `feat/eval-qa`.
- Never commit `.env`, API keys, raw multi-MB datasets, or `.duckdb` binaries.
- Use `./scripts/export_to_hackathon_repo.sh <target-clone-dir>` for clean sanitized submission exports.
