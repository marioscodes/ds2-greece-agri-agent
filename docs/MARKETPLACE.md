# DS2 Marketplace & IDT Kubernetes Checklist (+5 / +10 Bonus)

## 1. Prerequisites
- [ ] Run `./scripts/release.sh 0.1.0` to build `linux/amd64` image, package `dist/charts/agrisense-ds2-0.1.0.tgz`, and write `dist/charts/release_manifest.json`.
- [ ] Push `ghcr.io/marioscodes/agrisense-ds2:0.1.0` (and `:<git-sha>`) and set GitHub Packages visibility to **Public** (anonymous pull).
- [ ] Confirm chart values for IDT deploy (`charts/agrisense-ds2/values.yaml`):
  - `image.tag`: pinned release version (e.g. `"0.1.0"`, never `latest`).
  - `existingSecret`: optional K8s `Secret` with `LLM_API_KEY`, `LLM_PROVIDER`, `DS2_BASE_URL`, `DS2_TOKEN_*` (leave `""` for zero-key snapshot mode).
  - `ingress.enabled=true`, `ingress.host`, `ingress.path` (e.g. `/agrisense`), and matching `env.APP_BASE_PATH="/agrisense"`.

## 2. Zero-Key Cold-Install Smoke Test (`FRIDAY_PLAN §2.4`)
```bash
IMG=ghcr.io/marioscodes/agrisense-ds2:0.1.0
# Anonymous pull (verify public GHCR) + read-only cold boot with 512Mi limit, zero keys
docker pull --platform linux/amd64 "$IMG"
docker run -d --name agrisense-cold --read-only --tmpfs /tmp --memory 512m -p 8000:8000 "$IMG"
# Restart check + root probes (/healthz, /mobile, audio MP3, fresh Greek /api/ask)
docker restart agrisense-cold && sleep 3
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mobile
curl -fsSI http://127.0.0.1:8000/api/audio/O11.1_el.mp3
curl -fsS -X POST http://127.0.0.1:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question":"Τι συμβαίνει στο αγροτεμάχιο O11.1;"}'
docker rm -f agrisense-cold
# Stripped-prefix boot check (mirrors Ingress path /agrisense)
docker run -d --name agrisense-pfx --read-only --tmpfs /tmp --memory 512m \
  -e APP_BASE_PATH=/agrisense -p 8001:8000 "$IMG" && sleep 3
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8001/mobile
docker rm -f agrisense-pfx
```

## 3. Marketplace Upload (+5) & IDT Deploy (+10)
- [ ] Upload `dist/charts/agrisense-ds2-0.1.0.tgz` to the DS2 Marketplace portal (attach `release_manifest.json` metadata) before **17:30 CET**.
- [ ] Cold-install on IDT Kubernetes (zero-key default, or add `--set existingSecret=<name>`):
```bash
helm upgrade --install agrisense dist/charts/agrisense-ds2-0.1.0.tgz \
  --namespace agrisense --create-namespace \
  --set image.tag=0.1.0 \
  --set ingress.enabled=true --set ingress.host=<idt-host> \
  --set ingress.path=/agrisense --set env.APP_BASE_PATH=/agrisense
kubectl -n agrisense rollout status deploy/agrisense-agrisense-ds2 --timeout=120s
```
- [ ] Verify `/healthz`, `/mobile`, audio playback, and a fresh Greek `/api/ask` through the IDT Ingress URL.

## 4. Open Questions for Mentors
1. **Portal credentials:** Which DS2 Marketplace account/URL and upload workflow apply, and what is the approval cutoff before 17:30 CET?
2. **IDT ingress convention:** Should we expose at root `/` or a stripped prefix (`/agrisense`), and which `ingress.className` / TLS annotations does IDT require?
3. **Pilot data redistribution:** Are we cleared to bake the AgroNIT Thessaly snapshot (`bundle_state.json` + `obs_long.parquet`) inside a public GHCR image, or must it be mounted at deploy time?
