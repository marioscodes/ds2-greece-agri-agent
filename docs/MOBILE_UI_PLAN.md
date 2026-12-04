# Mobile-First UI & Video Presentation Plan (`frontend/`)

> **Friday MVP update:** `AGENTS.md` §0 overrides this file. Build against the **committed contract**:
> `frontend/src/types/contracts.ts` (generated, do not edit) and the example responses in `contracts/fixtures/api/*.json`
> (one per endpoint and edge state). Serve `contracts/fixtures/bundle_state.json` while `DATA_SOURCE=fixtures`.
> **Cut for MVP:** item 6 (3-stop slider; the Ask panel covers dose simulation), DCAT JSON-LD link, `handoff_manifest`
> checksum checks, and the regression stat (show `proof_stats` strings as-is, which may be `"not assessed"`).
> Audio: 🔊 only where `card.audio` is non-empty; fixture MP3s don't exist yet, so the player must fall back to the transcript.

> **Owner:** Person B (Codex only) — **~10 focused deliverables** built Fri against frozen TypeScript types (`frontend/src/types/contracts.ts`, frozen **Fri 10:15 EET**) and 1 complete worked fixture example (`fault` & `trust_certificate` shapes + edge states; frozen **shape** vs. replaceable Friday **values**).
> **Format:** 4-minute recorded video (no live demo, no live Q&A) + single-container DS2 Marketplace / IDT Kubernetes deployment (+15 bonus points).

---

## 1. Locked Design Decision (Zero Route Bloat & Subpath-Ingress Safe)
- **Visual Direction Locked:** **Concept 1 — "Sunlight Field App"** (warm off-white outdoor-readable canvas, earthy slate ink, high-contrast status colors paired with redundant shapes `✓ / ⚠ / ✕`, `>= 18px` body text at 1080p).
- **Only 2 Routes (No `/desktop`, No `/proto/*`, No In-App Closing Slide, No Cloudflare QR Tunnel):**
  1. **`/mobile`** — Stripped-down responsive mobile web field view (`390×844` layout, `>= 48px` thumb targets, zero charts/jargon/prose).
  2. **`/`** — **Split Stage View** rendering the *actual live `/mobile` component* inside an interactive phone frame on the left (~36%) alongside a collapsible **X-Ray & Live Agent Panel** on the right (~64%) via click controls. *(Title & Closing cards are added in the video editor!)*
- **Subpath-Safe Base URL Rule (Mandatory for +10 IDT Deploy Bonus):**
  - NEVER hardcode `http://localhost:8000` AND NEVER use root-absolute `fetch("/api/status")` that escapes a stripped ingress prefix (e.g., `https://idt.ds2.eu/agrisense/`).
  - Configure **one external base path** (`APP_BASE_PATH` / Vite `base: './'` / relative `./api/...` helper + FastAPI `root_path`) for assets, router, API calls, audio, DCAT downloads, and `/docs`.
  - Serve the SPA `index.html` fallback **ONLY on explicit UI routes (`/` and `/mobile`)** — missing `/api/*` or `/api/audio/*` paths MUST return real HTTP 404s!

---

## 2. Exact Person B Deliverable Checklist (~10 Items Total)

### Frontend (`frontend/` — React + Vite + Tailwind + shadcn/ui + Recharts)
1. **`/mobile` (Concept 1 Sunlight):** Parcel switcher, Demo Clock date pill, Verdict banner, 3 fixed KPIs (`water_tank` tension reserve, `sensor_trust` A–D shield, `water_savings` signed scenario difference over named area & horizon), `EN | ΕΛ` toggle.
2. **Audio Player (`🔊`):** Reads `media_manifest.json` slice for the 2 audio-enabled parcels (hero + backup × EN/EL; other parcels show EN/EL text transcript without 🔊). Renders **whole-clip EN captions + animated waveform** bound to playback time; transcript stays visible if playback fails.
3. **`/` Split Stage Shell:** Interactive phone frame + collapsible X-Ray panel via click control (clean 1080p framing for OBS capture).
4. **Raw vs. Cleaned Chart:** Single Recharts toggle (2 states: verified blue vs. flagged red `✕` + grey raw trace) + 1 static on-curve callout + synced raw/cleaned verdict pair from `bundle_state.json`. Supports both `fault` and `trust_certificate` hero stories (with a real-observation line for `trust_certificate`).
5. **Inline `fact_id` Popovers:** Clicking any metric reveals the 2–3 underlying `GroundedFact` rows & timestamps.
6. **3-Stop Discrete `mm` Slider:** Instant lookup on `slider_grid.json` (`<5ms`, UI constrained to 3 stops) + **read-only** `assumptions` chip (`drip/sprinkler, area_ha, €/m³`, declared schedule horizon).
7. **Live "Ask the Agronomist" Panel:** Free-text input + 3 starter chips calling `POST ./api/ask` → displays live tool-call trace (max 1 allowlisted tool from `get_farm_status` / `get_parcel_diagnostics` / `simulate_irrigation_plan`), grounded reply citing `fact_ids[]`, `planner_mode` (`llm` vs `deterministic_fallback`), measured latency, and explicit refusal/clarification/timeout states.
8. **DS2 Proof Section:** Snapshot manifest pill (`bundle_version`, `fetched_at`, `data_span_days`, `cadence`, `DATA_SOURCE`), 3 distinct honest badges (**`DS2-LIVE`** shown only after a successful live call, **`DS2-PATTERN`**, **`METHOD-REF`** — max 2 citations visible), **"Verify Live DS2"** button (`comparable | not_comparable | unavailable` with overlap count & timestamps), static DCAT JSON-LD + Parquet links, and Person A's held-out regression / clean-data false-event stat (or `"not assessed"`).

### Thin FastAPI Wrapper (`services/agent_api/`) — Canonical `/api/*` Route Table Frozen Thu 14:30 EET
9. **Health, Snapshot & Static Endpoints:**
   - `GET /healthz` (ready only after `/tmp/agri.duckdb` startup build completes) & `GET /docs` (OpenAPI/Swagger)
   - `GET /api/status` (reads `handoff_manifest.json` + `bundle_state.json`: manifest, `CapabilityReport`, hero ID/narrative, proof stats)
   - `GET /api/parcels` (sorted parcel summaries + comparison fields for `get_farm_status`)
   - `GET /api/parcels/{id}` (parcel card, raw/cleaned series & verdict pair, `slider_grid` slice, `assumptions`, `facts`, `media_manifest` slice)
   - Static `/api/audio/{filename}` (from `SNAPSHOT_DIR/audio/`), `/api/ds2/dcat.jsonld` (from `SNAPSHOT_DIR/dcat.jsonld`), `/api/ds2/clean.parquet` (explicitly mapped to `SNAPSHOT_DIR/obs_long.parquet`)
   - Explicit UI SPA routes ONLY (`/` and `/mobile` serving `frontend/dist/index.html`) — never swallow `/api/*` 404s!
10. **Live Agent & Live DS2 Endpoints:**
    - `POST /api/ask`: **Single executable contract across BOTH modes** (`1` configured LLM provider + mandatory bilingual EN/EL deterministic fallback). One **3.0s total wall-clock budget** (reserving fallback time on invalid key, timeout, rate limit, or invalid args), validate before execution, max 1 allowlisted tool, handles Greek accents/aliases & decimal comma (`25,5 mm`), accepts any finite `0–100 mm`, emits deterministic `fact_ids` for arbitrary simulations, answers comparisons from `get_farm_status()` fields, and handles unknown/ambiguous parcel, missing data, out-of-range dose, and off-topic refusal cleanly.
    - `POST /api/ds2/verify-live`: Pure pass-through to Person A's `verify_live()` (owns single-deadline retry/circuit breaker, UTC comparison window QC diff, never mutates served snapshot, reports successful call / matched coverage / unavailable distinctly).

---

## 3. Canonical Snapshot Bundle Layout (`SNAPSHOT_DIR=/app/data/snapshots/latest` in Container)
Every release bundle under `data/snapshots/latest/` contains:
- `obs_long.parquet` → served at `/api/ds2/clean.parquet` and loaded into `/tmp/agri.duckdb` at startup
- `bundle_state.json` → precomputed cards, `facts`, raw/cleaned chart series, raw/cleaned verdict pairs, parcel aliases, `assumptions`, `CapabilityReport`, and `proof_stats`
- `slider_grid.json` → precomputed 3-stop UI `mm` grid lookup
- `dcat.jsonld` → static DCAT-AP descriptor served at `/api/ds2/dcat.jsonld`
- `media_manifest.json` → binds `(parcel_id, locale, card_skeleton_hash, final_spoken_text, caption_en, duration_s, audio_path, sha256)` for the 4 clips under `audio/*.mp3`
- `handoff_manifest.json` → immutable `bundle_version`, `CONTRACT_VERSION`, `hero_parcel_id`, `hero_narrative`, `fetched_at`, `data_span_days`, `cadence`, and SHA-256 checksums of all payload files above (**excluding `handoff_manifest.json` itself**)

---

## 4. Explicitly Cut (Do NOT Build)
- `/proto/1–3`, `/desktop`, in-app Closing Slide route, and Cloudflare Pages / `cloudflared` QR tunnels.
- Keyboard hotkeys (`1/2/3/Q`) and 15-second animated Before/After reveal.
- `€/m³` continuous slider, live token-benchmark card, 20-dot quantile strip, mobile hatching, `stress_radar`, SSE streaming, GIS maps, login/auth, or dark/light toggle.
