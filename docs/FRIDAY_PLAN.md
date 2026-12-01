# DS2 Greece Hackathon — Final Locked Friday Battle Plan (v3)

> **Event:** DS2 Hackathon (*"Make the Pilot Data Make Sense"*) — **Friday, Dec 4, 2026**, 11:00–19:30 EET (10:00–18:30 CET), strict **4-minute live demo**.
> **Review Trail:** Refined via Claude Opus 5.5 critical audit + independent cross-model reviews from Gemini 4 Neon, Claude Opus 5.5, and Codex CLI.

---

## 1. Expected Greece Pilot Data Profile (DigiAgro DS / AgroNIT — Thessaly)
Based on the DS2 Hackathon brief and the University of Thessaly / NITLAB paper (`arXiv:2609.17185`):
- **Upstream Stack:** ThingsBoard (MQTT) → TimescaleDB exposed via DS2 APIs.
- **High-Probability Signals (Build Directly For):**
  - **Soil Moisture / Soil Water Tension:** AgroNIT nodes use **Watermark granular matrix sensors (`kPa` / `cbar`)**, where **higher = drier** (`10–30 kPa` optimal, `>60 kPa` stress)—the exact inverse of `% VWC`. `schema_map.yaml` MUST support `scale`, `offset`, and `invert`.
  - **Air Temp (`°C`) & Relative Humidity (`%`)** (BME280, plus atmospheric pressure).
  - **Irrigation logs/schedules** and **optional tabular Crop Yield records**.
- **Medium-Probability (1-line `obs_long` support):** Rainfall (`mm`), Solar Radiation (`W/m²`), Wind, Leaf Wetness.
- **Do NOT Waste Time On:** Soil EC/salinity, satellite NDVI / RGB fruit cameras, live valve write-back, or live `PAE`/`DRM` endpoints (unless mentors confirm write/policy endpoints at 11:20).

---

## 2. Architecture & Ownership Split
- **`obs_long` Firewall + Thursday Output-Contract Freeze:** Pydantic v2 models (`Observation`, `QCFlag`, `SensorScorecard`, `CapabilityReport`, `KPIValue`, `GroundedFact`, `ActionCard`, `Provenance`) frozen Thursday → auto-generate JSON Schema, `frontend/src/types/contracts.ts`, and `contracts/fixtures/*.json`. Enforced mechanically via `make contract-check`.
- **Deterministic Skeleton + 1-Call LLM Phrasing Only:** Python/DuckDB rules engine produces verdicts (`NO_WATER | CHECK_SENSOR | WATER`), numeric params (`when`, `mm`, `hours`, `eur` from slider/config), and `fact_ids[]`. LLM only phrases `headline_en/el` and `spoken_brief_en/el` at snapshot build time (with template fallback).
- **Person A (Herdr max 2 active Friday lanes + Claude/agy/Codex):** `contracts/`, `mock_sandbox/`, `services/ds2_ingest/`, `services/preprocess/` (QC, 3 tools `get_farm_status` / `get_parcel_diagnostics` / `simulate_irrigation_plan`, rules engine, verifier, DCAT export), `evals/`.
- **Person B (Codex only):** `services/agent_api/` (thin FastAPI + 1 phrasing call + cached TTS) and `frontend/` (see [MOBILE_UI_PLAN.md](./MOBILE_UI_PLAN.md)).
- **Data Handoff:** Compact Parquet snapshots + `handoff_manifest.json` + `make db` / `make accept-handoff` (never commit/share `.duckdb` binaries).

---

## 3. Friday Runbook (Dec 4, 2026 — EET)

| Window (EET) | Gate / Action | Person A | Person B (Codex) |
| :--- | :--- | :--- | :--- |
| **11:00–11:20** | **Recon Kickoff** | Run `scripts/friday_recon.sh` (auth → catalog → `--limit 500` → `profile_raw.py <2KB`). | Verify full demo path on `DATA_SOURCE=fixtures` + Thursday MP3s on demo laptop. |
| **11:20** | **Gate 1: Mentors** | Escalate auth/endpoint ambiguity with exact HTTP status + endpoint; ask if publish-back exists. | Polish Raw-vs-Cleaned chart + inline "Ask why" fact chips. |
| **11:45** | **Gate 2: Pick 1 Feed** | Stop catalog exploration; map primary Greek feed into `obs_long` via `schema_map.yaml`. | Polish "Ask the Agronomist" 3-chip bar + DS2 Proof drawer (`REAL` vs `ALIGNED`). |
| **12:15** | **Gate 3: First Handoff (or Hybrid Cut)** | Run `make handoff` (`snapshots/latest/*.parquet` + `handoff_manifest.json` + `live_golden.json`). *(Cut cleanly to Hybrid Mode if blocked—do not negotiate past 12:15.)* | Run `git pull && make accept-handoff` (`make db` + contract check + expected parcel/verdict). |
| **12:30–12:45** | **Smoke Merge #0 & Story Lock** | **5-min standup:** Lock **1 hero parcel, 1 grower decision, 1 source record**. | Switch `DATA_SOURCE=snapshot`; verify real parcel IDs, **Demo Clock** (`MAX(obs_ts)`), and unavailable-KPI states. |
| **12:45–14:30** | **Calibrate & Prove** | Run `scripts/hunt_real_faults.py` by **13:30**; calibrate QC for hero decision; wire DCAT download (publish-back only if confirmed by 14:30). **14:00 go/no-go** on `stress_radar`. | Wire live FastAPI endpoints; pre-phrase cards + pre-render Greek/EN MP3s; verify MP3 hash match (hide 🔊 if mismatched). |
| **14:30–15:00** | **Integration Merge #1** | Merge `wt-ingest` + `wt-preprocess` → `main`; smoke-test full path + failed live call (`cached_snapshot`). | Connect UI E2E; fix core path bugs before any visual polish. |
| **15:00–16:30** | **Hardening & v1 Video** | Add labelled **Fault Stress-Test** P/R toggle + Prevented-Mistake ROI + visible savings baseline. Record **`v1` backup video at 15:30**. | Polish 1080p layout, snapshot manifest pill, clickable `fact_ids[]`, and **1-click "Verify Live DS2"** pill. |
| **16:30–17:00** | **Feature Freeze & `make freeze-demo`** | **Hard freeze at 16:30.** Refresh snapshot & run `make freeze-demo`; **promote ONLY if hero story + 10-item golden Q&A pass** (keep 15:30 bundle for rollback). | Verify zero console errors, all MP3s HTTP 200, clean offline fallback toggle. |
| **17:00–18:00** | **Rehearsal & Final Video** | 3× timed runs targeting **3:35** (1× with sandbox offline). **Record & verify final backup video by 18:00.** | Co-rehearse Q&A (*"Savings vs. what?"*, *"Which endpoints are live?"*, *"Zero-hallucination proof"*). |
| **18:15–19:30** | **Final Gate & Live Demo** | Re-run 10-item golden Q&A + check live auth token at **18:15**. Cap live proof click at **10s** during jury demo. | Support Q&A; keep backup video ready. |

---

## 4. Unknown-Data Adaptation Matrix
- **Historical / stale dates:** Anchor all queries to **Demo Clock** (`MAX(obs_ts)`, never `NOW()`), with visible `Latest telemetry: <date>` badge.
- **Watermark `kPa` vs `% VWC`:** Normalize via `scale/offset/invert` in `schema_map.yaml`.
- **Clean live data (0 faults):** Lead with **"Verified Trust Certificate (Grade A/B)"** on real data + labelled **"Fault Stress-Test"** P/R toggle in DS2 Proof.
- **Missing soil moisture or Tmin/Tmax:** Degrade `water_tank` to FAO-56 ET₀ balance; use Open-Meteo by lat/lon (labelled external).
- **Missing irrigation logs:** Compute `water_savings` against explicit **"Fixed 3-day schedule"** baseline pinned visibly on screen.
