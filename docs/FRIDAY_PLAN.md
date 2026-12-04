# DS2 Greece Hackathon — Friday Battle Plan (v7 — MVP Rescue)

> **§0 of `AGENTS.md` overrides this file where they conflict.** Sections 1, 2 and 5 are reference; §2 (Helm) is a **stretch goal**.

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

## 2. +15 Bonus Points — STRETCH ONLY (start only if the container works by 15:00)
Instead of assuming "first-try boot", our Helm chart passes one strict **Chart Acceptance Test** on Thursday night AND Friday release:
1. **Single Multi-Stage Container (`Dockerfile`, `linux/amd64`):** Binds `0.0.0.0:8000`, runs **1 Uvicorn worker** as `UID 1000`, mounts writable `emptyDir` at `/tmp`, builds `/tmp/agri.duckdb` once at startup before `/healthz` readiness passes (independent DuckDB cursors per request; `verify_live()` never mutates served snapshot).
2. **Chart Defaults:** Helm `values.yaml` defaults to `DATA_SOURCE=snapshot`, resolves the baked bundle at absolute path `/app/data/snapshots/latest`, derives hero narrative from `handoff_manifest.json`, injects optional credentials via Kubernetes `Secret` refs, and starts with **zero dependency on remote services or `localhost:8001`**.
3. **Stripped-Prefix Ingress Safety:** Uses one configurable external base (`APP_BASE_PATH` / Vite relative base `./` / FastAPI `root_path`) so assets, router, API, audio, downloads, and `/docs` work **both at `/` AND behind a stripped prefix (e.g. `/agrisense/`)**. SPA fallback serves `index.html` **ONLY on `/` and `/mobile`** so missing `/api/*` or `/api/audio/*` paths return real HTTP 404s.
4. **Zero-Key Cold-Install Verification:** Anonymously pull the pinned `linux/amd64` public GHCR image, run with `--read-only --tmpfs /tmp` and declared memory limit (`256Mi–512Mi`), **zero LLM/DS2 keys**, restart container, open `/mobile` via root and stripped prefix, play audio, and execute a fresh Greek `POST /api/ask` question. Package `.tgz` into `dist/charts/` and record `(git_commit, bundle_hash, chart_version, image_digest)` in `dist/charts/release_manifest.json`.

---

## 3. Thursday Status — Missed (Superseded)
The Thursday vertical slice, container and Helm rehearsal did not happen. The contract freeze was moved to
**Fri 10:15 EET** and is now committed: `contracts/models.py` (`CONTRACT_VERSION = 1.0.0`), the generated
`frontend/src/types/contracts.ts`, the worked fixture `contracts/fixtures/bundle_state.json`, one example per
`/api/*` response and edge state in `contracts/fixtures/api/`, and the 3 tool signatures in
`services/preprocess/tools.py`, which already run against the fixture. Guard: `make contract-check`.

---

## 4. Friday Dec 4 Runbook — MVP (A produces data, B shows it)

| Window (EET) | Person A — data & brains | Person B — API, UI & video |
| :--- | :--- | :--- |
| **≤10:15** | `git pull && uv sync && make contract-check`. Both read `contracts/models.py` + `contracts/fixtures/` together (10 min). | Same. |
| **10:15–11:00** | Synthetic Watermark series with seeded faults (stuck, spike, outage) → `obs_long` in DuckDB → QC (range, stuck-vs-outage via received uplinks, simple Hampel) → `SensorScorecard`. | FastAPI in `services/agent_api/` serving the fixture: `/healthz`, `/api/status`, `/api/parcels`, `/api/parcels/{id}`, `/api/audio/*`, SPA on `/` + `/mobile` only. Scaffold Vite + React + Tailwind (`base: './'`), import `contracts.ts`. |
| **11:00–11:20** | DS2 recon: auth + endpoints, profile 1 feed with `scripts/profile_raw.py`. **11:20 mentor gate:** auth, Marketplace upload procedure, IDT ingress prefix, data redistribution permission. | `/mobile`: parcel switcher, Demo Clock pill, verdict banner, 3 KPIs, EN/ΕΛ toggle. |
| **11:20–12:15** | Map 1 real feed into `obs_long` (`services/ds2_ingest/schema_map.yaml`: units, polarity, UTC, `uplink_id`). | `/mobile` done incl. transcript + 🔊 player (transcript stays if audio fails). Start deterministic EN/EL router for `/api/ask` calling `tools.py`. |
| **12:15 merge** | Push real `obs_long` + first real `bundle_state.json` to `data/snapshots/latest/`. | Switch to `DATA_SOURCE=snapshot`; check that real parcel names and ranges render. |
| **12:15–13:30** | Verdict table + KPIs + facts on real data; `tools.py` reads the real bundle. Hunt for a real fault; if none, pick `trust_certificate` hero. | `/api/ask` fallback complete: parcel by name/crop/Greek accents, `25,5` decimal comma, any `0–100 mm`, clarification, out-of-range, off-topic refusal. |
| **13:30 STORY LOCK (15 min, together)** | Lock hero parcel, verdict, source record, hero mode, Demo Clock date. | Same. |
| **13:30–15:00** | `verify_live()` (1 real DS2 call, plain timeout → `VerifyLiveResponse`). Record 2–4 MP3s (hero EN/EL, + backup). `Dockerfile`. | LLM planner on top of fallback (3 s budget). `/` split stage: phone frame + X-Ray (raw-vs-cleaned chart, fact popovers, Ask panel, Verify Live button, badges). |
| **15:00 merge** | Container builds + runs with zero keys. | Pair: ask 10+ unseen questions in both modes, EN & EL; log failures. |
| **15:00–15:30** | Fix bugs from the question run. **HARD CODE FREEZE 15:30.** | Fix bugs from the question run. |
| **15:30–17:00** | *Stretch:* Helm chart → Marketplace upload (only if container is solid). Export to official repo (`scripts/export_to_hackathon_repo.sh`). Co-narrate ~20 min. | **Record + edit the video** (storyboard §5). Playable MP4 ≤ 3:50 exported by **17:00**. |
| **17:00–18:00** | Push official repo; confirm Marketplace/IDT status. Submit links by **18:00**. | Upload video; verify playback in an incognito window by **17:30**. Re-check submitted links. |

**If something slips:** cut in this order — Helm/Marketplace → LLM planner (fallback-only is still a working agent) → `verify_live` (show `unavailable` honestly) → X-Ray chart. Never cut the video slot.

---

## 5. Modular 5-Scene Video Storyboard *(Target 3:45, Hard Cap 4:00 — Zero Crammed 60s Takes!)*

| Scene | Time | Screen & Capture Approach | What Judges Clearly See |
| :--- | :--- | :--- | :--- |
| **01. Cold Open (Field)** | `0:00–0:45` | Fullscreen crisp `/mobile`. Announce **Demo Clock date** in first 15s. Show Verdict, Tension Reserve Tank, A–D Trust Shield, and signed scenario difference (*over named area & horizon*). Tap **🔊 Listen** → crisp 6–8s Greek MP3 with **burned-in EN subtitles**. | Real dated observation → plain-word farmer decision in Greek & English. |
| **02. Preprocessing Catch** | `0:45–1:45` | Split Stage (`/`): Phone left, X-Ray right. Flip `[Raw]` → `[Cleaned]` with 1 direct callout (or Trust Certificate + real observation) syncing phone verdict. Click 1 `fact_id`. Show the read-only `assumptions` chip (area, tariff, irrigation type). | Deterministic QC catching sensor faults before any AI speaks; transparent assumptions. |
| **03. Multi-Question Agent & Live DS2** | `1:45–2:50` | **Recorded as 3 clean, readable sub-clips (never rushed!):**<br>(a) Unseen **Greek diagnostic** or **English arbitrary-dose (`25,5 mm` / `25 mm`) simulation** with enough screen time to read tool args, grounded values, `fact_ids[]`, and elapsed latency.<br>(b) Second distinct question + brief off-topic refusal.<br>(c) Real **`Verify Live DS2`** call showing exact endpoint, UTC comparison window, overlap count, and `DS2-LIVE` badge. | Works reliably on *more than one question*; real live DS2 integration. |
| **04. DS2 Data Product & Marketplace** | `2:50–3:25` | Show `DS2-LIVE` / `DS2-PATTERN` / `METHOD-REF` badges (max 2 citations), cleaned `obs_long` data product (Parquet download), proof stats (or honest `"not assessed"`), and **Marketplace Helm chart screenshot** *(only if uploaded)*. | Complete DS2 ecosystem & Kubernetes/IDT deployability. |
| **05. Edited Closing Card** | `3:25–3:45` | Clean closing graphic: 3 verified stats + commit/chart/image release summary + *"QC & data-product service for any DS2 sensor dataspace — farmer app is consumer #1"* + repo link. | Crisp takeaway for fatigued judges. |
