# AgriSense DS2 · Hackathon submission

AgriSense DS2 turns real AgroNIT telemetry from Thessaly into irrigation guidance farmers can check in English or Greek. On peach parcel O11.1, probe #24 stayed at its dry ceiling for 99.4% of 7,393 hourly readings from 1 April 2024 onward, across 11 irrigations totalling 784.2 mm. Deterministic Python and DuckDB QC changes the verdict from `WATER` to `CHECK_SENSOR`. The mobile view shows the action, and X-Ray shows the raw and cleaned evidence with traceable fact IDs.

**Data and provenance.** The demo clock is 14 July 2025 at 23:00 UTC, or 15 July at 02:00 in Athens. `origin: real` identifies pilot observations, `origin: assumed` labels inputs such as irrigation thresholds and tariffs, and `origin: synthetic` identifies generated demo data. `DS2-LIVE` appears after a successful DS2 call. The verified run matched all 229 overlapping readings and agreed on QC flags. `DS2-PATTERN` marks our consumer-side processing, and `METHOD-REF` marks published methods.

| Parcel | Crop | Raw | Cleaned |
| --- | --- | --- | --- |
| O11.1 | Peach | `WATER` | `CHECK_SENSOR` |
| A49.1 | Olive | `WATER` | `CHECK_SENSOR` |
| Z1.1 | Wine grape | `WATER` | `WATER` |
| D3.1 | Potato | `NO_WATER` | `NO_WATER` |

**QC and limits.** QC checks ranges, flat runs, missing hours, Hampel spikes, and dry readings that persist after logged irrigation. Hourly means lack uplink IDs, so the feed supports gap-based outage detection and flat-run flags, with packet-based stuck-versus-outage confirmation unavailable. The `-1000` error sentinel can also contaminate hourly means. Parcels assigned to the same gateway and node share readings from one physical sensor. Refill thresholds are indicative. Method references are Shock & Wang (2011) for soil-water tension and Pearson et al. (2016) for the Hampel filter. Known gap: on 7 July 2025 Z1.1's probe jumps between about 3 and 200 kPa within hours (an intermittent open circuit, not soil drying) and these readings pass QC. A drying-rate rule catches them but also drops Z1.1's trust from B to D, so it is not shipped yet ([issue #10](https://github.com/marioscodes/ds2-greece-agri-agent/issues/10)).

**Run from `main`.** With the release image available, run:

```bash
docker run --rm --platform linux/amd64 -p 8000:8000 ghcr.io/marioscodes/agrisense-ds2:0.1.0
```

For a source run, use `uv sync` and `npm --prefix frontend ci && npm --prefix frontend run build`, then run:

```bash
DATA_SOURCE=snapshot SNAPSHOT_DIR=data/snapshots/latest uv run uvicorn services.agent_api.app:app --port 8000
```

Open `http://localhost:8000/` for X-Ray or `/mobile` for the field view. The optional Gemini planner selects a deterministic tool. Ask also works without a key. On main, 184 tests passed. Ask scored 24/24 (EN 12/12, EL 12/12) with Gemini enabled (19 LLM-planned, 5 deterministic, p95 about 0.75 s) and 24/24 with deterministic fallback alone.

**Team.** Person A owned DS2 ingestion, QC, contracts, snapshots, Docker and Helm. Person B owned the API, frontend and video.
