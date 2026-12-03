# Mobile-First UI & Video Presentation Plan (`frontend/`)

> **Owner:** Person B (Codex only) — **~10 focused deliverables** built Thu afternoon–Fri against frozen TypeScript types (`frontend/src/types/contracts.ts`, frozen **Thu 14:30 EET**) and validated golden fixtures (`contracts/fixtures/*.json`, covering BOTH `fault` and `trust_certificate` hero stories).
> **Format:** 4-minute recorded 1080p60 video (no live demo, no live Q&A) + single-container DS2 Marketplace / IDT Kubernetes deployment (+15 bonus points).

---

## 1. Locked Design Decision (Zero Route Bloat)
- **Visual Direction Locked:** **Concept 1 — "Sunlight Field App"** (warm off-white outdoor-readable canvas, earthy slate ink, high-contrast status colors paired with redundant shapes `✓ / ⚠ / ✕`, `>= 18px` body text at 1080p).
- **Only 2 Routes (No `/desktop`, No `/proto/*`, No In-App Closing Slide, No Cloudflare QR Tunnel):**
  1. **`/mobile`** — Stripped-down responsive mobile web field view (`390×844` layout, `>= 48px` thumb targets, zero charts/jargon/prose).
  2. **`/`** — **Split Stage View** rendering the *actual live `/mobile` component* inside an interactive phone frame on the left (~36%) alongside a collapsible **X-Ray & Live Agent Panel** on the right (~64%) via click controls. *(Title & Closing cards are rendered cleanly in the video editor, saving frontend work!)*
- **Single-Origin API Rule (Mandatory for IDT Kubernetes Deployment):** Always call relative `/api/...` paths (`fetch("/api/status")`) — NEVER hardcode `http://localhost:8000`. In local dev, Vite proxies `/api` to FastAPI; in Docker / IDT Kubernetes, FastAPI serves the built `frontend/dist` SPA directly on port `8000`!

---

## 2. Exact Person B Deliverable Checklist (~10 Items Total)

### Frontend (`frontend/` — React + Vite + Tailwind + shadcn/ui + Recharts)
1. **`/mobile` (Concept 1 Sunlight):** Parcel switcher, Demo Clock date pill, Verdict banner, 3 fixed KPIs (`water_tank` tension reserve, `sensor_trust` A–D shield, `water_savings` with pinned read-only baseline), `EN | ΕΛ` toggle.
2. **Audio Player (`🔊`):** Reads Person A's `media_manifest.json` (4 cached MP3s: hero + backup × EN/EL, bound by `parcel_id`, `locale`, `card_skeleton_hash`, `sha256`, `caption_en`); drives **live EN captions + waveform** from playback time and keeps EN transcript visible if playback fails.
3. **`/` Split Stage Shell:** Interactive phone frame + collapsible X-Ray panel via click control (clean 1080p framing for OBS recording).
4. **Raw vs. Cleaned Chart:** Single Recharts toggle (2 states: verified blue vs. flagged red `✕` + grey raw trace) + 1 static on-curve callout + synced raw/cleaned verdict pair from Person A. Supports both `fault` and `trust_certificate` hero stories via config flag (with a real-observation line for `trust_certificate`).
5. **Inline `fact_id` Popovers:** Clicking any metric reveals the 2–3 underlying `GroundedFact` rows & timestamps.
6. **3-Stop Discrete `mm` Slider:** Looks up Person A's precomputed grid in snapshot JSON (`<5ms`, zero network lag) + **read-only** `assumptions` chip (`drip/sprinkler, area_ha, €/m³`).
7. **Live "Ask the Agronomist" Panel:** Free-text input + 3 starter chips calling `POST /api/ask` → displays live tool-call trace (max 1 allowlisted tool from `get_farm_status` / `get_parcel_diagnostics` / `simulate_irrigation_plan`), `<=40`-word grounded reply citing `fact_ids[]`, `planner_mode` indicator (`llm` vs `deterministic_fallback`), and explicit refusal/clarification/timeout states.
8. **DS2 Proof Section:** Snapshot manifest pill (`hash`, `fetched_at`, `data_span_days`, `cadence`, `DATA_SOURCE`), 3 distinct honest badges (**`DS2-LIVE`** shown only after a successful live call, **`DS2-PATTERN`**, **`METHOD-REF`** — max 2 citations visible), **"Verify Live DS2"** button (`comparable | not_comparable | unavailable` with overlap count & timestamps), static DCAT JSON-LD file link, and Person A's held-out regression / clean-data false-event stat.

### Thin FastAPI Wrapper (`services/agent_api/`) — Canonical `/api/*` Route Table Frozen Thu 14:30 EET
9. **Health, Snapshot & Static Endpoints:** `GET /healthz` (Kubernetes liveness/readiness), `GET /docs` (OpenAPI/Swagger), `GET /api/status`, `GET /api/parcels`, `GET /api/parcels/{id}`, static `/api/audio/{filename}`, `/api/ds2/dcat.jsonld`, `/api/ds2/clean.parquet`, AND static SPA serving of `frontend/dist` (fallback to `index.html` for `/` and `/mobile` when running in Docker/IDT!).
10. **Live Agent & Live DS2 Endpoints:**
    - `POST /api/ask`: 1 bounded LLM tool-planner call (max 1 allowlisted tool, 3s deadline, resolves parcels by ID/name/crop in EN or EL, accepts any valid `planned_mm` in `[0, 100]`, direct tool-output number rendering) + **mandatory bilingual zero-API-key deterministic intent/entity fallback** so the container works reliably across arbitrary questions when organizers deploy the Helm chart on IDT without private LLM keys!
    - `POST /api/ds2/verify-live`: Pure pass-through to Person A's `verify_live()` (which owns the 1-retry / timeout / circuit breaker and UTC-window QC diff).

### Canonical Snapshot Bundle Path (`SNAPSHOT_DIR=data/snapshots/latest`)
Person A writes (and `make accept-handoff` checksums) all bundle artifacts under `data/snapshots/latest/`:
- `obs_long.parquet` · `handoff_manifest.json` · `slider_grid.json` · `dcat.jsonld` · `media_manifest.json` · `audio/*.mp3` (4 clips)

---

## 3. Explicitly Cut (Do NOT Build)
- `/proto/1–3`, `/desktop`, in-app Closing Slide route, and Cloudflare Pages / `cloudflared` QR tunnels.
- Keyboard hotkeys (`1/2/3/Q`) and 15-second animated Before/After reveal.
- `€/m³` continuous slider, live token-benchmark card, 20-dot quantile strip, mobile hatching, `stress_radar`, SSE streaming, GIS maps, login/auth, or dark/light toggle.
