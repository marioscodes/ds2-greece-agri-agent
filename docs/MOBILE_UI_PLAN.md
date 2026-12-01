# Mobile-First UI & Stage Presentation Plan (`frontend/`)

> **Owner:** Person B (Codex only) — **~12 focused deliverables** built Wed–Thu against frozen TypeScript types (`frontend/src/types/contracts.ts`, frozen **Wed 14:00**) and validated golden fixtures (`contracts/fixtures/*.json`, covering BOTH `fault` and `trust_certificate` hero stories).

---

## 1. Locked Design Decision (Zero Route Bloat)
- **Visual Direction Locked:** **Concept 1 — "Sunlight Field App"** (warm off-white outdoor-readable canvas, earthy slate ink, high-contrast status colors paired with redundant shapes `✓ / ⚠ / ✕`, `>= 18px` body text at 1080p so it survives 720p Zoom compression).
- **Only 2 Routes (No `/desktop`, No `/proto/*`):**
  1. **`/mobile`** — Stripped-down responsive mobile web field view (`390×844` layout, `>= 48px` thumb targets, zero charts/jargon/prose — no offline service-worker/PWA installability required).
  2. **`/`** — **2-State Keynote Stage View** using click controls only: **Stage** (Phone frame left ~36% rendering the *actual live `/mobile` component*, with X-Ray panel right ~64% collapsible within Stage) and **Closing** (clean summary slide).

---

## 2. The 2 Stage States (Clean 3:30 Run-of-Show)

| State | Screen Layout | Exact Elements Shown |
| :--- | :--- | :--- |
| **State 1 — Stage (`/` with collapsible X-Ray)** | **0:00–0:40:** X-Ray collapsed → Phone Spotlight.<br>**0:40–3:05:** X-Ray expanded → Phone stays visible left (~36%) while X-Ray opens right (~64%). *(Crossfade `<=300ms`; click controls only.)* | **Left (`/mobile`):** Demo Clock date badge (announced in first 10s to prevent December seasonality confusion!), parcel pills, Verdict (`WATER` / `CHECK_SENSOR` / `NO_WATER`), Tension Reserve Tank gauge, A–D Trust Shield (`✓ / ⚠ / ✕`), Prevented-Mistake ROI pill, `EN \| ΕΛ` toggle, **🔊 Listen** button with **live EN captions (driven by media playback time, transcript stays visible if playback fails) + animated waveform**.<br>**Right (X-Ray):** `[Raw]` ↔ `[Cleaned]` Recharts overlay (2 visual states: verified blue vs. flagged red `✕` + grey raw trace + 1 static on-curve callout; syncs Person A's precomputed raw/cleaned verdict pair on phone), clickable `fact_id` popovers, **1 discrete 3-stop `mm` slider** (instant lookup on Person A's precomputed grid + **read-only `assumptions` chip**), **"Ask the Agronomist"** box (3 starter chips + live free-text `POST /api/ask` tool-planner showing live tool trace), and **DS2 Proof** section. |
| **State 2 — Closing** | **3:05–3:30:** Clean fullscreen summary slide. | 3 crisp verified stats supplied by Person A (incl. context token count *"LLM sees N tokens; every number traces to a `fact_id`"*), reuse pitch (*"QC & data-product service for any DS2 sensor dataspace — farmer app is consumer #1"*), and optional **small static QR + short URL** (*"scan after"*) ONLY if static Cloudflare Pages `/mobile` build is deployed by Thu 18:00 (NO live `cloudflared` tunnel!). |

---

## 3. Exact Person B Deliverable Checklist (~12 Items Total)

### Frontend (`frontend/` — React + Vite + Tailwind + shadcn/ui + Recharts)
1. **`/mobile` (Concept 1 Sunlight):** Parcel switcher, Demo Clock date pill, Verdict banner, 3 fixed KPIs (`water_tank` tension reserve, `sensor_trust` A–D shield, `water_savings` with pinned read-only baseline), `EN | ΕΛ` toggle.
2. **Audio Player (`🔊`):** Reads Person A's `media_manifest.json` (4 cached MP3s: hero + backup × EN/EL, bound by `parcel_id`, `locale`, `card_skeleton_hash`, `sha256`, `caption_en`); drives **live EN captions + waveform** from playback time and keeps EN transcript visible if playback fails.
3. **`/` 2-State Stage Shell:** Interactive phone frame + collapsible X-Ray panel (State 1: Stage) + State 2: Closing slide toggle via click controls.
4. **Raw vs. Cleaned Chart:** Single Recharts toggle (2 states: verified vs. flagged red `✕` + grey raw trace) + 1 static on-curve callout + synced raw/cleaned verdict pair from Person A. Supports both `fault` and `trust_certificate` hero stories via config flag (with a real-observation line for `trust_certificate`).
5. **Inline `fact_id` Popovers:** Clicking any metric reveals the 2–3 underlying `GroundedFact` rows & timestamps.
6. **3-Stop Discrete `mm` Slider:** Looks up Person A's precomputed grid in snapshot JSON (`<5ms`, zero network lag, no continuous-drag Zoom smear) + **read-only** `assumptions` chip (`drip/sprinkler, area_ha, €/m³`).
7. **Live "Ask the Agronomist" Panel:** Free-text input + 3 starter chips calling `POST /api/ask` → displays live tool-call trace (max 1 allowlisted tool from `get_farm_status` / `get_parcel_diagnostics` / `simulate_irrigation_plan`), `<=40`-word grounded reply citing `fact_ids[]`, and explicit refusal/clarification/timeout states.
8. **DS2 Proof Section:** Snapshot manifest pill (`hash`, `fetched_at`, `data_span_days`, `cadence`, `DATA_SOURCE`), 3 distinct honest badges (**`DS2-LIVE`** shown only after a successful live call, **`DS2-PATTERN`**, **`METHOD-REF`** — max 2 citations visible), **"Verify Live DS2"** button (`comparable | not_comparable | unavailable` with overlap count & timestamps), static DCAT JSON-LD file link, and Person A's held-out regression / clean-data false-event stat.
9. **Closing Slide:** 3 stats + reuse pitch + optional static QR/URL (*"scan after"*, only if deployed by Thu 18:00).

### Thin FastAPI Wrapper (`services/agent_api/`) — Canonical `/api/*` Route Table Frozen Wed 14:00
10. **Snapshot Read Endpoints:** `GET /api/status` (manifest, `CapabilityReport`, hero ID/narrative, closing & proof stats), `GET /api/parcels`, `GET /api/parcels/{id}` (parcel card, raw/cleaned series & verdict pair, 3-stop slider grid, `assumptions`, `facts`, `media_manifest` slice).
11. **Live Agent & Live DS2 Endpoints:** `POST /api/ask` (1 bounded LLM tool-planner call, max 1 allowlisted tool, 3s deadline, arg validation against active snapshot & 3 stops, direct tool-output number rendering) and `POST /api/ds2/verify-live` (pure pass-through to Person A's `verify_live()`, which owns the 1-retry / timeout / circuit breaker and UTC-window QC diff).
12. **Static Serving:** Serves the 4 cached MP3s (`/api/audio/*`) and Person A's static DCAT-AP JSON-LD + clean Parquet (`/api/ds2/dcat.jsonld`, `/api/ds2/clean.parquet`).

---

## 4. Explicitly Cut (Do NOT Build)
- `/proto/1–3` and `/desktop` separate route.
- 4 hotkeys (`1/2/3/Q`) and 15-second animated Before/After reveal.
- Live `cloudflared` tunnel QR or "scan now" ask.
- `€/m³` continuous slider, live token-benchmark card, 20-dot quantile strip, mobile hatching, `stress_radar`, SSE streaming, GIS maps, login/auth, or dark/light toggle.
