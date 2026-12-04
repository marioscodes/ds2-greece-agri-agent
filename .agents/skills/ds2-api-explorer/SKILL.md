---
name: ds2-api-explorer
description: Authenticate with DS2 data space APIs (Keycloak JWT or Basic Auth), discover Greek pilot datasets via CAT/RET/DSHARE, and emit a compact <2KB schema profile without polluting agent context with raw JSON.
---

> **Friday MVP (`AGENTS.md` §0 wins):** goal is ONE real feed mapped into `obs_long` by 12:15 EET. Profile with `uv run python scripts/profile_raw.py <file>`.

# DS2 API Explorer Skill

## When to Use
Use this skill whenever connecting to the DS2 Hackathon sandbox, inspecting new DS2 endpoints, or mapping live Friday Greek pilot schemas into `services/ds2_ingest/`.

## Hard Rules
1. **NEVER read raw multi-KB/MB API responses directly into agent context.** Always write raw responses to `data/raw/` and run a profiler script to emit a compact `<2 KB` `schema_profile.json` (keys, inferred types, min/max timestamps, null rates, and 3 sample rows).
2. **Preserve Provenance:** Always record `dataset_id`, `source_endpoint`, `fetched_at_utc`, `provider`, and any `policy`/`license` metadata returned by the catalog.
3. **Adaptive Auth:** Support all three:
   - Keycloak OIDC/OAuth2 Bearer JWT (auto-refresh before expiry)
   - HTTP Basic Auth (used by DS2 Discovery Catalogue `GET /catalog`, `GET /dataset/{id}`)
   - Static API Key header (if the hackathon sandbox uses a simplified gateway)

## Discovery Checklist (First 30 Minutes on Friday)
1. Load credentials from `.env` (never hardcode or commit credentials).
2. Probe OpenAPI / Swagger specs if exposed (`/openapi.json`, `/docs`, `/proxy/api-docs/`).
3. Query catalog (`GET /catalog`) and filter for Greece / Thessaly / AgroNIT / DigiAgro / agriculture datasets.
4. For each dataset, fetch metadata (`GET /dataset/{id}`) and a bounded sample slice of records.
5. Save raw payload under `data/raw/<dataset_id>.json` and generate `data/schema_profile.json`.
6. Update the declarative YAML field mapping in `services/ds2_ingest/schema_map.yaml` to map raw field names and units into `contracts/` canonical fields.
7. Run `pytest tests/test_ingest.py` before notifying Person B.
