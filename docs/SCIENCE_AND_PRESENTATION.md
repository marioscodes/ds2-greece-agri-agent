# Scientific Preprocessing & Visual Presentation Playbook — DS2 Greece Pilot

> [!NOTE]
> Synthesized from **4 parallel web-verified Claude research agents** (`claude-opus-5-5` for QC & Soil-Water Physics; `claude-sonnet-5-5` for Microclimate/Stress/Yield & Ag-DSS Visual Presentation — 76 total search turns). Every citation distinguishes verified primary standards (`aligned`) from local/indicative parameters so we stay 100% bulletproof under University of Thessaly / CERTH / ATC jury questioning.

---

## Part A: Core Scientific Preprocessing Techniques (Python + DuckDB)

### 1. Sensor Quality Control & Hygiene (`DINS`-Aligned)

> [!CAUTION]
> **The #1 Friday Bug to Prevent:** ISMN soil-moisture QC rules were designed for **Volumetric Water Content (`% VWC`)**, where irrigation causes a **rise**. AgroNIT **Watermark sensors** report **soil tension (`kPa`)**, where irrigation causes a **drop** and wet soil sits near `0 kPa` (breaking naive `x_t / x_{t-1}` ratios). Always run ISMN rules on inverted/normalized signals or swap rise/drop explicitly.

| Technique | Verified Source | Deterministic Rule (Python / DuckDB) | Key Edge Case Caught |
| :--- | :--- | :--- | :--- |
| **ISMN Soil QC Taxonomy (`C`/`D`/`G`/`M`)** | Dorigo et al. (2013, *Vadose Zone J.*); Dorigo et al. (2021, *HESS* 25:5749); TUW-GEO `flagit` | Range (`C01–C03`), spike (`D06`, 1–2 ticks via Savitzky-Golay `deriv=1,2` + 25h variance), drop/jump (`D07/D08`), low/saturated plateau (`D09/D10`, 12–13h near-zero variance), rise-without-rain (`D04`). | **Join irrigation logs as precipitation** before running `D04` or every real drip cycle gets flagged as a fault! |
| **Agrometeo QC (BME280 / Rain)** | Estévez, Gavilán & Giráldez (2011, *J. Hydrol.* 402:144 — Andalusia analogue); WMO-No. 8; Zahumenský (2004) | Range, step-change (`|x_t - x_{t-1}|`), 60-min persistence/stuck check (exempt `rain == 0` & `RH == 100%` fog), Magnus dew-point consistency (`Td > T + 0.5`). | **Unventilated BME280 solar heating** is a midday bias, not a spike—caught by our Larissa `ET0_OM / ET0_HS` cross-check below! |
| **Watermark Tension Processing (`kPa`)** | Shock, Barnum & Seddigh (1998, *Irrig. Assoc.*); Thompson et al. (2006, *Irrig. Sci.*) | Valid range `0–200 kPa`; `<0` or `>239` = open/short circuit (`C`); `>75–80 kPa` = uncertain calibration (`D`); **Air-gap / clay-cracking rule:** pinned `>=199 kPa` for `>=6h` with no fall after irrigation. Temp compensation: `kPa = (4.093 + 3.213R) / (1 - 0.009733R - 0.01205 T_soil)`. | Granular matrix probes rewet slowly—don't flag slow lag as a fault. Label air-temp proxy as `aligned/approximate` if `T_soil` is absent. |
| **Irrigation vs. Glitch Disambiguation** | Hampel (1974, *JASA*); Pearson et al. (2016, *EURASIP*); McColl et al. (2017) | Rolling Hampel (`|x_t - med| > 3 · 1.4826 · MAD`) detects outliers **without smoothing raw data** (unlike Savitzky-Golay). Wetting jump is **real** only if: (a) next-6h median stays `>50%` of jump, (b) monotonic dry-down decay, (c) corroborated by rain, irrigation log, or 2nd probe. Persistent + uncorroborated → `CHECK_SENSOR` ("unlogged irrigation / leak?"). | Whitelist logged drip pulse windows before Hampel so 2-sample drip pulses aren't clipped. |
| **Scientifically Defensible Gap Regimes** | Dumedah & Coulibaly (2011, *J. Hydrol.* 400:95); WMO-No. 1203 (2017) | **Soil:** Linear ONLY for `<=2h` gaps with no wetting inside (`imputed=true`); `>6h` or overlapping irrigation → **mask as outage** (never use cubic splines—they overshoot wetting fronts!). **Rain:** **NEVER fill** (missing ≠ 0; use Open-Meteo labelled `aligned`). **Air T/RH:** Linear `<=2h`, ±3-day mean diurnal cycle `<=24h`, mask `>24h`. | Filling across a hidden irrigation outage causes a false `NO_WATER` verdict; always mask & push to `CHECK_SENSOR`. |

---

### 2. Soil-Water Physics, Evapotranspiration & Savings (`CUR`-Aligned)

| Technique | Verified Source | Deterministic Formula & Thessaly Calibration | Graceful Fallback |
| :--- | :--- | :--- | :--- |
| **Larissa-Calibrated Hargreaves + Open-Meteo Cross-Check** | Hargreaves & Samani (1985); Allen et al. (1998, FAO-56 Eq. 21 & 52); **Gourgouletis, Gkavrou & Baltas (2023, *Geographies* — Larissa, Thessaly!)**; Aschonitis et al. (2017, *ESSD*) | `ET0_HS = 0.0023 · (Tmean + 17.8) · √(Tmax - Tmin) · 0.408 · Ra` (at 39.6–39.7°N). Rolling 14-day **`ratio = ET0_OpenMeteo / ET0_HS`**: if `[0.80, 1.25]`, use Open-Meteo FAO-56 PM & learn `kHS_local = 0.0023 · median(ratio)`. **If outside `[0.80, 1.25]` → raise `QCFlag` (catches BME280 sun-bias!).** | Offline: `ET0_HS × kHS_local`. No local T: Open-Meteo primary (labelled external). |
| **Watermark `kPa` → Water Tank `%`** | Shock & Wang (2011, *HortScience* 46(2)); van Genuchten (1980); Saxton & Rawls (2006); Veihmeyer & Hendrickson (1931) | Indicative bands *(label `aligned/indicative`)*: `10–30 kPa` Field Capacity (`100%`), `40–60 kPa` orchard refill, `60–80 kPa` cotton/maize refill, `>80–100 kPa` stress, `>=200 kPa` `CHECK_SENSOR`. **Preferred:** Self-calibrate `100% FC` empirically 24–72h post-wetting where `|dθ/dt| < 0.5% VWC/d` or `±2 kPa/d` (`capability: fc_empirical`); fallback van Genuchten + Saxton-Rawls Thessaly loam prior. | Soil probe Grade D or missing → **FAO-56 Ch. 8 daily root-zone depletion balance** (`Dr,i = Dr,i-1 - P_eff - I + ETc + DP`) shown as dashed "Estimated Tank". Disagreement `>30% TAW` lowers sensor trust! |
| **Pre-Dawn Dry-Down & `hours_to_refill`** | McColl et al. (2017, *GRL*); Akbar et al. (2018, *J. Hydrometeorol.*) | Resample to **04:00 pre-dawn** daily readings (strips daytime root-uptake & thermal swings). Fit `θ(t) = θ_w + Δθ·e^(-t/τ)` on drying segments → `t* = τ · ln[(θ_now - θ_w)/(θ_trigger - θ_w)]`. Take `min(exponential, 72h-linear if R²<0.7, ETc-forecast-bounded)`, rounded to **6 hours**. | `<3 days` drying data → ET-forecast-bounded (`24 · (RAW - Dr) / ETc_forecast`) only. |
| **Defensible Greek Deficit Irrigation & Savings Baseline** | **Sotiropoulos et al. (2010, *Scientia Agricola* — Greek peach!)**; Papastylianou & Argyrokastritis + Thermi 2018–2020 (Greek cotton); **Playán et al. (2005, *Agric. Water Manag.* 76:139)** | Baseline = declared **fixed calendar schedule** (`I_cal`). Peach Stage II (pit hardening) tolerates RDI (`0.35–0.50` — least water-sensitive stage, Girona et al. 2004!); Cotton tolerates `0.75 ETc` (50% cuts yield 16–28%). **Sprinkler-only night bonus:** solid-set loses **15.4% day vs. 8.5% night** (`+6.9%` water saved); **drip = negligible evap loss → claim pump energy-tariff savings only!** `m³ = Δmm · 10 · ha`; `€ = m³ · (tariff + kWh/m³ · €/kWh)` (editable slider). | Always pin baseline assumption on screen (*"vs. fixed 3-day schedule"*) and never claim night-evaporation savings on drip! |

---

### 3. Conditional Stress, Orchard Disease & Productivity Analytics *(Stretch / If Data Exists)*

| Technique | Verified Source | Deterministic Rule & Thessaly Fit | Honesty / Fallback Rule |
| :--- | :--- | :--- | :--- |
| **VPD, Heat & Blossom Frost** | Alduchov & Eskridge (1996, *J. Appl. Meteorol.*); Grossiord et al. (2020, *New Phytol.*); Schlenker & Roberts (2009, *PNAS*); WSU Frost Tables | Magnus: `es = 6.1094 · exp(17.625 T / (T + 243.04))` hPa (`<0.4%` error); `VPD = es·(1 - RH/100)`. Watch `>2.0`, alert `>2.5 kPa` (configurable heuristic—no universal cut-off in Grossiord!). Yield drops steeply above `29°C` (maize) / `32°C` (cotton); bloom frost 10%-kill at `-2.2°C` (apple) / `-2.8°C` (peach). | Never cite Lobell et al. (2011) for VPD thresholds. Without RH → heat hours only. |
| **Orchard Fungal Infection Risk** | **Biggs & Northover (1988, *Phytopathology* — Peach/Cherry Brown Rot!)**; Magarey, Sutton & Thayer (2005, *Phytopathology*); MacHardy & Gadoury (1989, Apple Scab); Sentelhas et al. (2008) | *Monilinia fructicola* (Tyrnavos/Agia peaches & cherries) peaks at `22.5–25°C` (>70% infection after 12h wetness). Generic `Magarey`: `W_req = Wmin / f(T)`. Without leaf-wetness sensor, proxy wet hour via `RH >= 90%` OR `rain > 0.2mm` (Sentelhas 2008). | **Never attach a Magarey badge to a VPD-only widget.** Label RH proxy honestly as `"estimated wetness"`. |
| **Water Productivity (`WP` / `IWP`)** | **Pereira, Cordery & Iacovides (2012, *Agric. Water Manage.* 108:39)**; FAO-33 & FAO-66 (`Ky`) | Use **`WP_ET = Y / ETa`** and **`IWP = Y / Irrigation`** (avoid "WUE"!). Weather-adjusted yield gap: `Y_exp = Ym · (1 - Ky(1 - ETa/ETm))` (`Ky`: cotton `0.85`, maize `1.25`, winter wheat `1.05`). | Peer-rank ONLY within crop & season when `n >= 5` using median/MAD; **zero ML models**. |
| **Non-Compensatory Urgency Score** | Multi-criteria traffic-light design *(explicitly a design choice, not a paper claim)* | `urgency = max_h(state_h · stage_weight_h)` (`state ∈ {0,1,2}`). Weighted **max**, never weighted sum—a frost or fungal alert can never be averaged away by good soil moisture. QC-flagged sensors cap at `CHECK_SENSOR`. | Always surface `fact_ids[]` for the argmax hazard. |

---

## Part B: How to Present Scientific Preprocessing (Evidence-Backed Visual System)

Grounded in **Padilla et al. (2018)** *(fast vs. slow cognitive decision displays)*, **Franconeri et al. (2021)** *(position/length encoding beats color alone)*, **Kay et al. (2016)** *(small-screen quantile dots)*, **van der Bles et al. (2020)** *(visual uncertainty preserves trust better than verbal caveats)*, **Crameri et al. (2020)** *(color-blind & glare-safe shape+hue)*, **Miller (2019)** *(contrastive explanations)*, and **Ajani et al. (2022)** *(decluttered direct-annotated charts)*.

### 1. Universal 4-State Visual Grammar *(Survives Bright Sunlight & 720p Zoom Compression)*

| Data State | Mobile Field App (`/mobile`) | Desktop Console (`/desktop`) | Why It Works |
| :--- | :--- | :--- | :--- |
| **Verified (`G`)** | Solid fill + crisp shape (`✓`) | Solid blue curve | High contrast; zero ambiguity. |
| **Imputed Micro-Gap (`<=2h`)** | Hatched fill pattern | Dashed line + shaded band | Visually transparent without prose (`van der Bles 2020`). |
| **Quarantined Spike / Flatline (`C`/`D`)** | Hollow warning ring + probe count | Greyed raw trace + red `✕` + direct on-curve callout | Contrastive proof (`Miller 2019` + `Ajani 2022`). |
| **Excluded Faulty Probe (Grade `D`)** | Struck-through probe icon (`✕`) | Greyed probe row + reason tooltip | Texture + icon survive sunlight & CVD (`Crameri 2020`). |

### 2. Technique → 3-Layer Presentation Map

| Scientific Technique | Layer 1: `/mobile` *(Fast System — <3s Glance)* | Layer 2: `/desktop` *(Slow System — Contrastive Diagnostics)* | Layer 3: DS2 Proof Drawer *("Science Behind This Card")* |
| :--- | :--- | :--- | :--- |
| **ISMN / Hampel QC & Air-Gap Detection** | Traffic-light shape (`✓ ▲ ✕`) + `"Probe #3 ignored"` badge | **15-second Before/After Reveal:** `0–4s` raw trace with pulsing spikes → `4–9s` clean curve + single direct callout (`"Probe 3 flat 31h → excluded"`) → `9–15s` verdict flips & phone syncs! | **ISMN QC** (Dorigo et al. 2013/2021) + **Hampel** (Pearson et al. 2016) · Badge: `ALIGNED` + live P/R score |
| **Sensor Trust Grade (`A–D`)** | **20-dot quantile strip** (`Kay et al. 2016`) or crisp A/B/C/D shield—never a `±%` essay | Per-probe traffic-light strip (Range · Step · Stuck · Consistency) | **WMO-No. 8 / Estévez et al. 2011** + **Kay et al. 2016** · Badge: `ALIGNED` |
| **Watermark `kPa` → Water Tank `%` + Dry-Down** | Vertical **Water Tank gauge** (position/length encoding, `Franconeri 2021`) + `"Water in ~2 days"` countdown *(dashed outline if FAO-56 estimated without sensor)* | Tension curve (`kPa`) with shaded green `10–30` / amber `30–60` / red `>60` bands + `"Calibration: Empirical FC / Saxton-Rawls"` tag | **Shock et al. 1998 / 2011** + **McColl et al. 2017** + **FAO-56** · Badge: `ALIGNED` |
| **Larissa Hargreaves + Open-Meteo Cross-Check** | Hidden on mobile *(sun icon `≈ 6 mm/d` only)* | Dual-line `ET0_HS` vs `ET0_OpenMeteo` strip + automatic BME280 sun-bias flag | **Gourgouletis et al. 2023 (Larissa)** + **Hargreaves & Samani 1985** · Badge: `ALIGNED` |
| **Deficit Savings & Night-Window ROI** | Compact pill: `"Saves 18 m³ (€15) vs. usual schedule"` + **🔊 8s Greek audio** | Contrastive **What-If `mm` / `€/m³` slider** (`Water vs. Delay` side-by-side) with visible baseline note | **Sotiropoulos et al. 2010 (Greece)** + **Playán et al. 2005** · Badge: `ALIGNED` *(drip vs. sprinkler accurate!)* |
| **Fungal / Heat / Frost *(Conditional Stretch)*** | Single hazard icon (`☀️` / `❄️` / `🍄`) — only when active | Hours-above-threshold progress ring (`"wet 9 of 12h"`) + stage bar (`🌱→🌸→🍑`) | **Biggs & Northover 1988** / **Magarey 2005** / **Alduchov-Eskridge 1996** · Badge: `ALIGNED` |
| **DS2 Provenance & Cleaned Data Product** | None *(zero jargon on farmer phone)* | Clickable `fact_id` popovers on every number (`Jakku et al. 2019` procedural transparency) | **Live DS2 Verify** (`HTTP 200 • ms • dataset_id`) · `REAL` only for called endpoints + **DCAT-AP JSON-LD** download |

---

## Part C: Scientific Honesty Guardrails *(Bulletproof Under Jury Q&A)*
1. **Pitch evals as *decision quality*, not chart polish** (`Hullman et al. 2019`): report *"caught 9/10 injected sensor faults → 100% correct irrigation verdicts, 0 false waterings"* rather than vague "accuracy".
2. **Never over-claim site calibration:** Label Watermark `kPa` bands, Greek electricity tariffs, and uncalibrated phenology cutoffs honestly as `aligned/indicative` and keep every threshold in version-controlled YAML—never hardcoded magic numbers.
3. **Verify 3 minor primary constants before Thursday freeze** (flagged transparently by our research agents): exact MacHardy-Gadoury table rows if apple scab is enabled, sweet-cherry frost row (WSU EB1128), and exact Irrometer piecewise equation below `1 kΩ` / above `8 kΩ` if Friday's feed exposes raw resistance `kΩ` instead of `kPa`.
