# AgriSense DS2 · Person A Data Segment (Read-Aloud Script)

Target runtime: **70–75 seconds** (~170 spoken words). Shot cues are off-mic. Start on **O11.1**.

---

## 0:00–0:15 · Opening & Farmer Card
- **Show:** `/mobile` on O11.1 with demo clock visible; toggle **EN → ΕΛ** (backup frame: `docs/media/farm_cards.png`).
- **Read aloud:**
  “Our observation clock is **15 July 2025**, 2 a.m. in Athens — real AgroNIT telemetry from Greece. On peach field O11.1, the grower sees one plain-word action in English or Greek: ‘Ελέγξτε τον αισθητήρα 24 πριν ποτίσετε’ — check probe 24 before watering.”

## 0:15–0:35 · 14-Day Raw vs. Cleaned X-Ray
- **Show:** `/` X-Ray chart for O11.1 over the 14-day window; toggle **Raw → Cleaned** and open the air-gap fact (backup frame: `docs/media/hero_raw_vs_cleaned.png`).
- **Read aloud:**
  “Raw data says ‘Water’ because probe 24 sat at its 200 kPa dry ceiling for all 314 hourly readings in this 14-day window — even after 94.2 millimetres of logged irrigation on 4 July. Our deterministic quality checks flag that 249-hour air-gap and flip the verdict to ‘Check sensor’.”

## 0:35–0:53 · 18-Field Blast Radius
- **Show:** `docs/media/blast_radius.png` (or O11.1 shared-fields and history facts in X-Ray).
- **Read aloud:**
  “That single probe is the only soil sensor for 18 DS2 fields. History shows it has been pinned since 1 April 2024 — 99.4 percent of readings, ignoring 11 irrigations totalling 784.2 millimetres. Catching it once protects all 18 fields.”

## 0:53–1:06 · Live DS2 Verification
- **Show:** Click **Verify Live** on `/`; hold on `229/229` overlap, QC flag agreement, and the `DS2-LIVE` badge (backup frame: `docs/media/closing_card.png`).
- **Read aloud:**
  “We verify live against AgroNIT’s DS2 API: all 229 overlapping readings match our snapshot and every quality flag agrees.”
- *Off-mic contingency:* If the live call times out, keep the status visible and note that the prior verified run matched 229/229 readings with full flag agreement.

## 1:06–1:15 · Caveat & Parquet Export
- **Show:** `obs_long` Parquet download link, then cut to `docs/media/closing_card.png`.
- **Read aloud:**
  “Hourly means have no uplink IDs, so we infer outages from gaps — and export cleaned `obs_long` Parquet for any consumer.”
