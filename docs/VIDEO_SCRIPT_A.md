# Video Narration Script — Person A (~90 s Total)

> **Co-narrated 4-minute demo (`FRIDAY_PLAN §5`).** Person A narrates the opening date anchor (`01`), deterministic QC catch (`02`), live DS2 check (`03c`), and data product + honest limits (`04`).
> **Pacing:** ~145 wpm, short spoken sentences (~215 words ≈ 90 s). Every spoken line is tagged with its exact `fact_id` (or bundle/API field for manifest, provenance, capability, and live-check metadata).
> **Snapshot:** `snapshot-20250714T2300Z-8aa3b774` · **Demo Clock:** `15 July 2025, 02:00 EEST` (`2025-07-14T23:00:00Z`) · **Hero Parcel:** `O11.1` (Peach field O11.1).

---

## Scene 01 — Cold Open: Observation Date Line (`0:00–0:10` · **10 s**)
*Screen: Fullscreen `/mobile`, Demo Clock pill visible (`15 Jul 2025, 02:00 EEST`). Hands off to Person B at `0:10` for verdict + Greek audio.*

- **[0:00–0:06]** "This demo uses real summer data from Thessaly, anchored on 15 July 2025 at 2 a.m. Athens time."
  — `fact_id` / ref: `[manifest.demo_clock_utc]` (`2025-07-14T23:00:00Z` → `2025-07-15 02:00 EEST`)
- **[0:06–0:10]** "Fourteen days of hourly readings across four AgroNIT DS2 fields."
  — `fact_id` / ref: `[manifest.data_span_days, manifest.cadence_s, provenance.0.window_start_utc..window_end_utc]` (`14 d`, `3600 s`, `1–15 Jul 2025 EEST`)

---

## Scene 02 — Preprocessing Catch (`0:45–1:25` · **40 s**)
*Screen: Split Stage (`/`), Peach field `O11.1` selected. Flip `[Raw]` → `[Cleaned]`, click `O11.1.gateway_24/node_1.air_gap_hours`, open `assumptions` chip.*

- **[0:45–0:50]** "Look at Peach field O11.1. Raw readings tell a naive app: water now."
  — `fact_id` / ref: `[parcels.O11.1.verdict_pair.raw]` (`WATER`)
- **[0:50–0:55]** "Probe 24 sits at 200 kilopascals — its dry ceiling — for 324 hours."
  — `fact_id`: `[O11.1.gateway_24/node_1.latest]` (`200.0 kPa`), `[O11.1.gateway_24/node_1.stuck_hours]` (`324.0 h`)
- **[0:55–1:01]** "Yet DS2 logged 94.2 millimetres of irrigation on 4 July at 6 a.m. Athens time."
  — `fact_id`: `[O11.1.irrigation_mm]` (`94.2 mm`, `2025-07-04 06:00 EEST`)
- **[1:01–1:06]** "Probe 24 stayed flat for 249 hours afterward — an air-gap fault."
  — `fact_id`: `[O11.1.gateway_24/node_1.air_gap_hours]` (`249.0 h`)
- **[1:06–1:12]** "Its weather station is worse: 313 of 314 hourly readings are rejected — the feed's minus-1000 'no data' code, even averaged into the hourly means. QC drops them all, grades the probe D, and flips the verdict to Check Sensor."
  — `fact_id`: `[O11.1.gateway_24/node_1.air_temp.rejected_count]` (`313`), `[O11.1.gateway_24/node_1.grade]` (`D`), `[parcels.O11.1.verdict_pair.cleaned]` (`CHECK_SENSOR`)
- **[1:12–1:20]** "Farm-wide: olive A49.1 is Grade D after a 103-hour outage; potato D3.1 is Grade C; grape Z1.1 is Grade B with two spikes cleaned."
  — `fact_id`: `[A49.1.gateway_56/node_1.grade]` (`D`), `[A49.1.gateway_56/node_1.outage_hours]` (`103.0 h`), `[D3.1.gateway_66/node_1.grade]` (`C`), `[Z1.1.gateway_1/node_180.grade]` (`B`), `[Z1.1.gateway_1/node_180.spike_count]` (`2`)
- **[1:20–1:25]** "Assumptions stay visible: 0.93 hectares, 0.15 euros per cubic metre, 20-to-60 kilopascal thresholds."
  — `fact_id`: `[O11.1.assume.area_ha]` (`0.93 ha`), `[O11.1.assume.tariff]` (`0.15 EUR/m3`), `[O11.1.assume.kpa_fc]` (`20.0 kPa`), `[O11.1.assume.kpa_refill]` (`60.0 kPa`)

---

## Scene 03c — Verify Live DS2 (`2:30–2:45` · **15 s**)
*Screen: X-Ray right panel. Click **Verify Live DS2**; show endpoint `/api/public`, UTC window, overlap count, and `DS2-LIVE` badge.*

- **[2:30–2:34]** "Now we call the live AgroNIT DS2 API at `/api/public` for the final 48 hours."
  — `fact_id` / ref: `[provenance.0.ds2_component, provenance.0.endpoint_path]` (`DS2 Dataplane (AgroNIT DigiAgro, public API)`, `/api/public`)
- **[2:34–2:41]** "Live DS2 returned 229 readings for O11.1; 229 out of 229 overlapping values match the snapshot, and fault flags agree."
  — `fact_id` / ref: `[verify_live.message_en, verify_live.overlap_count, verify_live.flags_agree]` (`229/229`, `flags_agree = true`)
- **[2:41–2:45]** "Only after this live check passes does the DS2-LIVE badge appear."
  — `fact_id` / ref: `[verify_live.call_status, provenance.0.badge]` (`ok`, `DS2-LIVE`)

---

## Scene 04 — DS2 Data Product & Honest Limits (`2:50–3:15` · **25 s**)
*Screen: X-Ray Data Product & Badges strip, `obs_long.parquet` download, Capability & Proof Stats panel.*

- **[2:50–2:55]** "Cleaned data exports as `obs_long` Parquet — 4,250 rows across four fields and seven variables."
  — `fact_id` / ref: `[manifest.bundle_version, obs_long.parquet]` (`snapshot-20250714T2300Z-8aa3b774`, `4250 rows`)
- **[2:55–3:02]** "Badges separate DS2-LIVE data, our DS2-PATTERN QC, and two citations: Shock and Wang 2011 and Pearson et al. 2016."
  — `fact_id` / ref: `[provenance.0.badge, citations.0.short, citations.1.short]` (`DS2-LIVE`, `DS2-PATTERN`, `METHOD-REF`)
- **[3:02–3:06]** "Held-out regression and false-event rates are honestly marked 'not assessed'."
  — `fact_id` / ref: `[proof_stats.regression, proof_stats.clean_false_events]` (`"not assessed"`)
- **[3:06–3:15]** "Honest limits: AgroNIT serves hourly means with no uplink IDs, so our stuck-versus-outage test is unavailable, and our 20-to-60 kilopascal thresholds are indicative."
  — `fact_id` / ref: `[capability_report.stuck_vs_outage_test]` (`available: false`, `"Feed has no uplink IDs"`), `[O11.1.assume.kpa_fc]` (`20.0 kPa`, `assumed`), `[O11.1.assume.kpa_refill]` (`60.0 kPa`, `assumed`)

---

## Timing Summary (Person A)

| Scene | Window | Duration | Focus |
| :--- | :--- | :---: | :--- |
| **01. Opening Date** | `0:00–0:10` | 10 s | Demo Clock (`15 Jul 2025, 02:00 EEST`), 14-day AgroNIT window |
| **02. Preprocessing Catch** | `0:45–1:25` | 40 s | `O11.1` raw `WATER` → `CHECK_SENSOR`, `94.2 mm` on 4 Jul, `249 h` air-gap, Grades D/D/C/B, assumptions |
| **03c. Verify Live DS2** | `2:30–2:45` | 15 s | `/api/public`, 229/229 exact match, `flags_agree = true`, `DS2-LIVE` badge |
| **04. Data Product & Limits** | `2:50–3:15` | 25 s | `obs_long.parquet`, badges + 2 citations, `"not assessed"`, hourly means / no uplink IDs / indicative thresholds |
| **Total (Person A)** | — | **90 s** | Remaining ~135 s narrated by Person B (`01b`, `03a/b`, `05`) |
