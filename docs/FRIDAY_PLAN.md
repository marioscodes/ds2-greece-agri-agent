# DS2 Greece Hackathon — Final Locked Friday Battle Plan (v5 — 4-Min Video + +15pt Marketplace Helm Bonus)

> **Event:** DS2 Hackathon (*"Make the Pilot Data Make Sense"*) — **Friday, Dec 4, 2026**, 11:00–18:30 EET (**Hard Submission Deadline: 17:30 CET = 18:30 EET**).
> **Official Scoring Rubric (115 Points Total):**
> - **Usefulness for DS2 use cases:** **40 pts** (farmer-usable plain-word mobile view + real preprocessing + reusable cleaned DS2 DCAT data product)
> - **The 4-minute demo video:** **40 pts** (1080p60 modular 5-scene edit, cold open, burned-in EN captions over Greek audio; uploaded to Google Drive / WeTransfer by 17:30 CET)
> - **Technical quality — works reliably on more than the one question in the video:** **20 pts** (robust bilingual EN/EL `POST /api/ask` across 20+ diverse queries, parcel/crop/mm resolution, graceful off-topic refusal, deterministic grounding)
> - **DS2 Marketplace / IDT Bonus:** **+15 pts** (**+5 pts** Helm chart on DS2 Marketplace by 17:30 CET + **+10 pts** agent works reliably once organizers deploy it on IDT Kubernetes)

---

## 1. Expected Greece Pilot Data Profile (DigiAgro DS / AgroNIT — Thessaly)
Grounded in the DS2 Hackathon brief and the University of Thessaly / NITLAB paper (`arXiv:2609.17185`):
- **Upstream Stack:** ThingsBoard (MQTT) → TimescaleDB exposed via DS2 APIs.
- **High-Probability Signals:**
  - **Soil Tension / Moisture:** AgroNIT uses **Watermark granular matrix sensors (`kPa` / `cbar`, normalized 1:1 to positive `kPa`)**, where **higher = drier** (`10–30 kPa` FC, `40–80 kPa` refill trigger, `200 kPa` saturation ceiling, `200 < x <= 239` invalid, `<0` or `>239` circuit fault) — inverse of `% VWC`. `services/ds2_ingest/schema_map.yaml` asserts unit strings and applies `scale / offset / invert`.
  - **Air Temp (`°C`) & RH (`%`)** (BME280, plus pressure), **Irrigation logs**, and **optional tabular Crop Yield**.
- **December 4 Seasonality Warning:** Nobody irrigates Thessaly cotton or peaches in December. Anchor recency to max accepted observed `ts_utc` (**Demo Clock**, displayed in `Europe/Athens`), and **announce the observation date in the first 15 seconds of the video** if using a summer historical window.
- **Skip Completely:** Soil EC/salinity, satellite NDVI / RGB fruit cameras, live valve write-back, or uncalled DS2 module claims.

---

## 2. Winning the +15 Bonus Points (DS2 Marketplace Helm Chart + Working IDT Deploy)
90% of teams fail the +10 deployment bonus because of CORS, 2-container networking, host-path mounts, or missing LLM API keys in the judge's cluster. Our container guarantees 1st-try boot:
1. **Single Multi-Stage Container (`Dockerfile`, `linux/amd64`):** Node builds `frontend/dist` → Python FastAPI serves BOTH `/api/*` AND the built React SPA (`/` and `/mobile`) on **one port (`8000`)**. Relative `/api/...` calls = zero CORS or cross-pod networking bugs.
2. **Read-Only Root & Non-Root Safe:** Runs as `UID 1000`, bakes verified snapshot Parquet + 4 MP3s + `media_manifest.json` + static DCAT into the image, rebuilds DuckDB into `/tmp/agri.duckdb` on startup (`<1s`), exposes `GET /healthz`.
3. **Zero-API-Key Deployment Guarantee:** Every screen, chart, slider, audio clip, DCAT download, and `POST /api/ds2/verify-live` works with **zero LLM key**. For `POST /api/ask`, if no LLM API key is configured in the IDT cluster env, it transparently falls back to a deterministic intent/keyword router over Person A's exact same 3 tools (`planner_mode: "llm" | "deterministic_fallback"`)—so judges testing the deployed agent NEVER hit a 500 error!
4. **Public GHCR Image + Clean Helm v3 Chart (`charts/agrisense-ds2/`):** Push public `ghcr.io/marioscodes/ds2-greece-agri-agent:<tag>` (zero `imagePullSecrets` needed), provide clean `Chart.yaml`, `values.yaml` (sensible `256Mi–512Mi` limits, overridable `DS2_BASE_URL` / auth / `DATA_SOURCE`), `deployment.yaml`, `service.yaml`, `ingress.yaml`, verified via `helm lint` + `docker run --rm -p 8000:8000 --read-only --tmpfs /tmp`.

---

## 3. Thursday Dec 3 Sprint (Starting 12:30 EET — Prep Everything Before Friday!)

| Window (EET) | Milestone | Person A | Person B (Codex Only) |
| :--- | :--- | :--- | :--- |
| **Thu 12:30–14:30** | **Full Contract Freeze (`Thu 14:30`)** | Create `.python-version`, `uv.lock`, Pydantic v2 domain + `/api/*` models, committed `frontend/src/types/contracts.ts`, full golden fixtures (`fault` & `trust_certificate` + edge states), `Makefile`, and `mock_sandbox/`. | Review `contracts.ts` + fixtures as soon as pushed; scaffold Vite + React + Tailwind + shadcn/ui + Recharts in `frontend/`. |
| **Thu 14:30–18:30** | **Core Parallel Build** | Build `services/ds2_ingest/` (`schema_map.yaml`, `verify_live()`, DCAT JSON-LD) + `services/preprocess/` (`obs_long`, QC, 3 tools, 3-stop slider grid, rules engine, phrasing + 4 fixture MP3s + `media_manifest.json`) + `scripts/friday_recon.sh` + `scripts/hunt_real_faults.py` + `evals/`. | Build `services/agent_api/` (`/healthz`, `/api/*`, live `POST /api/ask` w/ zero-key fallback, SPA static serving) + `frontend/` (`/mobile` Concept 1 + `/` Phone + collapsible X-Ray Split — ~10 clean items!). |
| **Thu 18:30–20:00** | **Container & Helm Dry-Run** | Build `Dockerfile` + `charts/agrisense-ds2/`, verify `docker run --read-only --tmpfs /tmp -p 8000:8000` serves full app cleanly, push test image to public GHCR, run `helm lint`. | Verify full E2E flow inside the single container on `DATA_SOURCE=fixtures` for both `fault` & `trust_certificate`. |

---

## 4. Friday Dec 4 Runbook (Hard Submission: 18:30 EET / 17:30 CET)

| Window (EET) | Gate / Action | Person A (Herdr max 2 lanes) | Person B (Codex Only) |
| :--- | :--- | :--- | :--- |
| **11:00–11:20** | **Recon & Marketplace Spec Check** | Run `scripts/friday_recon.sh` (`<2KB` profile). **11:20 Mentor Gate:** escalate auth/endpoint gaps AND confirm exact **DS2 Portal Marketplace / CONT Helm chart upload procedure & IDT env/ingress conventions** + publish-back check. | Verify full app running inside local Docker container (`DATA_SOURCE=fixtures`). |
| **11:20–12:15** | **Map Feed & First Handoff** | Stop catalog exploration by 11:45; map primary Greek feed into `obs_long` via `services/ds2_ingest/schema_map.yaml`. Run `make handoff` by **12:15** (or cut cleanly to Hybrid bundle by 12:30). | Run `git pull && make accept-handoff` (verifies checksums of all artifacts, `make db`, contracts, hero parcel/verdict). |
| **12:30–12:45** | **Story Lock** | **5-min standup:** Lock 1 hero parcel, 1 decision, 1 source record, hero mode (`fault` vs `trust_certificate`), and Demo Clock date. | Switch `DATA_SOURCE=snapshot`; verify real parcel IDs, Demo Clock, `data_span_days`, `cadence`, read-only `assumptions` chip. |
| **12:45–14:45** | **Calibrate, Live Verify & Audio** | Run `scripts/hunt_real_faults.py` by **13:30**; calibrate QC; wire live `verify_live()` UTC-window QC diff; generate, decode & time all 4 live MP3s + `media_manifest.json` + static DCAT JSON-LD. | Wire live `POST /api/ask` (verify BOTH LLM mode AND zero-key fallback mode!) + pass-through `POST /api/ds2/verify-live`; verify audio captions & clean 1080p visuals. |
| **14:45–15:30** | **Integration & Hard Code Freeze (15:30)** | Merge branches, run 20-item diverse EN/EL Q&A (LLM + zero-key fallback) + held-out regression eval, run `make freeze-demo`. **HARD CODE FREEZE AT 15:30 EET.** | Final visual QA at 1080p, zero console errors, verify every scene ready for OBS capture. |
| **15:30–16:15** | **+15pt Marketplace Helm Release** | Build final `linux/amd64` Docker image with live verified snapshot baked in, push public GHCR tag, test `--read-only --tmpfs /tmp` container smoke test (both with & without LLM key!), run `helm lint && helm package`, **upload Helm Chart to DS2 Portal Marketplace by 16:15 EET!** | Prepare OBS 1080p60 recording profile, crisp 3:45 voiceover script, and title/closing cards. |
| **16:15–17:45** | **4-Minute Video Production (90 min)** | Record **5 modular 1080p60 OBS scenes** (real live DS2 diff + 2 live Ask queries + Marketplace chart screen!), mix clean voiceover + 6–8s Greek MP3 + burned-in EN captions, stitch `< 4:00` (target **3:45**), verify audio loudness & full playback. | Co-record / edit / verify every technical claim, badge, and timestamp in the exported MP4. |
| **17:45–18:30** | **Upload & Submit (45-min Buffer)** | Upload MP4 to Google Drive / WeTransfer (verify **Anyone with link** permissions!), confirm DS2 Marketplace chart & IDT deploy status, export clean repo via `export_to_hackathon_repo.sh`, submit before **18:30 EET (17:30 CET)**. | Double-check shared video link playback in an incognito browser window! |

---

## 5. Modular 5-Scene Video Storyboard *(Target 3:45, Hard Cap 4:00 — Pre-Answers Every Judge Objection!)*

| Scene | Time | Screen & Exact Content | Judge Objection Pre-Answered |
| :--- | :--- | :--- | :--- |
| **01. Cold Open (Field)** | `0:00–0:45` | Fullscreen crisp `/mobile` (no *"Hi, we are team X"*!). Announce **Demo Clock date** in first 15s. Show Verdict, Tension Reserve Tank, A–D Trust Shield. Tap **🔊 Listen** → crisp 6–8s Greek MP3 with **burned-in EN subtitles**. Drop Prevented-Mistake ROI last. | *"Why irrigate in December?"* + *"Can non-technical farmers actually use this?"* |
| **02. Preprocessing Catch** | `0:45–1:45` | Split Stage (`/`): Phone stays visible left, X-Ray right. Flip `[Raw]` → `[Cleaned]` with 1 direct fault callout (or Trust Certificate + real observation) syncing phone verdict. Click 1 `fact_id`. Click 1 stop on **3-stop `mm` slider** pointing to read-only `assumptions` chip (*"vs. fixed 3-day schedule"*). | *"Why not just feed raw IoT JSON to an LLM?"* + *"Savings vs. what?"* |
| **03. Uncut Live Agent & DS2** | `1:45–2:45` | **Uncut real-time clip:** Click **`Verify Live DS2`** (exact endpoint, component, `DS2-LIVE` badge, UTC-window QC diff). Type **2 distinct free-text questions** into `POST /api/ask` (e.g. 1 EN arbitrary-mm simulation + 1 EL or faulty-sensor diagnostic, plus a quick 4s off-topic refusal) showing live 3-tool planner trace + grounded replies. | *"Does it work reliably on more than one question?"* + *"Did you really call DS2 live?"* |
| **04. DS2 Product & Marketplace** | `2:45–3:25` | Show `DS2-LIVE` / `DS2-PATTERN` / `METHOD-REF` badges (max 2 citations), static DCAT-AP cleaned dataset, clean-data false-event rate + held-out regression, and **15-second shot of our packaged Helm Chart live on the DS2 Portal Marketplace** (single container, ready for IDT deploy). | *"Does this actually fit the DS2 ecosystem & deployment model?"* |
| **05. Closing Card** | `3:25–3:45` | Clean edited closing frame: 3 crisp stats (*context tokens, fault eval, 1-container Helm chart*) + *"QC & data-product service for any DS2 sensor dataspace — farmer app is consumer #1"* + repo/video links. | Memorable summary for fatigued judges watching 30+ videos. |
