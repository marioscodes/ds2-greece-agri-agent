---
name: contract-sync-workflow
description: Coordinate parallel development across Person A (Herdr max 2 lanes + Claude Code / agy / Codex) and Person B (Codex only, ~10 deliverables) using Thursday 14:30 EET full contract freeze, committed TS types, uv.lock, Parquet + handoff_manifest.json + make accept-handoff, and single-container Helm chart packaging.
---

# Contract Sync & Parallel Workflow Skill (v4 — Video + Marketplace Helm)

## Ownership Boundaries (~10 Tight Items for Person B)
- **Person A owns:** `contracts/` (lead), `mock_sandbox/`, `services/ds2_ingest/` (incl. `services/ds2_ingest/schema_map.yaml`, `verify_live()` with timeout & circuit breaker, static DCAT JSON-LD), `services/preprocess/` (QC, 3 deterministic tools, precomputed 3-stop slider grid, raw/cleaned verdict pair, proof stats, rules engine, verifier, phrasing + 4 cache-locked MP3s + `media_manifest.json`), `evals/`, `Dockerfile`, `charts/agrisense-ds2/`.
- **Person B (Codex only) owns:** `services/agent_api/` (thin FastAPI `/healthz`, `/api/*` snapshot endpoints, live `POST /api/ask` 3-tool planner with zero-key deterministic fallback, pass-through `POST /api/ds2/verify-live`, static `/api/audio/*`, `/api/ds2/*`, and `frontend/dist` SPA serving), `frontend/` (`/mobile` Concept 1 + `/` Phone + collapsible X-Ray Split Stage).

## Thursday 14:30 EET Full Contract Freeze & Environment Pinning
- Freeze BOTH domain models AND canonical `/api/*` request/response/error shapes + Person A's Python adapter signatures on **Thursday 14:30 EET** so Person B builds stably Thu afternoon–Fri.
- Commit generated `frontend/src/types/contracts.ts` + full `/api/*` endpoint fixtures + playable audio for **BOTH** hero narratives (`fault` and `trust_certificate`, plus missing-data, Ask refusal/timeout, and Verify unavailable/not-comparable states).
- Enforce freeze mechanically via `make contract-check` (plain diff on `contracts.ts` + `pytest tests/test_contracts.py`).
- Store UTC everywhere; use `Europe/Athens` for UI display and pre-dawn (`[03:00, 05:00)`) grouping; pin Python in `.python-version` and DuckDB in `uv.lock`.

## Parquet + 2-Stage Friday Handoff (`make handoff-data` → `make handoff-release`)
- Never commit or share `.duckdb` binaries (always build `/tmp/agri.duckdb` once at startup via 1 Uvicorn worker; independent cursors per request).
- **Stage 1 (Fri 12:15 — Data & Provenance):** Person A runs `make handoff-data` (`obs_long.parquet` + provenance + `CapabilityReport`); Person B runs `git pull && make accept-data` (`make db` + contract check + real parcel IDs/Demo Clock render).
- **Story Lock (Fri 13:30):** After `scripts/hunt_real_faults.py`, lock hero parcel, verdict, and narrative (`fault` vs `trust_certificate`).
- **Stage 2 (Fri 14:45 — Full Release Bundle):** Person A runs `make handoff-release` writing `data/snapshots/latest/` (`obs_long.parquet`, `bundle_state.json`, `slider_grid.json`, `dcat.jsonld`, `audio/*.mp3` + `media_manifest.json`, and `handoff_manifest.json` with immutable `bundle_version` and SHA-256 of every payload file excluding manifest's own digest). Person B runs `git pull && make accept-handoff` before activating (else retains last passing bundle).

## Herdr Rules (Person A — Max 2 Active Friday Lanes)
- Run at most **2 active worker worktrees** (`wt-ingest` + `wt-preprocess`) plus `orchestrator` + `runtime` shell pane. Only `wt-ingest` edits `services/ds2_ingest/schema_map.yaml`.

## Friday Sync Checkpoints (EET — Hard Submission 18:30 EET / 17:30 CET)
- **Thu 18:00–20:00 (Go/No-Go):** Second person cold-starts Docker image with zero keys, opens 1 parcel, checks verdict, asks fresh Greek question, records 20s clip; rehearse `export_to_hackathon_repo.sh` into disposable clone.
- **Fri 11:20:** Mentor escalation (auth/endpoints + **DS2 Marketplace upload/account** + IDT ingress prefix + pilot-data redistribution permission + publish-back check).
- **Fri 12:15:** Stage 1 Data & Provenance handoff (`make handoff-data` / `make accept-data`).
- **Fri 13:30:** Story Lock (after `hunt_real_faults.py`).
- **Fri 14:45:** Stage 2 Full Release Bundle (`make handoff-release` / `make accept-handoff`); B begins video capture as soon as story passes.
- **Fri 15:30:** **HARD CODE FREEZE** + final evals.
- **Fri 15:30–16:15:** Final `linux/amd64` Docker image → public GHCR push → Chart Acceptance Test (root + stripped prefix, zero keys, restart) → `.tgz` in `dist/charts/` + `release_manifest.json` → **upload to DS2 Portal Marketplace by 16:15 EET**.
- **Fri 17:00:** Playable MP4 exported (`<= 3:50`, `<4:00`).
- **Fri 17:30:** Verified Google Drive / WeTransfer upload (incognito playback confirmed) + clean repo pushed.
- **Fri 18:00:** Final submission complete (30-min buffer before 17:30 CET / 18:30 EET cutoff).
