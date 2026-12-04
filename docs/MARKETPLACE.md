# Publish AgriSense DS2 to the DS2 Marketplace

Team Greench's Marketplace agent is `greenchagrisense`. Its chart in `charts/hackathon/greenchagrisense/` uses the official hackathon template. `charts/agrisense-ds2/` is the generic standalone Helm chart.

## Rebuild the upload artifacts

Run from the repository root.

```bash
mkdir -p dist/marketplace
docker build -t greench-agrisense:0.1.0 .
docker save -o dist/marketplace/greench-agrisense_0.1.0.tar greench-agrisense:0.1.0
(cd charts/hackathon/greenchagrisense && zip -qr ../../../dist/marketplace/greenchagrisense-chart-contents.zip .)
```

The ZIP contains `Chart.yaml`, `values.yaml`, and `templates/` at its root.

## Publish and request deployment

1. Sign in with the organiser-provided credentials. Create an **on-premise** asset named `greenchagrisense` and upload the chart ZIP and Docker image TAR. [DS2 Module Marketplace](https://marketplacefrontend.central.ds2.icelab.cloud/)
2. Open an issue titled **Marketplace Published Agent greenchagrisense** in `ds2-eu/HackathonDS2`. Include deployment parameters and attach a screenshot of the Marketplace asset pending approval. Use the local draft at `dist/marketplace/HACKATHON_ISSUE.md`. [HackathonDS2 issues](https://github.com/ds2-eu/HackathonDS2/issues)
3. The mentors deploy the published agent to the sandbox. After deployment, check `/healthz`, the X-Ray view at `/`, and the field view at `/mobile`. [Expected sandbox URL](https://greenchagrisensecomponent1.hackathon.ds2.icelab.cloud)

## Deployment parameters

The container listens on port `8000`. Chart settings live under `greenchagrisensecomponent1.config` in `values.yaml`.

| Variable | Value or purpose |
| --- | --- |
| `DATA_SOURCE` | `snapshot` |
| `SNAPSHOT_DIR` | `/app/data/snapshots/latest` |
| `DUCKDB_PATH` | `/tmp/agri.duckdb` |
| `LLM_PROVIDER` | `gemini` (optional planner) |
| `LLM_MODEL_MAIN` | `gemini-3.5-flash-lite` (optional planner) |
| `LLM_API_KEY` | Optional Gemini key, shared by email |
| `DS2_BASE_URL` | `https://ds2dataplane.idt.digiagro.ds2.agronit.gr/api/public` (live verification) |
| `DS2_TOKEN_SOIL_WEATHER` | Optional AgroNIT soil and weather token, shared by email |

The chart and image provide defaults for snapshot mode. With both secrets unset, the agent serves the bundled snapshot and answers questions deterministically.
