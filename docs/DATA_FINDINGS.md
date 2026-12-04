# DS2 AgroNIT Greece Pilot — Real-Data Findings

Audit of four 14-day summer hourly (`1h`) windows from the AgroNIT DS2 public dataplane (`greek-soil-weather-timeseries` + `field-irrigation-v2`), evaluated with `services.preprocess.qc.run_qc` on deduplicated `obs_long` rows (216,502 total obs).

> **Geographic note (DS2 source metadata):** Although the pilot is often referred to as Thessaly, DS2 source metadata places the four demo parcels across multiple Greek prefectures: **`A49.1` is in Thessaloniki prefecture** and **`D3.1` is in Drama prefecture** (while `O11.1` and `Z1.1` are in Thessaly).

## Headline Findings
- **Massive fan-out from few physical probes (18-field hero blast radius):** 53–54 fields in 2024-07 / 2025-06 / 2025-07 share only **4–5 physical Watermark probes** (up to 24 fields on `gateway_25/node_1`). Critically, the hero probe **`gateway_24/node_1` (`O11.1`) is the only soil probe for 18 fields** (`O11.1.gateway_24/node_1.shared_fields = 18`), so one stuck probe contaminates a third of the pilot.
- **Persistent 15-month probe failure on O11.1 (`gateway_24/node_1`):** Healthy in Jan–Mar 2024 (0% ≥ 199 kPa), first pinned at 200 kPa on **2024-04-01 10:00 Athens**, stayed ≥ 199 kPa through 2024–2025 (`99.4%` of readings, ignoring `11` irrigations / `784.2 mm`, `AIR_GAP`), and went dark after **2025-07-14 15:00 Athens**.
- **Sentinel corruption amplified by hourly averaging:** Up to **19.88%** of all sensor readings in 2025-07 are raw `-1000` fault sentinels (`67.45%` of `air_temp`/`rh`), and another **8.51%** (`1,260/14,812`) of `air_temp`/`rh` sit in `(-999, -1)` because `-1000` is averaged into hourly `mean` buckets.
- **Intermittent outages & missing uplink IDs:** API serves hourly means with no uplink IDs (`uplink_test_available=False`), so flat runs cannot be separated from radio dropouts; `gateway_66` loses **52.1%** of hours (175/336) in 2025-07 via a 105 h outage plus recurring 9–10 h dropouts biased toward overnight hours.
- **Known QC gap — `Z1.1` intermittent open-circuit plateau (issue #10):** On **7 Jul 2025**, `Z1.1` (`gateway_1/node_180`) jumps from ~`3` → `200 kPa` within an hour, holds a 4-hour dry-ceiling plateau, and drops back to ~`3 kPa`, yet passes current QC. A `40 kPa/h` drying-rate rule catches it but degrades `Z1.1` trust `B → D`, so it was intentionally not shipped in the MVP.

## Per-Window Summary (QC event counts: field-series / distinct sensor-start)

| Window (14 d, 1 h) | Obs | Fields (soil) | Soil probes | `-1000` (% sensor obs) | `air/rh` in `(-999,-1)` | AIR_GAP | STUCK | OUTAGE | SPIKE | `gateway_24` (O11.1) ≥ 199 kPa |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2024-07-01..15 | 104,772 | 54 (53) | 5 | 2.57% (2,688) | 0.00% (0) | 14 / 7 | 46 / 5 | 180 / 36 | 95 / 5 | 334/336 (99.4%) |
| 2025-06-01..15 | 48,717 | 53 (51) | 5 | 9.03% (4,392) | 0.00% (0) | 5 / 2 | 56 / 4 | 651 / 56 | 10 / 4 | 122/122 (100%) |
| 2025-07-01..15 | 50,314 | 54 (27) | 4 | 19.88% (9,990) | 8.51% (1,260) | 15 / 10 | 452 / 26 | 451 / 72 | 2 / 2 | 314/314 (100%) |
| 2025-08-01..15 | 12,699 | 15 (13) | 5 | 0.00% (0) | 0.00% (0) | 0 / 0 | 3 / 1 | 145 / 50 | 19 / 9 | Offline (0 obs) |

## Deep-Dive Issues

### 1. O11.1 (`gateway_24/node_1`) Air-Gap Story
- **Onset:** Single-field history for O11.1 (`5eda5e3563972c362fbc4e58`) shows normal tension in Jan–Mar 2024 (`1.6–171.4 kPa`, `0/1,794` ≥ 199 kPa). Pinning began **2024-04-01 10:00 Athens**: `98.0%` ≥ 199 kPa in Apr, `99.8%` May, `99.7%` Jun, `99.4%` in 2024-07-01..15 (only two brief dips to `188.99` and `186.50 kPa` on Jul 3–4 after a `66.3 mm` irrigation, then pinned through a `57.2 mm` irrigation on Jul 12 → `AIR_GAP` 68 h), and `100%` in Aug–Sep 2024.
- **2025 degradation & death:** After returning **2025-01-21 21:00 Athens**, tension remained pinned (`100%` in 2025-06 and 2025-07; O11.1 `94.2 mm` on 2025-07-04 → `AIR_GAP` 249 h, plus 14 sibling fields), `soil_temp` locked at **`-270.74 °C`** (`2,196/2,196` in 2025-06; `5,634/5,652` in 2025-07, plus one `+2707.04 °C` hour), and `air_temp`/`rh` emitted `-1000`. Note: O11.1's 2025-06-07 `76.9 mm` irrigation fell inside a 92 h gateway outage (`06/06 18:00–10/06 14:00`), so O11.1 did not meet the 6-point hold rule though 5 sibling fields on `gateway_24` did. Zero records exist after `2025-07-14 15:00` (offline in 2025-08).

### 2. `-1000` Sentinels & Mean-Bucket Poisoning
- Raw `-1000` error sentinels appear in `air_temp`/`rh` on `gateway_17/node_1` (2024-07: `100%`, 2,688 obs across 4 fields) and `gateway_24/node_1` (2025-06: 4,392 obs; 2025-07: 9,990 obs = `67.45%` of all `air_temp`/`rh`).
- Because the API computes `aggregation: "mean"` over sub-hourly packets without stripping `-1000`, partial-fault hours in 2025-07 on `gateway_24/node_1` yield **1,260 poisoned hourly means** (`720 air_temp`, `540 rh`, `8.51%` of `air_temp`/`rh`) spanning `-734.63` to `-301.31` (e.g., `rh = -734.63` at `2025-07-08 21:00`, consistent with 3×`-1000` + 1 real reading). These slip past a naive `value != -1000` filter.

### 3. Shared Probes & Hero Blast Radius ("Not Independent Sensors")
- API `meta.sharedSources` explicitly states: *"Fields assigned the same source share measurements; these are not independent sensors."*
- **Hero probe blast radius (`O11.1`, `gateway_24/node_1`):** The hero probe is the **only soil probe for 18 fields** (`O11.1.gateway_24/node_1.shared_fields = 18`). Because it has been pinned at the 200 kPa dry ceiling since `2024-04-01` (`99.4%` of readings across `11` logged irrigations / `784.2 mm`), raw telemetry misreports all 18 fields simultaneously; catching the probe once in consumer-side QC protects every shared field.
- Across the wider feed in 2024-07 / 2025-06 / 2025-07, `gateway_25/node_1` serves 24 fields (dropped soil channels in 2025-07, leaving only `rain`), `gateway_24/node_1` serves 18, `gateway_66/node_1` serves 6 (including **`D3.1` in Drama prefecture**), and `gateway_56/node_1` serves 2 (**`A49.1`**/`A49.1b` in **Thessaloniki prefecture**, also `100%` at 200 kPa with multi-day outages). In 2025-08 all four legacy gateways vanish, leaving 13 soil fields on 5 `gateway_1` nodes.

### 4. `gateway_66/node_1` Outage Pattern (`Europe/Athens`)
- Present in 2025-06 (160/336 obs; three multi-day outages: 46 h, 92 h, 41 h) and 2025-07 (161/336 obs; 8 outages on all 6 variables).
- In 2025-07, after an initial **105 h outage** (`01/07 09:00–05/07 18:00`), `gateway_66` suffered **seven 9–10 h dropouts**: four exact 10 h overnight drops (`23:00–09:00`, `20:00–06:00`, `19:00–05:00`, `01:00–11:00`) and three 9 h daytime drops (`06:00–15:00`, `05:00–14:00`, `15:00–00:00`). Post-Jul-5 presence peaks mid-afternoon (`14:00–19:00` Athens: `88–100%`, `9/9` at `15:00`) and troughs overnight/early morning (`02:00–04:00`, `07:00–08:00`: `5/9 = 56%`; `21:00–23:00`: `5/8 = 63%`)—consistent with marginal solar/battery power rather than strict midnight resets.

### 5. `Z1.1` Intermittent Open-Circuit Readings on 7 Jul 2025 (Issue #10 — Known QC Trade-Off)
- On **7 Jul 2025**, `Z1.1` (`gateway_1/node_180`, wine grape) jumps from ~**3 kPa** (`2.5 kPa` at `07:00 UTC` / `10:00 Athens`) to **~200 kPa** (`199.7 kPa` at `08:00 UTC`) within a single hour, holds a 4-hour plateau near the dry ceiling (`198.3–199.7 kPa` through `11:00 UTC`, `133.7 kPa` transition mean at `12:00 UTC`), and returns to ~**3 kPa** (`3.3 kPa` at `13:00 UTC` / `16:00 Athens`) — a textbook intermittent open-circuit / loose-lead signature.
- **Why it passes current QC:** Every point sits inside `[0, 200] kPa`, the 4-hour plateau is wider than a single-point Hampel spike, and it is shorter than the stuck-run threshold.
- **Why a drying-rate filter was not shipped (issue #10):** Adding a `40 kPa/h` maximum drying-rate rule catches the 7 Jul open-circuit excursion, but drops `Z1.1`'s sensor trust grade from **`B` → `D`**. We left the rule out of the Friday MVP and tracked it as **issue #10** so the trade-off stays transparent.

## Recommendations for the DS2 / AgroNIT Data Provider
1. **Strip sentinel codes before aggregation:** Filter hardware error codes (`-1000`, `-270.74 °C` open-circuit thermistor) *before* computing hourly means so single bad packets do not poison valid hours into `-734.63` / `-301.31`.
2. **Expose packet count (`n_samples` / uplink count) per hourly bucket:** Enables deterministic stuck-probe vs. radio-outage separation (currently impossible with `mean`-only buckets).
3. **Add probe-health & physical-device metadata:** Publish explicit `is_shared_proxy` flags, physical probe IDs as first-class entities, and automated alerts when a Watermark probe stays ≥ 199 kPa across logged irrigations (`AIR_GAP`).
4. **Prevent silent gateway drop-offs:** Track fleet availability (`gateway_24`/`25`/`56`/`66` dropped from 54 fields in Jul 2025 to 0 in Aug 2025) and inspect `gateway_66` power/solar charging.

## Hero & Backup Hero Selection
- **Primary hero (keep):** **2025-07 `O11.1` (peach, `gateway_24/node_1`)** remains the strongest story: `100%` pinned at 200 kPa across a `94.2 mm` irrigation (`AIR_GAP` 249 h active at demo clock) plus extreme `-1000`/averaged-sentinel evidence in the same window.
- **Backup hero:** **2024-07 `O8.3` or `O11.1`** (full 53-soil-field coverage; `O8.3` has a 212 h `AIR_GAP` after `78.3 mm` on Jul 6, alongside `A11.8` stuck at `-1000` for 335 h), or **2025-08 `PL1.1` (`gateway_1/node_252`, olive)** if a non-`gateway_24` fault is needed (`28 h STUCK` + `4 soil_tension SPIKE`s, paired with `PL0.1`'s `72 h` + 9 `OUTAGE`s).
