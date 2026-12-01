---
name: agri-preprocess-contract
description: Deterministic data hygiene, sensor quality scoring (DINS-aligned), agronomic KPI formulas (CUR/DDT-aligned), and L0/L1 DuckDB context packaging rules for the DS2 Greece precision agriculture pilot.
---

# Agronomic Preprocessing Contract Skill

## When to Use
Use this skill whenever editing `services/preprocess/`, `contracts/`, or writing DuckDB SQL views and agronomic calculations.

## Canonical Units & Time Conventions
- **Timestamps:** Store normalized `timestamp_utc` (`TIMESTAMPTZ`) and expose `Europe/Athens` (`EET/EEST`) in user-facing briefs.
- **Units (SI Canonical):**
  - Soil moisture: `%` (volumetric water content, `0–100`) — convert fractions (`0.0–1.0`) by `* 100`.
  - Temperature (air / soil): `°C`
  - Relative humidity: `%` (`0–100`)
  - Electrical conductivity (EC): `mS/cm` (convert `µS/cm` by `/ 1000`)
  - Solar radiation: `W/m²` (or daily `MJ/m²/day`)
  - Irrigation / rainfall: `mm` (or `L/m²`)
  - Crop yield: `kg/ha` (convert `t/ha` by `* 1000`)

## Stage 1: Sensor Hygiene & Quality Scorecard (`DINS`-Aligned)
Every plot + sensor stream must be checked for:
1. **Deduplication & Uniform Grid:** Deduplicate `(plot_id, sensor_id, timestamp_utc)` and resample to clean hourly + daily views.
2. **Physical Plausibility Bounds:** Soil moisture `[0, 100]`, Air temp `[-20, 55]°C`, Soil temp `[-5, 50]°C`, Humidity `[0, 100]%`, Solar radiation `[0, 1400] W/m²`, EC `[0, 20] mS/cm`.
3. **Fault Classification:**
   - `flatline`: zero variance over >= 6 consecutive expected intervals (excluding nighttime zero solar radiation).
   - `spike`: step jump exceeding physical rate-of-change threshold (distinguish real irrigation pulses from single-tick soil moisture glitches by checking post-jump decay!).
   - `gap_short` (`<= 3h`, linear interpolation allowed with flag) vs. `gap_outage` (`> 3h`, NEVER interpolate — mark missing).
4. **Trust Score (`0–100`):** Computed deterministically per plot/sensor and surfaced in `SensorQualityScorecard`.

## Stage 2: Graceful Agronomic KPIs (`CUR/DDT`-Aligned)
Compute KPIs **only when required inputs exist** (capability-gated, never crash on missing columns):
- **Moisture Dry-Down & Days-to-Stress:** Linear slope of non-irrigated moisture loss (`%/day`) + estimated hours/days to crop refill threshold.
- **VPD (Vapor Pressure Deficit, kPa):** From `air_temp_c` + `rel_humidity_pct`.
- **GDD (Growing Degree Days):** Daily `max(0, (Tmax + Tmin)/2 - Tbase)` (e.g., `15.5°C` for cotton, `5°C` for wheat).
- **$ET_0$ Approximation:** Hargreaves (needs only `Tmin, Tmax, latitude`) or Priestley-Taylor / FAO-56 simplified when radiation + humidity are available.
- **Irrigation Efficiency / Over-Irrigation Flag:** Irrigation applied while soil moisture already above field capacity, or moisture rise mismatching irrigation volume.
- **Parcel Comparison:** Z-score / rank of each plot vs. farm median on moisture, stress, and yield.

## Stage 3: 3-Tier Context Packaging
- **L0 Executive Brief (`data/l0_briefs.json`):** `<= 500` tokens per plot (status, top 3 findings, sensor caveats, DS2 dataset IDs).
- **L1 DuckDB Views (`data/agri.duckdb`):** `v_hourly_clean`, `v_daily_kpis`, `v_sensor_quality`, `v_anomalies`, `v_ds2_lineage`.
- **L2 Domain Pack (`contracts/agronomy_kb.json`):** Thessaly crop thresholds + EN/EL glossary (`CLM`-aligned).
