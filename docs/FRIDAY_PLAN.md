# DS2 Greece Hackathon — Final Locked Friday Battle Plan (v4 — Red-Team Hardened)

> **Event:** DS2 Hackathon (*"Make the Pilot Data Make Sense"*) — **Friday, Dec 4, 2026**, 11:00–19:30 EET (10:00–18:30 CET), strict **4-minute live demo** (target **3:30**, 30s safety buffer).
> **Hardening Trail:** Refined via Opus 5.5 critical review → 3-model Friday review (Gemini/Claude/Codex) → 4-angle scientific research → 4-angle red-team audit (Judge, Staff Engineer, Demo Director, Hydrologist).

---

## 1. Expected Greece Pilot Data Profile (DigiAgro DS / AgroNIT — Thessaly)
Grounded in the DS2 Hackathon brief and the University of Thessaly / NITLAB paper (`arXiv:2609.17185`):
- **Upstream Stack:** ThingsBoard (MQTT) → TimescaleDB exposed via DS2 APIs.
- **High-Probability Signals:**
  - **Soil Tension / Moisture:** AgroNIT uses **Watermark granular matrix sensors (`kPa` / `cbar`, normalized 1:1 to positive `kPa`)**, where **higher = drier** (`10–30 kPa` FC, `40–80 kPa` refill trigger, `200 kPa` saturation ceiling, `200 < x <= 239` invalid, `<0` or `>239` circuit fault) — the inverse of `% VWC`. `services/ds2_ingest/schema_map.yaml` asserts unit strings and applies `scale / offset / invert`.
  - **Air Temp (`°C`) & RH (`%`)** (BME280, plus pressure), **Irrigation logs**, and **optional tabular Crop Yield**.
- **December 4 Seasonality Warning:** Nobody irrigates Thessaly cotton or peaches in December. Anchor recency to max accepted observed `ts_utc` for the active scope (**Demo Clock**, displayed in `Europe/Athens`), and **announce the observation date in the first 10 seconds** if using a summer historical window.
- **Skip Completely:** Soil EC/salinity, satellite NDVI / RGB fruit cameras, live valve write-back, or uncalled DS2 module claims.

---

## 2. Locked Scope, Ownership & Freeze Dates
- **Full Contract Freeze: Wednesday 14:00 (NOT Thursday!)** — Person A freezes BOTH Pydantic v2 domain models AND canonical `/api/*` request/response/error shapes + Python adapter signatures, commits generated `frontend/src/types/contracts.ts`, and commits full endpoint fixtures + playable audio/media manifest for **both** hero narratives (`fault` and `trust_certificate`, plus missing-data, Ask refusal/timeout, and Verify unavailable/not-comparable states). Enforced by `make contract-check` (plain diff) & `pytest tests/test_contracts.py`.
- **Environment Pinning:** Pin Python in **`.python-version`** and DuckDB in **`uv.lock`**. Store all timestamps in **UTC**; use `Europe/Athens` for UI display and pre-dawn (`[03:00, 05:00)`) grouping.
- **Person A (Herdr max 2 active Friday lanes: `wt-ingest` + `wt-preprocess`, plus `orchestrator` + `runtime`):** `contracts/`, `mock_sandbox/`, `services/ds2_ingest/` (incl. `services/ds2_ingest/schema_map.yaml`, `verify_live()` with timeout/circuit breaker + UTC-window QC diff, static DCAT-AP JSON-LD), `services/preprocess/` (time-indexed QC, 3 deterministic tools, precomputed 3-stop `mm` slider grid, raw/cleaned verdict pair, proof/closing stats, rules engine, template+LLM phrasing, 4 cache-locked MP3s + `media_manifest.json`), `evals/`.
- **Person B (Codex only — ~12 focused deliverables):** `services/agent_api/` (thin FastAPI `/api/*` endpoints + live `POST /api/ask` 3-tool planner + pass-through `POST /api/ds2/verify-live`) and `frontend/` (`/mobile` Concept 1 + `/` 2-state Stage & Closing Slide — see [MOBILE_UI_PLAN.md](./MOBILE_UI_PLAN.md)).

---

## 3. Pre-Hackathon Milestones (Tue Dec 1 – Thu Dec 3)
- **Tue Night:** Confirm Concept 1 (*Sunlight Field App*), draft domain + `/api/*` contracts, prove Pydantic→TS codegen end-to-end, set up `.python-version` + `uv.lock`.
- **Wed 14:00 (HARD FREEZE):** Freeze `contracts/` + commit `contracts.ts` + full `/api/*` fixtures & playable audio for both stories (`fault` & `trust_certificate`). Test Linux/Fedora call-platform audio playback with teammate (verify Chrome/Zoom/Meet + EN captions fallback).
- **Thu 18:00:** Complete full fixture demo E2E against deployed `/api/*` routes for both stories (incl. live `POST /api/ask`, `scripts/friday_recon.sh`, `scripts/hunt_real_faults.py`, 4-shape adversarial `pytest`), deploy optional static CF Pages `/mobile` QR (drop QR if not live by 18:00), and **record `v0` backup video on fixtures**.

---

## 4. Friday Runbook (Dec 4, 2026 — EET)

| Window (EET) | Gate / Action | Person A | Person B (Codex) |
| :--- | :--- | :--- | :--- |
| **11:00–11:20** | **Recon Kickoff** | Run `scripts/friday_recon.sh` (auth → catalog → `--limit 500` → `profile_raw.py <2KB`). | Verify full demo path on `DATA_SOURCE=fixtures` + live `POST /api/ask` + captions on demo laptop. |
| **11:20** | **Gate 1: Mentors** | Escalate auth/endpoint ambiguity with exact HTTP status + endpoint; **push publish-back check hard** (registering cleaned product in DS2 catalog if supported). | Verify both `fault` and `trust_certificate` UI modes switch cleanly via 1 config flag. |
| **11:45** | **Gate 2: Pick 1 Feed** | Stop catalog exploration; map primary Greek feed into `obs_long` via `services/ds2_ingest/schema_map.yaml` (assert unit strings, polarity, timezone & cadence!). | Verify `POST /api/ds2/verify-live` UI states (`comparable`, `not_comparable`, `unavailable`) + 3-badge UI (`DS2-LIVE` shown only after live success, `DS2-PATTERN`, `METHOD-REF`). |
| **12:15** | **Gate 3: First Handoff (or Hybrid Cut)** | Run `make handoff` (`snapshots/latest/*.parquet` + `handoff_manifest.json` + regenerated `live_golden.json` + precomputed slider grid + static DCAT + `media_manifest.json` with checksums). *(Cut cleanly to rehearsed Hybrid bundle by 12:30 if acceptance fails.)* | Run `git pull && make accept-handoff` (checksums EVERY bundle artifact + `make db` + `make contract-check` + expected hero ID/verdict/narrative). |
| **12:30–12:45** | **Smoke Merge #0 & Story Lock** | **5-min standup:** Lock **1 hero parcel, 1 grower decision, 1 source record**, and hero mode (`fault` vs `trust_certificate`). | Switch `DATA_SOURCE=snapshot`; verify real parcel IDs, `Demo Clock` date, `data_span_days`, `cadence`, and read-only `assumptions` chip. |
| **12:45–14:30** | **Calibrate & Live Verify** | Run `scripts/hunt_real_faults.py` by **13:30** (note clean-data false events/probe-day); calibrate QC for hero story; wire live `verify_live()` UTC-window QC diff (and publish-back ONLY if mentor confirmed by 14:30, else label *"publish-ready, not published"*). Generate, decode & time all 4 cache-locked MP3s + `media_manifest.json`. | Wire live `POST /api/ask` (1 bounded tool call, 3s deadline) + pass-through `POST /api/ds2/verify-live`; verify audio checksums & EN captions. |
| **14:30–15:00** | **Integration Merge #1** | Merge `wt-ingest` + `wt-preprocess` → `main`; smoke-test full path + live DS2 diff + failed-sandbox circuit breaker. | Connect UI E2E; fix broken core path before any visual tweaks. |
| **15:00–16:30** | **Hardening & v1 Video** | Run held-out 1-to-1 event-level fault regression (thresholds frozen @ commit SHA) + 10-item golden Q&A. **Record `v1` backup video at 15:30.** | Final 1080p/720p legibility check (`>=18px` body), verify click controls cleanly switch Stage / X-Ray / Closing Slide. |
| **16:30–17:00** | **Feature Freeze & `make freeze-demo`** | **Hard feature freeze at 16:30.** Refresh snapshot & run `make freeze-demo`. **Promote bundle atomically ONLY when localized copy, EN captions, MP3 checksums, hero story & golden Q&A all pass** (else keep 15:30 bundle intact). | Verify zero console errors, all 4 MP3s decoded & HTTP 200, live `POST /api/ask` `<3s`, offline fallback toggle clean. |
| **17:00–18:00** | **Rehearsal & Final Video** | 3× timed runs targeting **3:30** on the actual call platform with teammate confirming audio, 720p legibility & slider clarity (1× with sandbox offline). **Record & verify final backup video by 18:00.** | Co-rehearse Q&A (*"Turn the LLM off—what changes?"*, *"Which DS2 component did you call?"*, *"Why irrigate in December?"*, *"Savings vs. what?"*). |
| **18:15–19:30** | **Final Gate & Live Demo** | Re-run 10-item golden Q&A + verify fresh DS2 auth token at **18:15**. | Open demo tab, keep local backup video one click away, mute mic during MP3 or rely on EN captions. |

---

## 5. Streamlined 3:30 Live Demo Choreography *(2 States: Stage + Closing, Real Live Risk)*
- **`0:00–0:40` — State 1: Stage (X-Ray collapsed → Phone Spotlight):** Announce **Demo Clock date** in first 10s (neutralizes December trap!). Show hero verdict, Soil-Tension Reserve Tank, A–D Trust Shield, Prevented-Mistake ROI. Tap **🔊 Listen** (8s Greek MP3 **with live EN captions + waveform**; EN transcript stays visible if playback fails).
- **`0:40–1:50` — State 1: Stage (expand X-Ray via click control; phone stays visible):** Flip `[Raw]` → `[Cleaned]` with 1 direct fault callout (or real-observation line for `trust_certificate`; phone verdict syncs via Person A's precomputed pair). Click 1 `fact_id`. Click 1 stop on the **3-stop `mm` slider** (instant precomputed grid lookup, read-only `assumptions` chip visible).
- **`1:50–3:05` — State 1: Stage (Real Live DS2 + Real Live Agent):** Click **`Verify Live DS2`** at 1:50 (pulls hero probes over snapshot UTC comparison window with equal warm-up & QC version, diffs matching keys, reports unmatched coverage while you talk; advance at 3:05 regardless of status). Run **1 rehearsed presenter question** live through `POST /api/ask` (1 bounded tool call + live tool trace; *"The agent is the planner over deterministic tools, not the calculator"*; take unscripted judge questions in Q&A!). Point to `DS2-LIVE` / `DS2-PATTERN` / `METHOD-REF` badges + static DCAT link.
- **`3:05–3:30` — State 2: Closing Slide:** 3 verified stats + reuse pitch (*"QC & data-product service for any DS2 sensor dataspace — farmer app is consumer #1"*) + optional small static QR/URL (*"scan after"*, only if deployed by Thu 18:00).
- **Graceful Cut Order if Running Long:** Drop DCAT link mention first, never cut the Raw→Cleaned reveal or live Ask/Verify moment.
