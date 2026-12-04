# DS2 Marketplace and IDT deployment

The container image is `ghcr.io/marioscodes/agrisense-ds2`. The Helm chart is `agrisense-ds2`, in `charts/agrisense-ds2/`. Run the following from `main`.

## Runtime configuration

- `DATA_SOURCE` and `SNAPSHOT_DIR` are configured under the chart's `env` section for snapshot mode.
- `DS2_TOKEN_SOIL_WEATHER` is optional and enables the AgroNIT live comparison.
- `LLM_PROVIDER`, `LLM_API_KEY`, and `LLM_MODEL_MAIN` are optional planner settings. Ask uses deterministic fallback without an LLM key.
- Set `existingSecret` to the name of a Kubernetes Secret in the release namespace to inject optional settings.

## Package and smoke-test

1. Confirm the bundled AgroNIT snapshot is cleared for public redistribution.
2. Build the image and package the chart at the release version.

   ```bash
   docker build --platform linux/amd64 -t ghcr.io/marioscodes/agrisense-ds2:0.1.0 .
   helm lint charts/agrisense-ds2
   helm package charts/agrisense-ds2 --destination dist/charts
   ```

3. Push the versioned image, make the GHCR package public, and verify a credential-free pull and startup.

   ```bash
   docker pull --platform linux/amd64 ghcr.io/marioscodes/agrisense-ds2:0.1.0
   docker run --rm --platform linux/amd64 --read-only --tmpfs /tmp -p 8000:8000 ghcr.io/marioscodes/agrisense-ds2:0.1.0
   ```

4. Check `/healthz`, open `/mobile`, play the O11.1 audio brief, and send a Greek question through Ask.

## Marketplace and IDT

Upload `dist/charts/agrisense-ds2-0.1.0.tgz` to the DS2 Marketplace. For a snapshot deployment on the IDT cluster, install the same package and pin the image tag.

```bash
helm upgrade --install agrisense-ds2 dist/charts/agrisense-ds2-0.1.0.tgz \
  --namespace agrisense --create-namespace --set image.tag=0.1.0
kubectl -n agrisense rollout status deployment/agrisense-ds2
kubectl -n agrisense port-forward service/agrisense-ds2 8000:8000
```

Repeat the smoke checks through the forwarded port. For public access, configure the chart's Ingress with the host and routing settings supplied by IDT.
