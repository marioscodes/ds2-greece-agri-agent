# Scientific Preprocessing & Visual Presentation Playbook — DS2 Greece Pilot (v2 — Red-Team Hardened)

> **Friday MVP subset (`AGENTS.md` §0 wins):** implement physical bounds + Watermark ceiling, stuck-vs-outage via received
> uplinks, simple time-indexed Hampel, short-gap rules, the verdict precedence table (§1B), the soil-tension reserve Tank,
> and the signed scenario difference. **Skip for MVP:** FAO-56 fallback (mark `water_tank` `unavailable` instead),
> Hargreaves/Open-Meteo ET₀ comparison, linear `hours_to_refill`, air-gap test, and the held-out regression harness.
> **Check every citation before it appears on screen** — show at most 2.

> [!NOTE]
> Grounded in **4 parallel web-verified Claude research briefs** (`2× claude-opus-5-5`, `2× claude-sonnet-5-5`) AND **stress-tested by a 4-angle red-team audit** (Judge, Staff Engineer, Demo Director, Hydrologist) to eliminate winter/short-span math fragility, circular evals, and UI clutter.

---

## Part A: Bulletproof Deterministic Preprocessing (Python + DuckDB)

### 1. Sensor Quality Control & Hygiene (`DS2-PATTERN` / `METHOD-REF`)

> [!CAUTION]
> **Critical Watermark & LoRa Rules:**
> 1. **Polarity & Units:** Normalize `cbar` 1:1 to positive `kPa`. Normalize tension **once** and reverse direction **only** when mapping tension to reserve. Assert unit strings in `services/ds2_ingest/schema_map.yaml`—never invert a `0–60%` VWC stream.
> 2. **LoRa / ThingsBoard Forward-Fill Trap:** Preserve **`uplink_id`**, **`expected_cadence_s`**, and **`is_imputed`** through `obs_long` and QC (or mark stuck-vs-outage test unavailable). Count **original received `uplink_id`s** against `expected_cadence_s`: if received rate `< 50%` of expected, emit **`OUTAGE`**, NOT **`STUCK/FLATLINE`**. Run QC **before** any gap fill!
> 3. **No Double Temperature Compensation:** Skip Shock (1998) `kΩ → kPa` temp compensation unless raw input is resistance (`kΩ`) AND `T_soil` exists. If DS2 already delivers `kPa`, leave uncorrected and record that in provenance.

| Technique | Verified Reference (`METHOD-REF`) | Hardened Implementation (Python + DuckDB) | What We Cut & Why |
| :--- | :--- | :--- | :--- |
| **Uniform Grid + Time-Indexed Hampel** | Hampel (1974); Pearson et al. (2016, *EURASIP*) | Deduplicate by `(source_dataset_id, parcel_id, sensor_id, variable, ts_utc)` & flag conflicting duplicates; require source TZ for naïve timestamps & quarantine unresolved DST; run QC before fill on regular 15-min/1h grid using time-indexed Hampel (`\|x - med\| > 3 · max(1.4826 · MAD, mad_floor)`) with minimum window support. | **Cut Savitzky-Golay (`D06`)** — breaks on irregular timestamps and leaks spikes into neighbors. |
| **Physical Bounds, Received-Uplink Stuck & Watermark Ceiling** | WMO-No. 8; Estévez et al. (2011, *J. Hydrol.*); Shock et al. (1998); Thompson et al. (2006) | Hard bounds (`T [-40, 55]°C`, `RH [0, 100]%`; Watermark: `200 kPa` = **sensor reporting ceiling**, `200 < x <= 239` = invalid, `<0` or `>239` = circuit fault; uncertainty threshold configurable per probe; score faults separately from grades). Stuck = zero variance over `>=6h` air / `>=18h` soil ONLY when received uplink rate `>=50%` (exempt `rain==0`, `RH==100%`). Air-gap requires an observed wetting event with probe pinned `>=199 kPa` for `>=6h` without dropping. | Avoid uncalibrated magic drop rates (like `-4.5%/h`); never call `200 kPa` "saturation" (dry limit!). |
| **Irrigation vs. Spike Disambiguation (+ Newest-6h Tail)** | Pearson et al. (2016); Dorigo et al. (2013/2021, *VZJ/HESS* — adapted by analogy for tension) | Exempt corroborated wetting transitions only (next-6h median retains `>50%` of jump + monotonic dry-down + rain, irrigation log, or 2nd probe corroboration). Persistent + uncorroborated → `CHECK_SENSOR`. **Newest 6h tail:** when fewer than 6h of future samples exist, emit `wetting_status: pending_confirmation` (never falsely flag as spike!). | Explicitly label as **our adaptation** for tension sensors—never claim verbatim ISMN VWC compliance on `kPa`. |
| **Strict Gap Regimes** | Dumedah & Coulibaly (2011, *J. Hydrol.*); WMO-No. 1203 | **Soil:** Linear ONLY for `<=2h` with no wetting inside (`is_imputed=true`); leave `>2h` gaps null, flag `>6h` or irrigation overlap as outage (no cubic splines!). **Rain:** NEVER fill (missing ≠ 0). **Air T/RH:** Linear `<=2h`, leave `>2h` null and flag `>6h` outage. | Prevents inventing water across hidden irrigation outages. |

---

### 1B. Deterministic Verdict Precedence & Minimum Evidence Table

| Priority | Verdict | Trigger Condition | Required Minimum Evidence & Recommended Params |
| :--- | :--- | :--- | :--- |
| **1 (Highest)** | `CHECK_SENSOR` | Primary soil probe is **Grade D (`score < 50`)** OR stale (`>24h` behind Demo Clock) OR active uncorroborated wetting/air-gap fault, **AND** no valid FAO-56 water-balance fallback exists (or insufficient evidence). | Never recommend `WATER` from a Grade D probe. If Grade D + missing water-balance inputs → mark `water_tank` KPI **`unavailable`** (never fabricate reserve %). |
| **2** | `WATER` | Valid reserve (`Grade A/B/C` soil probe OR initialized FAO-56 fallback tagged `estimated`) shows `kPa >= kPa_refill` (or `reserve_pct <= 25%` / `hours_to_refill == due`). | `when` = next pre-dawn low-VPD window (`05:00 Europe/Athens`); `mm` = parcel default dose from `assumptions.yaml` (clearly tagged `config_default`); `hours` & `eur` derived arithmetically from `assumptions.yaml`. |
| **3** | `NO_WATER` | Valid reserve above refill threshold (`kPa < kPa_refill` / `reserve_pct > 25%`) with no blocking sensor fault. | Show `hours_to_refill` (range or `unavailable`) and signed scenario difference vs. declared schedule (`m³` & `€` over named area & horizon). |

- **Hybrid Mode Record Provenance:** If Hybrid Mode is triggered Friday, every observation & `GroundedFact` carries explicit `origin: real | assumed | synthetic` so real DS2 catalog metadata, declared assumptions, and synthetic fallback telemetry are never blurred.

---

### 2. Soil-Water Reserve, Span-Gated $ET_0$ & Transparent Savings

| Technique | Verified Reference (`METHOD-REF`) | Hardened Implementation & Hard Span Gates | Guardrail Against Unobservable Assumptions |
| :--- | :--- | :--- | :--- |
| **Soil-Tension Reserve Tank (`0–100%`)** | Shock & Wang (2011, *HortScience* 46(2)); Veihmeyer & Hendrickson (1931) | Require `kPa_refill > kPa_fc`; redefine Tank honestly as **soil-tension reserve**: `clip((kPa_refill - kPa) / (kPa_refill - kPa_fc), 0, 1)` (indicative YAML defaults). Empirical `fc_empirical` activates **ONLY if `>=1` wetting event + 24h plateau** exists; else use YAML/Saxton-Rawls prior. | **NEVER derive `mm` from Tank%!** A single-depth probe is not root-zone volume. |
| **Linear Pre-Dawn `hours_to_refill`** | FAO-56 (Allen et al. 1998) | Require `>=3` covered, unimputed `Europe/Athens` `[03:00, 05:00)` medians after last wetting; fit `kPa/hour` on **UTC elapsed time**. Return **`due`** at threshold, **`unavailable`** for stale data or nonpositive slope, and report horizon bounds (`[6, 72]h`) explicitly. Below 3 days → ET-bounded fallback only. | **Cut 3-parameter McColl exponential fit** — unidentifiable on 3 days and produces `NaN`/absurd hours. |
| **Span- & Season-Gated Hargreaves + Open-Meteo** | Hargreaves & Samani (1985); Gourgouletis, Gkavrou & Baltas (2023, *Geographies* — Larissa) | `ET0_HS = 0.0023 · (Tmean + 17.8) · √(Tmax - Tmin) · 0.408 · Ra` (at 39.6–39.7°N). **Hard Gate:** Compare `ET0_OM / ET0_HS` **ONLY on `>=7` matched valid days with positive denominators AND `median(ET0_OM) >= 2.0 mm/d`**. Below 14 days, fix `k = 0.0023`. | Protects hero parcel from spurious winter `QCFlag` noise. |
| **Signed Scenario Difference & Read-Only `assumptions.yaml` Chip** | Sotiropoulos et al. (2010, Greek peach); Playán et al. (2005, *Agric. Water Manag.* 76:139) | UI slider uses 3 precomputed `mm` stops (`slider_grid.json`); `POST /api/ask` accepts any finite `0–100 mm`. Compute signed scenario difference from `(baseline_mm - planned_mm)` over the same named area & horizon (`m³ = Δmm · 10 · area_ha`; `€ = m³ · tariff`). Unmeasured inputs (`area_ha`, `irrigation_type`, `tariff_eur_m3`, `calendar_baseline`, `horizon_days`) live in `assumptions.yaml` and render as one **read-only** chip. Gate Playán night-evap bonus (`15.4% → 8.5%`) strictly on `irrigation_type == sprinkler`. | Label savings honestly as a **signed scenario difference over a named area and horizon**—never overclaim a hypothetical "ROI". |
| **FAO-56 Water Balance Fallback** | Allen et al. (1998, FAO-56 Ch. 8) | Initialize with declared starting depletion, `TAW`, and `Kc`; compute `Dr,i = Dr,i-1 - P_eff - I + ETc + DP` (clipped `[0, TAW]`) using Open-Meteo rain + `ET0` when soil probe is missing or Grade D, displayed as dashed *"Estimated reserve (no sensor)"*. If inputs are also missing → `water_tank` is `unavailable`. | Ensures graceful degradation even on weather-only feeds. |

*(Optional stretch only if Friday feed has rich yield / RH / leaf-wetness before 14:00: Biggs & Northover 1988 peach/cherry brown rot, Magarey 2005 with explicit wetness input only, Pereira et al. 2012 `WP`/`IWP` for `n >= 5` peers within crop/season.)*

---

## Part B: Lean, High-Contrast Visual Presentation

Grounded in **Padilla et al. (2018)** *(fast mobile vs. slow X-Ray split)*, **Franconeri et al. (2021)** *(position/length encoding)*, **Crameri et al. (2020)** *(redundant shape + hue for glare/CVD)*, **Miller (2019)** *(contrastive Raw-vs-Cleaned explanations)*, and **Ajani et al. (2022)** *(decluttered direct-annotated charts)*.

### 1. Simplified Visual Grammar (Survives Sunlight & 1080p/720p Video Compression)
- **Mobile (`/mobile`):** **3 clear states only** — `✓` (Verified / OK), `⚠` (Caution / Estimated), `✕` (Flagged / Probe Excluded) paired with high-contrast hue + `A–D` Trust Shield. *(Cut mobile hatching and 20-dot quantile strip — both blur into grey mush under video compression!)*
- **X-Ray Chart (`/` right panel):** **2 clear trace states** — Verified solid blue curve vs. Flagged grey raw trace + red `✕` markers + **1 static direct callout** on the curve (*"Probe #3 flat 31h → excluded"*). Keep hatching strictly for the X-Ray imputed-gap band if present.
- **Audio + Captions:** Play 6–8s Greek MP3 with **live English captions (bound to playback time, transcript stays visible on playback failure) + burned-in video subtitles + visible waveform** on the phone.

### 2. Three Distinct Attribution Badges (Never Overload `ALIGNED`)
1. **`DS2-LIVE`** — Real DS2 endpoint actually called (shown only after a successful live call, naming exact component & URL path + UTC-window QC diff).
2. **`DS2-PATTERN`** — Local consumer-side companion implementing a DS2 architectural pattern (e.g., consumer QC gate, DCAT-AP descriptor).
3. **`METHOD-REF`** — Peer-reviewed method reference (show **at most 2 citations** on screen; state clearly in voiceover: *"Thresholds are indicative and in YAML — calibrated with AgroNIT in production"*).

---

## Part C: Non-Circular Evaluation Discipline
1. **Lead With Real Data:** Run `scripts/hunt_real_faults.py` on Friday's feed by 13:30. Report **independently adjudicated false events per observed clean probe-day** ONLY when a named independent reviewer and clean exposure denominator exist—otherwise display **`not assessed`** honestly.
2. **Held-Out Regression Test (Not Circular Accuracy):** Freeze QC thresholds at a commit SHA *before* holdout; match events **one-to-one by `(sensor, type, overlap)`** on a held-out seed (varying magnitudes/durations + irrigation-lookalike hard negatives) and report **precision/recall with raw counts**, labelled: *"synthetic regression, held-out seed, thresholds frozen @ `<sha>`"*.
3. **Honest Context-Size Metric:** Never show a strawman "200× raw JSON" multiplier card. Report plainly on the video's edited closing card: *"LLM sees N tokens; every number traces to a `fact_id`."*
