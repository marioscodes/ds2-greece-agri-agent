# AgriSense DS2 · Hackathon submission

Team Greench turns AgroNIT telemetry from the DS2 Greece pilot into irrigation guidance in English and Greek. On peach parcel O11.1, probe #24 stayed at its 200 kPa dry ceiling for 99.4% of 7,393 hourly readings since 1 April 2024, across 11 irrigations totalling 784.2 mm. It is the only soil probe for 18 fields in the feed. Deterministic Python and DuckDB QC changes O11.1's raw `WATER` verdict to `CHECK_SENSOR`.

The demo clock is **15 July 2025 at 02:00 Athens time**. The mobile view shows the recommended action, and X-Ray shows 14 days of raw and cleaned readings with traceable fact IDs.

| Parcel | Crop | Verdict |
| --- | --- | --- |
| O11.1 | Peach | `CHECK_SENSOR` |
| A49.1 (Thessaloniki prefecture) | Olive | `CHECK_SENSOR` (103 h without data) |
| Z1.1 | Wine grape | `WATER` |
| D3.1 (Drama) | Potato | `NO_WATER` |

**Verification.** Use Verify Live in X-Ray's **DS2 verification** tab. The verified run matched all 229 overlapping DS2 readings, and QC fault flags agreed. The air-gap check was skipped in the 48-hour verification window. `DS2-LIVE` appears after a successful live call. `DS2-PATTERN` marks consumer-side processing and `METHOD-REF` marks published methods. Observations and inputs are labelled with real, assumed, or synthetic provenance.

**QC and evaluation.** QC checks ranges, flat runs, missing hours, Hampel spikes, and persistent dry readings after irrigation. Hourly means support gap-based outage detection, and packet-level confirmation requires uplink IDs. The synthetic benchmark detected 3/3 faults with zero false events on the seeded cases. Rapid oscillations on Z1.1 remain a [known QC gap](https://github.com/marioscodes/ds2-greece-agri-agent/issues/10). On `main`, 185 tests passed. Ask scored 24/24 (12/12 EN, 12/12 EL) with Gemini enabled (19 LLM-planned, p95 about 0.75 s) and 24/24 with deterministic answers alone (about 2 ms).

## Run locally

Follow the [README quick start](../README.md#quick-start) to run with the bundled snapshot. Open `http://localhost:8000/` for X-Ray or `http://localhost:8000/mobile` for the field view.

## Deploy in the DS2 sandbox

The `greenchagrisense` chart uses the official hackathon template and deploys image `greench-agrisense:0.1.0`. After the mentors deploy it, the expected [sandbox URL](https://greenchagrisensecomponent1.hackathon.ds2.icelab.cloud) serves the app. See the [Marketplace publishing steps](MARKETPLACE.md).

## Running with keys

The app works with none of the optional variables, using the bundled snapshot and deterministic Ask answers. `LLM_PROVIDER`, `LLM_MODEL_MAIN`, and `LLM_API_KEY` configure the Gemini planner. `DS2_BASE_URL` and `DS2_TOKEN_SOIL_WEATHER` configure live verification. Team Greench shares secret values with the mentors by email and keeps them out of commits.
