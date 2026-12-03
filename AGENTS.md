# DS2 Hackathon — Greece Precision Agriculture AI Agent (`AGENTS.md`)

This file is the single source of truth for **all coding agents** working on this repository (**Claude Code**, **Codex**, and **Antigravity / `agy`**). `CLAUDE.md` is symlinked to this file.

## 1. Mission
Build a **preprocessing-first AI agent** on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS).
The system turns messy sensor telemetry into a trustworthy `obs_long` data product, a stripped-down mobile field view (`/mobile`), a live tool-planning agronomic agent over deterministic tools, and verifiable DS2 provenance.

## 2. Core Architectural Rules (Non-Negotiable)
1. **Deterministic Core + Single Executable `POST /api/ask` Contract:**
   - All hygiene, sensor trust scoring, agronomic calculations, verdicts (`NO_WATER | CHECK_SENSOR | WATER`), numeric params (`when`, `mm`, `hours`, `eur`), and `fact_ids[]` are produced deterministically in Python + DuckDB (`services/preprocess/`).
   - **Pre-baked card phrasing:** Parcel `ActionCard` copy (`headline_en/el`, `spoken_brief_en/el`) is phrased at snapshot build time (with deterministic template fallback) and bound in `media_manifest.json` by `card_skeleton_hash`, `final_spoken_text`, `locale`, `caption_en`, `duration_s`, and MP3 `sha256`—promote a bundle ONLY when all match.
   - **Live agentic loop (`POST /api/ask`):** Wire **one** configured LLM provider initially alongside a **mandatory bilingual (EN/EL) deterministic intent/entity fallback** (`planner_mode: "llm" | "deterministic_fallback"`). Enforce **one 3.0s total wall-clock budget** across routing, tool execution, and rendering (reserving fallback budget on invalid key, timeout, rate limit, or invalid args), validate before execution, and cap execution at **1 allowlisted tool** (`get_farm_status` including comparison fields, `get_parcel_diagnostics` resolving ID/name/crop/Greek accents, `simulate_irrigation_plan` accepting any finite `0–100 mm` including Greek decimal comma `25,5` and emitting deterministic `fact_ids` for inputs & outputs). Handle unknown/ambiguous parcel, missing data, out-of-range dose, and off-topic refusal cleanly. The LLM NEVER computes numbers or reads raw IoT dumps.
2. **Zero Wall-of-Text Mobile-First UX + Video-Ready Presentation:**
   - Lock **Concept 1 (Sunlight Field App)** — build ONLY **`/mobile`** (responsive mobile web field view) and **`/`** (Phone frame + collapsible X-Ray panel; click controls only). Do NOT build `/desktop`, `/proto/*`, in-app Closing Slide, or Cloudflare QR tunnels.
   - Every parcel surfaces **3 fixed core KPIs** (`water_tank` as soil-tension reserve, `sensor_trust` A–D shield with `✓ / ⚠ / ✕`, `water_savings` as signed scenario difference over named area & horizon), sorted by `urgency_rank`.
   - `headline <= 8 words`; `spoken_brief` validated by character duration (~8s audio, stricter char limit for Greek).
   - **4 pre-rendered MP3s only** (hero + backup × EN/EL; other parcels display text transcript without 🔊) with whole-clip EN captions + animated waveform (transcript stays visible if playback fails).
   - Plain JSON HTTP endpoints under `/api/*` (no SSE streaming), plus `GET /healthz` and `GET /docs`.
3. **`obs_long` Firewall & Thursday 14:30 Contract Freeze:**
   - Freeze consumer-facing domain models (`Observation` incl. `uplink_id`, `expected_cadence_s`, `is_imputed`; `QCFlag`; `SensorScorecard`; `CapabilityReport`; `KPIValue`; `GroundedFact`; `ActionCard`; `Provenance`; `Manifest`; `MediaManifest`) AND canonical `/api/*` request/response/error shapes + Python adapter signatures on **Thursday 14:30 EET**, committing generated `frontend/src/types/contracts.ts` + one complete worked fixture example (`fault` & `trust_certificate` shapes + edge states). Distinguish frozen fixture **shape** from Friday's replaceable golden **values**.
   - Friday sandbox schema changes ONLY touch `services/ds2_ingest/` adapters + `services/ds2_ingest/schema_map.yaml` mapping into `obs_long`.
   - Store all timestamps in **UTC**; use `Europe/Athens` for UI display and pre-dawn (`[03:00, 05:00)`) grouping. Pin Python in `.python-version` and DuckDB in `uv.lock`.
4. **3 Distinct Honest Attribution Badges (Never Overload `ALIGNED`):**
   - `DS2-LIVE` — real DS2 endpoint actually called (shown only after a successful call, naming exact component & path)
   - `DS2-PATTERN` — local consumer-side companion following a DS2 architectural pattern
   - `METHOD-REF` — peer-reviewed agronomic/QC reference (max 2 citations shown on screen)
5. **Single-Container DS2 Marketplace / IDT Deployability (+15 Bonus Points):**
   - Build ONE multi-stage `Dockerfile` (`linux/amd64`) binding `0.0.0.0:8000` with **1 Uvicorn worker** serving `/healthz`, `/docs`, `/api/*`, and built `frontend/dist` SPA **ONLY on explicit UI routes (`/` and `/mobile`)** so missing `/api/*` or `/api/audio/*` paths return real 404s.
   - **Stripped-Prefix Ingress Safety:** Support a configurable `APP_BASE_PATH` / Vite relative base (`./`) so browser calls never escape a subpath ingress prefix (test BOTH at `/` and behind a stripped prefix!).
   - Run non-root (`UID 1000`), mount writable `emptyDir` at `/tmp`, build `/tmp/agri.duckdb` once at startup before `/healthz` readiness passes (independent DuckDB cursors per request; `verify_live()` never mutates served snapshot), default chart `values.yaml` to `DATA_SOURCE=snapshot` resolving baked `/app/data/snapshots/latest` by absolute path with zero remote startup dependency, push public image to GHCR, and package Helm v3 chart in `charts/agrisense-ds2/` (`.tgz` into `dist/charts/`).
6. **Token Hygiene for Coding Agents:**
   - NEVER paste raw JSON/CSV data files into agent context. Always run `python scripts/profile_raw.py <file>` (`<2 KB` summary) first.
7. **Snapshot-First + Live DS2 QC Diff + 2-Stage Friday Handoff:**
   - Never commit or hand off `.duckdb` binaries. Exchange `data/snapshots/latest/` + `handoff_manifest.json` (immutable `bundle_version`, payload checksums excluding manifest's own digest) + `make db`.
   - Friday handoff is **2-stage**: **12:15 Data & Provenance acceptance** → **13:30 Story Lock** → **14:45 Full Release Bundle acceptance** (`make accept-handoff`).
   - `POST /api/ds2/verify-live` passes through to Person A's `verify_live()`, which budgets retries under one total deadline (circuit-breaker protected), pulls hero probes over the snapshot's UTC comparison window with equal QC warm-up & version, and reports successful call, matched coverage (`comparable | not_comparable`), and `unavailable` distinctly without mutating served snapshot.

## 3. Rebalanced Repository Ownership (2-Person Parallel Workflow)
- **Shared Contract (`contracts/`):** Person A leads; frozen **Thu 14:30 EET**; committed `contracts.ts` + worked `/api/*` fixtures; enforced by `make contract-check` & `pytest tests/test_contracts.py`.
- **Person A (Herdr max 2 active Friday lanes + Claude Code / `agy` / Codex):**
  - `mock_sandbox/`, `services/ds2_ingest/` (`schema_map.yaml`, `verify_live()`, static DCAT-AP JSON-LD), `services/preprocess/` (DuckDB hygiene, verdict precedence table, 3 deterministic tools, `bundle_state.json`, `slider_grid.json`, template + optional LLM phrasing, 4 cache-locked MP3s + `media_manifest.json`), `evals/`, `Dockerfile`, `charts/agrisense-ds2/` + Marketplace release.
- **Person B (Codex only — ~10 focused items):**
  - `services/agent_api/` (thin FastAPI serving `/healthz`, `/docs`, `/api/*`, live `POST /api/ask` with bilingual zero-key fallback, pass-through `POST /api/ds2/verify-live`, static `/api/audio/*`, `/api/ds2/*`, and UI-only SPA fallback for `/` & `/mobile`)
  - `frontend/` (React + Vite + Tailwind + shadcn/ui + Recharts: `/mobile` Concept 1 + `/` Phone + collapsible X-Ray Split Stage with subpath-safe base URL)

## 4. Shared Custom Skills
Read the relevant skill in `.agents/skills/` before working in its domain:
- `.agents/skills/ds2-api-explorer/SKILL.md` — Auth, DS2 discovery, compact schema profiling.
- `.agents/skills/agri-preprocess-contract/SKILL.md` — `obs_long` (with `uplink_id`), verdict precedence table, time-indexed Hampel/received-uplink QC, tension reserve Tank, gated ET₀, 3 tools, ActionCard skeleton.
- `.agents/skills/contract-sync-workflow/SKILL.md` — Thu 14:30 EET contract freeze, 1-parcel Thursday exit test, 2-stage Friday handoff (`12:15` data → `13:30` story → `14:45` full bundle), single-container Helm chart.
- `.agents/skills/demo-grounding-qa/SKILL.md` — Held-out fault regression, adjudicated clean-data false-event rate, HTTP multi-question Q&A (LLM + zero-key fallback), live DS2 diff, subpath-prefix + read-only container Helm acceptance test, 4-min video checks.

## 5. Git & Branching Conventions
- Keep `main` always runnable (`pytest` green).
- Short-lived branches: `feat/ds2-ingest`, `feat/preprocess`, `feat/agent-api`, `feat/frontend`, `feat/eval-qa`.
- Never commit `.env`, API keys, raw multi-MB datasets, or `.duckdb` binaries.
- Use `./scripts/export_to_hackathon_repo.sh <target-clone-dir> [ref]` (rehearsed Thursday into a disposable clone) for clean sanitized submission exports.
