# DS2 Greece Hackathon — Final Locked Friday Battle Plan (v6 — Astra-Audited Critical Path)

> **Event:** DS2 Hackathon (*"Make the Pilot Data Make Sense"*) — **Friday, Dec 4, 2026**, 11:00–18:30 EET (**Hard Submission Deadline: 17:30 CET = 18:30 EET**).
> **Official Scoring Rubric (115 Points Total):**
> - **Usefulness for DS2 use cases:** **40 pts** (dated real observation → deterministic QC → plain-word mobile farmer decision + reusable cleaned DCAT data product)
> - **The 4-minute demo video:** **40 pts** (clear farmer decision first, readable evidence & live questions, uploaded to Google Drive / WeTransfer before 17:30 CET)
> - **Technical quality — works reliably on more than the one question in the video:** **20 pts** (single executable `POST /api/ask` contract across EN/EL, parcel/crop/decimal-comma resolution, arbitrary `0–100 mm`, refusal/clarification, both LLM & zero-key fallback)
> - **DS2 Marketplace / IDT Bonus:** **+15 pts** (**+5 pts** accepted Helm chart on DS2 Marketplace by 17:30 CET + **+10 pts** working cold deploy on IDT Kubernetes)
>
> **Named Human Owners:**
> - **Person A:** Data ingestion, preprocessing, 3 deterministic tools, container build, public GHCR push, Helm chart, and **DS2 Marketplace portal upload**.
> - **Person B:** FastAPI wrapper, React frontend, and **video capture, narration, editing, link verification & submission** (co-narrated with Person A).
> - **Pre-Work & Platform Eligibility Check:** Confirm participant rules on Thursday pre-work, Marketplace portal credentials, IDT ingress path convention, and permission to bake/redistribute pilot data in a public container/Parquet; escalate any open items at **Friday 11:20**.

---

## 1. Expected Greece Pilot Data Profile (DigiAgro DS / AgroNIT — Thessaly)
Grounded in the DS2 Hackathon brief and the University of Thessaly / NITLAB paper (`arXiv:2609.17185`):
- **Upstream Stack:** ThingsBoard (MQTT) → TimescaleDB exposed via DS2 APIs.
- **High-Probability Signals:**
  - **Soil Tension / Moisture:** AgroNIT uses **Watermark granular matrix sensors (`kPa` / `cbar`, normalized 1:1 to positive `kPa`)**, where **higher = drier** (`10–30 kPa` FC, `40–80 kPa` refill trigger, `200 kPa` **sensor reporting ceiling**, `200 < x <= 239` invalid, `<0` or `>239` circuit fault) — inverse of `% VWC`. Normalize tension once; reverse direction ONLY when mapping tension to reserve.
  - **Air Temp (`°C`) & RH (`%`)** (BME280, plus pressure), **Irrigation logs**, and **optional tabular Crop Yield**.
- **December 4 Seasonality Warning:** Nobody irrigates Thessaly cotton or peaches in December. Anchor recency to max accepted observed `ts_utc` (**Demo Clock**, displayed in `Europe/Athens`), and **announce the observation date in the first 15 seconds of the video** if using a summer historical window.
- **Skip Completely:** Soil EC/salinity, satellite NDVI / RGB fruit cameras, live valve write-back, or uncalled DS2 module claims.

---

## 2. Winning the +15 Bonus Points (Chart Acceptance Test — No Hand-Waving)
Instead of assuming "first-try boot", our Helm chart passes one strict **Chart Acceptance Test** on Thursday night AND Friday release:
1. **Single Multi-Stage Container (`Dockerfile`, `linux/amd64`):** Binds `0.0.0.0:8000`, runs **1 Uvicorn worker** as `UID 1000`, mounts writable `emptyDir` at `/tmp`, builds `/tmp/agri.duckdb` once at startup before `/healthz` readiness passes (independent DuckDB cursors per request; `verify_live()` never mutates served snapshot).
2. **Chart Defaults:** Helm `values.yaml` defaults to `DATA_SOURCE=snapshot`, resolves the baked bundle at absolute path `/app/data/snapshots/latest`, derives hero narrative from `handoff_manifest.json`, injects optional credentials via Kubernetes `Secret` refs, and starts with **zero dependency on remote services or `localhost:8001`**.
3. **Stripped-Prefix Ingress Safety:** Uses one configurable external base (`APP_BASE_PATH` / Vite relative base `./` / FastAPI `root_path`) so assets, router, API, audio, downloads, and `/docs` work **both at `/` AND behind a stripped prefix (e.g. `/agrisense/`)**. SPA fallback serves `index.html` **ONLY on `/` and `/mobile`** so missing `/api/*` or `/api/audio/*` paths return real HTTP 404s.
4. **Zero-Key Cold-Install Verification:** Anonymously pull the pinned `linux/amd64` public GHCR image, run with `--read-only --tmpfs /tmp` and declared memory limit (`256Mi–512Mi`), **zero LLM/DS2 keys**, restart container, open `/mobile` via root and stripped prefix, play audio, and execute a fresh Greek `POST /api/ask` question. Package `.tgz` into `dist/charts/` and record `(git_commit, bundle_hash, chart_version, image_digest)` in `dist/charts/release_manifest.json`.

---

## 3. Thursday Dec 3 Critical Path *(Vertical Slice First!)*

> [!IMPORTANT]
> **Thursday Evening Go/No-Go Test (Must Pass Before Polishing Anything Else):**
> *Can a second person cold-start the built Docker image with zero API keys, open one parcel on `/mobile`, see where the verdict came from, ask a fresh Greek question, and record a 20-second test clip?*
> Put full chaos mock, extra auth modes, optional weather calibration, LLM card phrasing, and extra polish **behind** this gate!

| Window (EET) | Milestone | Person A | Person B (Codex Only) |
| :--- | :--- | :--- | :--- |
| **Thu 12:45–14:30** | **Consumer Shape Freeze (`Thu 14:30`)** | Create `.python-version`, `pyproject.toml` + `uv.lock`, Pydantic v2 domain + `/api/*` shapes, Python adapter signatures, committed `frontend/src/types/contracts.ts`, **1 complete worked fixture bundle** (with 4 playable MP3s + edge-state examples), `Makefile`, and minimal `scripts/profile_raw.py`. | Scaffold Vite + React + Tailwind + shadcn/ui + Recharts in `frontend/` and thin `services/agent_api/` against committed `contracts.ts` as soon as pushed. |
| **Thu 14:30–18:00** | **1-Parcel Vertical Slice → First Container** | Build `services/preprocess/` (`obs_long` w/ `uplink_id`, QC, verdict table, 3 deterministic tools, `bundle_state.json`, `slider_grid.json`, `dcat.jsonld`, `media_manifest.json`), `services/ds2_ingest/` (`schema_map.yaml`, `verify_live()`, `scripts/friday_recon.sh`, `scripts/hunt_real_faults.py`), and `Dockerfile` as soon as 1 parcel renders! | Build `services/agent_api/` (`/healthz`, `/docs`, `/api/*`, `POST /api/ask` with 1 LLM provider + bilingual zero-key fallback, UI-only SPA fallback w/ `APP_BASE_PATH`) + `frontend/` (`/mobile` Concept 1 + `/` Phone + collapsible X-Ray). |
| **Thu 18:00–20:00** | **Thursday Go/No-Go & Helm + Export Rehearsal** | Build `charts/agrisense-ds2/`, run `helm lint`, push public `linux/amd64` test image to GHCR, pass the **Chart Acceptance Test** (root + stripped prefix, zero keys, restart), rehearse `scripts/export_to_hackathon_repo.sh` into a disposable clone. | Run the **Thursday Go/No-Go Test** cold on the built image (open parcel, verify verdict, ask fresh Greek question w/ no key, record 20s OBS test clip). |

---

## 4. Friday Dec 4 Runbook *(2-Stage Handoff, Zero Circular Deadlocks — Cutoff 18:30 EET / 17:30 CET)*

| Window (EET) | Gate / Action | Person A (Herdr max 2 lanes) | Person B (Codex Only + Video Lead) |
| :--- | :--- | :--- | :--- |
| **11:00–11:20** | **Recon & Platform Gate** | Run `scripts/friday_recon.sh` (`<2KB` profile). **11:20 Mentor Gate:** confirm auth/endpoints, **Marketplace chart upload procedure/account**, IDT ingress prefix convention, pilot-data redistribution permission, and publish-back capability. | Verify Thursday container & OBS recording profile ready on capture laptop. |
| **11:20–12:15** | **Stage 1 Handoff: Data & Provenance** | Pick 1 Greek feed by 11:45; map units, polarity, UTC timestamps & `uplink_id` into `obs_long` via `services/ds2_ingest/schema_map.yaml`. Run **`make handoff-data`** by **12:15** (`obs_long.parquet` + provenance + `CapabilityReport` — *NO final hero/audio yet!*). | Run `git pull && make accept-data` (`make db` + contract check + real parcel IDs & Demo Clock render). |
| **12:15–13:30** | **Fault Hunt & Story Lock (`13:30`)** | Run `scripts/hunt_real_faults.py` on live data; calibrate QC & verdict table; define exact Hybrid record origins (`real | assumed | synthetic`) if live feed is unusable. **13:30 Story Lock:** lock 1 hero parcel, 1 decision, 1 source record, hero mode (`fault` vs `trust_certificate`), and Demo Clock date. | Verify real data ranges, unavailable-KPI states, and live `POST /api/ask` on real parcel names/crops (EN & EL). |
| **13:30–14:45** | **Stage 2 Handoff: Complete Release Bundle (`14:45`)** | Generate final `bundle_state.json`, `slider_grid.json`, `dcat.jsonld`, 4 decoded MP3s + `media_manifest.json` (bound by final text + SHA-256), `handoff_manifest.json` (`bundle_version` + payload checksums), and wire `verify_live()`. Run **`make handoff-release`** by **14:45** (else retain last passing bundle with honest source label). | Run `git pull && make accept-handoff` (verifies all bundle checksums, audio duration/hashes, `POST /api/ask` in both modes, and live verify). **Begin capturing Scene 1 & 2 as soon as story passes!** |
| **14:45–15:30** | **QA Gate & Hard Code Freeze (`15:30`)** | Run HTTP `POST /api/ask` unseen-prompt suite (both LLM & zero-key modes, `<3s`), held-out fault regression, and live `verify_live()` capture (record real endpoint/window/overlap proof while access works!). **HARD CODE FREEZE AT 15:30 EET.** | Final 1080p visual check, zero console errors, capture Scene 3 clips (1st question + citation, 2nd question, live verify). |
| **15:30–16:15** | **+15pt Marketplace Helm Release (`16:15`)** | Build final `linux/amd64` Docker image with verified release bundle baked in, push public GHCR tag, run full **Chart Acceptance Test** (zero-key, `--read-only`, root + prefix), package `.tgz` into `dist/charts/`, record `release_manifest.json`, and **upload Helm Chart to DS2 Portal Marketplace by 16:15 EET!** | Finish remaining OBS scene captures (insert Marketplace portal screenshot if uploaded by 16:15) + record crisp voiceover. |
| **16:15–17:00** | **Video Edit → Playable Export (`17:00`)** | Assist audio/technical accuracy check; rehearse & run `scripts/export_to_hackathon_repo.sh` into official repo clone (inspect `git status`/`diff` before commit). | Stitch modular scenes + burned-in EN captions over Greek MP3 + edited title/closing card → **playable MP4 (`<= 3:50`, `<4:00`) exported by 17:00 EET!** |
| **17:00–17:30** | **Verified Upload (`17:30`)** | Commit/push exported official repo; confirm Marketplace chart & IDT deploy status. | Upload MP4 to Google Drive / WeTransfer; **verify public playback in an incognito browser window by 17:30 EET!** |
| **17:30–18:00** | **Final Submission (`18:00`, 30m before 18:30 cutoff)** | Submit all links, chart release ID, and repo URL by **18:00 EET** (true 30-min safety margin before **17:30 CET / 18:30 EET**). | Final verification of submitted links from a clean session. |

---

## 5. Modular 5-Scene Video Storyboard *(Target 3:45, Hard Cap 4:00 — Zero Crammed 60s Takes!)*

| Scene | Time | Screen & Capture Approach | What Judges Clearly See |
| :--- | :--- | :--- | :--- |
| **01. Cold Open (Field)** | `0:00–0:45` | Fullscreen crisp `/mobile`. Announce **Demo Clock date** in first 15s. Show Verdict, Tension Reserve Tank, A–D Trust Shield, and signed scenario difference (*over named area & horizon*). Tap **🔊 Listen** → crisp 6–8s Greek MP3 with **burned-in EN subtitles**. | Real dated observation → plain-word farmer decision in Greek & English. |
| **02. Preprocessing Catch** | `0:45–1:45` | Split Stage (`/`): Phone left, X-Ray right. Flip `[Raw]` → `[Cleaned]` with 1 direct callout (or Trust Certificate + real observation) syncing phone verdict. Click 1 `fact_id`. Click 1 stop on **3-stop `mm` slider** showing read-only `assumptions` chip. | Deterministic QC catching sensor faults before any AI speaks; transparent assumptions. |
| **03. Multi-Question Agent & Live DS2** | `1:45–2:50` | **Recorded as 3 clean, readable sub-clips (never rushed!):**<br>(a) Unseen **Greek diagnostic** or **English arbitrary-dose (`25,5 mm` / `25 mm`) simulation** with enough screen time to read tool args, grounded values, `fact_ids[]`, and elapsed latency.<br>(b) Second distinct question + brief off-topic refusal.<br>(c) Real **`Verify Live DS2`** call showing exact endpoint, UTC comparison window, overlap count, and `DS2-LIVE` badge. | Works reliably on *more than one question*; real live DS2 integration. |
| **04. DS2 Data Product & Marketplace** | `2:50–3:25` | Show `DS2-LIVE` / `DS2-PATTERN` / `METHOD-REF` badges (max 2 citations), static DCAT-AP cleaned dataset (`obs_long.parquet`), held-out regression + adjudicated clean-data stat (or `"not assessed"`), and **Marketplace Helm chart screenshot** *(inserted only if uploaded!)*. | Complete DS2 ecosystem & Kubernetes/IDT deployability. |
| **05. Edited Closing Card** | `3:25–3:45` | Clean closing graphic: 3 verified stats + commit/chart/image release summary + *"QC & data-product service for any DS2 sensor dataspace — farmer app is consumer #1"* + repo link. | Crisp takeaway for fatigued judges. |
