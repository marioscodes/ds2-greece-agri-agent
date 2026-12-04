---
name: agri-preprocess-contract
description: Lean, red-team-hardened deterministic preprocessing rules for obs_long, time-indexed Hampel and received-uplink QC, soil-tension reserve Tank, span-gated Hargreaves/Open-Meteo ET0, precomputed 3-stop slider grid, and ActionCard skeleton generation.
---

> **Friday MVP (`AGENTS.md` §0 wins):** output must validate as `contracts.models.BundleState`; tools must keep the signatures in `services/preprocess/tools.py`. Skip FAO-56 fallback, ET₀ gating, `hours_to_refill`, `slider_grid.json`, DCAT, and the `media_manifest`/`handoff_manifest` hash binding.

# Agronomic Preprocessing Contract Skill (v3 — Red-Team Hardened)

## `obs_long` Canonical Firewall & Timezone Rule
All raw DS2 feeds normalize into `obs_long(ts_utc, parcel_id, sensor_id, variable, value, unit, source_dataset_id, uplink_id, expected_cadence_s, is_imputed, origin, qc_flags)`.
- Store ALL timestamps in **UTC** (`TIMESTAMPTZ`), deduplicate by `(source_dataset_id, parcel_id, sensor_id, variable, ts_utc)` and flag conflicting duplicates; require source timezone for naïve timestamps & quarantine unresolved DST; preserve `uplink_id`, `expected_cadence_s`, `is_imputed`, and `origin` (`real | assumed | synthetic`) through QC.
- Use `Europe/Athens` for UI display and pre-dawn (`[03:00, 05:00)`) grouping.
- Never use `NOW()`; anchor recency to max accepted observed `ts_utc` for the relevant scope (**Demo Clock**).

## Units & Watermark Polarity Guard
- Assert explicit unit strings in `services/ds2_ingest/schema_map.yaml` (`scale`, `offset`, `invert`).
- Normalize `cbar` 1:1 to positive `kPa`. Normalize tension **once** and reverse direction **only** when mapping tension to reserve. Never invert a `0–60%` VWC series.
- **No Double Temp Compensation:** Skip Shock (1998) `kΩ → kPa` compensation unless raw input is resistance (`kΩ`) AND `T_soil` exists.

## Deterministic Hygiene (`QCFlag` IntFlag Bitmask)
Drop Savitzky-Golay and uncalibrated magic drop rates. Run QC **before** any gap fill on uniform 15-min/1h grid:
1. `OUT_OF_RANGE`: physical bounds (`T [-40, 55]`, `RH [0, 100]`, `VWC [0, 100]`; Watermark: `200` **sensor reporting ceiling**, `200 < x <= 239` invalid, `<0` or `>239` circuit fault; uncertainty threshold configurable per probe).
2. `OUTAGE` vs. `FLATLINE/STUCK`: count original received `uplink_id`s against `expected_cadence_s` (missing cadence/uplink ID = test `unavailable`). If received rate `< 50%` of expected → emit `OUTAGE`, NOT `STUCK`. Stuck = zero variance over `>=6h` air / `>=18h` soil with `>=50%` received uplinks (exempt `rain==0`, `RH==100%`). Air-gap requires an observed wetting event with probe pinned `>=199 kPa` for `>=6h` without dropping.
3. `SPIKE` vs. real wetting (+ newest-6h tail): run time-indexed rolling Hampel with required window/support and a `mad_floor` (`|x - med| > 3 · max(1.4826 · MAD, mad_floor)`), exempting corroborated wetting transitions only (next-6h median retains `>50%` of jump + monotonic decay + rain/irrigation/neighbor corroboration); persistent + uncorroborated → `CHECK_SENSOR`. In the **newest 6 hours** (insufficient future samples), emit `wetting_status: pending_confirmation`.
4. `GAP_SHORT` (`<=2h`, no wetting inside → linear impute `is_imputed=true`); leave `>2h` gaps null, flag `>6h` or irrigation overlap as outage; never fill rain.
5. `SensorScorecard`: score faults separately from grades; `grade` (`A–D`), `score` (`0–100`), `top_issue`, `excluded_from_advice: bool` (`True` for Grade D).

## Verdict Precedence, 3 Fixed KPIs & 3 Deterministic Tools
- **Verdict Precedence:** (1) `CHECK_SENSOR` if primary soil probe is Grade D (`<50`), stale (`>24h`), or uncorroborated fault/air-gap with no valid water-balance fallback (mark `water_tank` `unavailable` when both sensor and balance inputs are missing); (2) `WATER` if valid reserve is at/below refill (`when` = next `05:00 Europe/Athens`, `mm` = parcel default in `assumptions.yaml`); (3) `NO_WATER` otherwise.
- **Core KPIs:**
  1. `water_tank`: require `kPa_refill > kPa_fc`; **soil-tension reserve** `clip((kPa_refill - kPa)/(kPa_refill - kPa_fc), 0, 1)` (empirical FC if `>=1` wetting + 24h plateau; FAO-56 water balance initialized with declared depletion, `TAW`, and `Kc` if sensor absent/Grade D; `unavailable` if both missing). For `hours_to_refill`, require `>=3` covered unimputed `Europe/Athens` `[03:00, 05:00)` medians after last wetting, fit `kPa/hour` on UTC elapsed time, return `due` at threshold, `unavailable` for stale data or nonpositive slope, and report horizon bounds (`[6, 72]h`) explicitly.
  2. `sensor_trust`: `A–D` shield (`✓ / ⚠ / ✕`), clean-data false events/probe-day tracked (or `not assessed` if no independent reviewer/denominator).
  3. `water_savings`: Hargreaves `ET0` + Open-Meteo comparison **ONLY on `>=7` matched valid days with positive denominators AND `median(ET0_OM) >= 2.0 mm/d`**. `mm` is NEVER derived from Tank%; compute signed scenario difference from `(baseline_mm - planned_mm)` over the same named area & horizon (`m³ = Δmm·10·ha`, `€ = m³·tariff`) using read-only `assumptions.yaml`. Night-evap bonus gated strictly on `irrigation_type == sprinkler`.
- **3 L1 Tools (owned by Person A in `services/preprocess/tools.py`, NO SQL tool):**
  1. `get_farm_status()` (returns comparison fields per parcel: `parcel_id`, `name`, `crop`, `verdict`, `urgency_rank`, `reserve_pct`, `trust_grade`, `latest_value`, `fact_ids`)
  2. `get_parcel_diagnostics(parcel_id)` (resolves by ID, name, crop, or Greek accented aliases)
  3. `simulate_irrigation_plan(parcel_id, planned_mm, tariff_eur_m3=None)` (accepts any finite `0 <= planned_mm <= 100`, emits deterministic `fact_ids` for inputs & derived outputs)
- **Precomputed Bundle Artifacts (`data/snapshots/latest/`):** Bake `obs_long.parquet`, `bundle_state.json`, `slider_grid.json`, `dcat.jsonld`, `media_manifest.json` (4 MP3s under `audio/` bound by `card_skeleton_hash`, `final_spoken_text`, `locale`, `caption_en`, `duration_s`, `sha256`), and `handoff_manifest.json` (immutable `bundle_version`, payload checksums excluding manifest's own digest).
- **ActionCard Skeleton + Cache-Locked Phrasing:** Rules engine produces `verdict` (`NO_WATER | CHECK_SENSOR | WATER`), `params`, `fact_ids[]`, `card_skeleton_hash`. Pre-phrase `headline_en/el` & `spoken_brief_en/el` (with deterministic template fallback) locked by `card_skeleton_hash`; promote only when localized copy, captions, and MP3 checksums match `media_manifest.json`.

## Cleaned Data Product Output
Write static `obs_long.parquet` + `dcat.jsonld` (DCAT-AP) into `data/snapshots/latest/` (publish back to DS2 only if mentors confirm write API by 14:00 Friday; else label `"publish-ready, not published"`).
