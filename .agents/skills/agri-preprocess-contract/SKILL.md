---
name: agri-preprocess-contract
description: Lean deterministic preprocessing rules for obs_long, QCFlag bitmask, SensorScorecard, Hargreaves + Open-Meteo ET0, 3 core KPIs, and ActionCard skeleton generation.
---

# Agronomic Preprocessing Contract Skill (v2 — Lean)

## `obs_long` Canonical Firewall
All raw DS2 feeds normalize into `obs_long(ts_utc, parcel_id, sensor_id, variable, value, unit, source_dataset_id, qc_flags)`. Everything downstream reads ONLY `obs_long`.

## Canonical Units & Time
- Store `ts_utc` (`TIMESTAMPTZ`), display `Europe/Athens`.
- Soil moisture: `% VWC` (`0–100`); Temp: `°C`; Humidity: `%`; Irrigation/Rain: `mm` (`1 mm = 1 m³/στρέμμα`); Cost: `€` strictly from user slider or config price (never LLM-invented).

## Deterministic Hygiene (`QCFlag` IntFlag Bitmask)
Keep fault detection high-precision and avoid fragile invented physics thresholds:
1. `OUT_OF_RANGE`: physical plausibility bounds (`sm [0, 100]`, `air_temp [-20, 55]`, `rh [0, 100]`, `rain [0, 150]`).
2. `FLATLINE`: zero variance over `>= 6h` (air) or `>= 18h` (soil), excluding `rain == 0` / nighttime solar `== 0`.
3. `SPIKE` vs. real wetting: post-jump persistence check (snaps back within 1–2 ticks = `SPIKE`; persists = real wetting/irrigation).
4. `GAP_SHORT` (`<= 3h`, linear impute allowed with flag) vs. `GAP_OUTAGE` (`> 24h`, never interpolate).
5. `SensorScorecard`: `grade` (`A–D`), `score` (`0–100`), `top_issue`, `excluded_from_advice: bool` (`True` for Grade D).

## 3 Fixed Core KPIs + 3 Deterministic Tools
- **Core KPIs:** `water_tank`, `sensor_trust`, `water_savings` (cards sorted by `urgency_rank`; `stress_radar` conditional stretch only if VPD/RH exists).
- **ET₀:** Hargreaves from `Tmin/Tmax` + labelled external Open-Meteo `et0_fao_evapotranspiration` cross-check.
- **3 L1 Tools (exposed in `services/preprocess/tools.py`, NO SQL tool):**
  1. `get_farm_status()`
  2. `get_parcel_diagnostics(parcel_id)`
  3. `simulate_irrigation_plan(parcel_id, planned_mm, eur_per_m3)`
- **ActionCard Rules Engine:** Deterministically produces `verdict` (`NO_WATER | CHECK_SENSOR | WATER`), `params` (`when`, `mm`, `hours`, `eur`), and `fact_ids[]`. LLM only fills `headline_en/el` and `spoken_brief_en/el` (validated by char length for Greek ~8s audio), with template fallback.

## Cleaned Data Product Output
Export cleaned `obs_long`, `qc_flags`, and `SensorScorecard` as a downloadable Parquet/CSV + DCAT-style JSON descriptor (and publish back to DS2 if sandbox supports it).
