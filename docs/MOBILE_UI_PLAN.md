# Mobile-First UI & Stage Presentation Plan (`frontend/`)

> **Owner:** Person B (Codex) — built Wed–Thu against frozen TypeScript types (`frontend/src/types/contracts.ts`) and golden fixtures (`contracts/fixtures/*.json`), with zero dependency on Friday's live DS2 sandbox.

---

## 1. Core UX Thesis
1. **Farmers are in the field, not at a desk** — and they do not read large blocks of text.
2. **Judges watch a 4-minute 1080p screen share** — they never read backend Python; they experience our preprocessing, sensor-fault detection, and DS2 API integration *through the UI*.
3. **Zero Prose Rule:** Every farmer card enforces `headline <= 8 words`, 3 fixed visual KPIs, 1-tap actions, and pre-rendered **8-second Greek/English audio (`🔊`)**—no scrolling chat essay walls.

---

## 2. One Codebase, Two Views (Live Phone + Synced DS2 X-Ray)

Build **one React + Vite + Tailwind + shadcn/ui + Recharts (TypeScript)** app exposing two routes over the exact same components:

| Route | Purpose | Layout |
| :--- | :--- | :--- |
| **`/mobile`** | **Real Farmer Field PWA** (usable on a real phone / scannable QR code) | Full-screen `390×844` mobile layout. High-contrast outdoor-readable warm light palette, `>= 48px` thumb targets, instant `EN \| ΕΛ` switch (`στρέμματα` in Greek), prominent bottom-thumb **🔊 Listen (8s)** button. |
| **`/`** | **4-Minute Jury Stage View** (1080p desktop screen share) | **Left (~38%):** Interactive phone frame rendering the *actual live `/mobile` component*.<br>**Right (~62%):** **Synced DS2 & Preprocessing X-Ray**—clicking a parcel, audio button, or slider on the phone immediately updates the right panel with `[Raw DS2]` ↔ `[Cleaned]` chart, `DINS` scorecard, What-If simulator, compact "Ask the Agronomist" chips, and 1-click **DS2 Proof**. |

*(Also include a 1-click button in the stage header to pop full-screen Mobile or show a QR code to `/mobile`.)*

---

## 3. Three Mobile Concepts to Prototype & Compare (Wed)

All 3 consume the exact same frozen `ActionCard` + `KPIValue` fixtures, so we can compare them side-by-side at 1080p (e.g. `/proto/1`, `/proto/2`, `/proto/3`) and refine the winner directly into production `frontend/`:

### Concept 1 — "Sunlight Field App" *(Tactile Weather-App Aesthetic)*
- **Vibe:** Crisp, calm utility app built for bright Thessaly sunlight (warm off-white canvas, slate ink, emerald/amber/crimson verdict banners).
- **Layout (top → bottom):** Parcel pill switcher → Huge Verdict Banner (`WATER TOMORROW 06:00` / `CHECK PROBE #3` / `NO WATER NEEDED`) → Tactile animated **Water Tank %** gauge with refill line → **Sensor Trust** & **Water/€ Savings** pills (with visible baseline: *"vs. fixed 3-day schedule"*) → Bottom thumb bar with **🔊 Listen (8s)** audio waveform player.

### Concept 2 — "Viber / WhatsApp Morning Briefing" *(Zero-Learning-Curve Messaging)*
- **Vibe:** Mirrors the messaging apps Greek growers already open at 6:00 AM.
- **Layout:** Clean daily briefing card arriving like a message, featuring a playable **▶ 0:08 Greek voice-note bubble**, compact visual Water Tank attachment + prevented-mistake ROI line, and **3 one-tap reply chips** (`Πότισε 06:00`, `Γιατί;`, `Τι αν δεν βρέξει;`) calling our 3 deterministic tools.

### Concept 3 — "One-Thumb Parcel Wallet" *(High-Contrast Card Stack)*
- **Vibe:** Apple-Wallet / glanceable vertical card deck sorted by urgency—zero menus or tabs.
- **Layout:** Each parcel card encodes reserve level via visual fill + crisp status edge so the 1 urgent field stands out in 1 second. Tapping expands/flips the card to reveal the Raw→Cleaned sparkline, What-If slider, and 1-tap `fact_ids[]` "Ask why" chips.

---

## 4. Required Components (Shared Across All Concepts)

1. **3 Fixed Core KPIs** *(sorted by `urgency_rank`; `stress_radar` conditional stretch only if VPD/RH exists)*:
   - `water_tank` (visual tank gauge + countdown; cleanly labels FAO-56 ET₀ fallback if moisture sensor missing)
   - `sensor_trust` (`DINS` Grade A–D shield; clearly flags Grade D excluded probes)
   - `water_savings` (mm / m³ per στρέμμα + € saved from slider/config, baseline pinned visibly)
2. **Pre-Rendered Audio Player (`🔊`):** Plays cached MP3 (`audio_url`) verified against current card text hash; hides cleanly if matching clip unavailable (no live browser STT/Web Speech mic fragility).
3. **Raw vs. Cleaned Recharts Toggle:** Single parcel chart toggling raw DS2 points (red `×` spikes & shaded flatline/outage bands) against the cleaned curve.
4. **What-If Irrigation & `€/m³` Slider:** Instant `<50ms` deterministic recalc via `POST /simulate` (marked hypothetical when irrigation logs are absent).
5. **Compact "Ask the Agronomist" Bar:** 3 one-click chips + free text routed strictly to Person A's 3 deterministic tools (`<=40`-word reply citing `fact_ids[]`, tool trace visible in DS2 Proof).
6. **DS2 Proof Panel / Drawer:**
   - Snapshot manifest header pill (`cached_snapshot` vs `live`, hash, timestamp, row counts, Demo Clock `Latest telemetry: <date>`).
   - **1-Click "Verify Live DS2"** button (`HTTP 200 • ms • dataset_id`, 10s cap).
   - Strict `REAL` vs `ALIGNED` badges (never mislabel local implementations as live DS2 modules).
   - Sensor QC summary (real Thessaly fault OR "Verified Trust Certificate") + labelled **"Fault Stress-Test"** P/R toggle.
   - 1-Click **Cleaned DS2 Data Product Download** (Parquet/CSV + inspectable DCAT-AP JSON-LD).

---

## 5. High-ROI Polish vs. Explicit Traps to Skip

- **DO polish:** High-contrast outdoor typography, generous whitespace, 1080p legibility, smooth 60fps slider updates, clean unavailable-metric states (driven by `CapabilityReport`), `DATA_SOURCE=fixtures|snapshot|live` switch.
- **DO NOT build:** Login/auth screens, onboarding wizards, dark/light theme toggles, heavy GIS maps (Leaflet/Mapbox), drag-and-drop KPI customizers, SSE streaming, or raw JSON dumps on the main canvas.
