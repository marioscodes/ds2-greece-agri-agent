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

## Parquet + `handoff_manifest.json` + `make accept-handoff`
- Never commit or share `.duckdb` binaries (always build DuckDB to `/tmp/agri.duckdb`).
- Person A runs `make handoff` → ships `data/snapshots/latest/` containing `obs_long.parquet`, `slider_grid.json`, `dcat.jsonld`, `audio/*.mp3` (4 decoded clips) + `media_manifest.json`, regenerated `contracts/fixtures/live_golden.json`, and `handoff_manifest.json` (checksums for EVERY bundle artifact, `CONTRACT_VERSION`, `dataset_id`, `data_span_days`, `cadence`, `fetched_at`, expected hero ID, verdict, and narrative).
- Person B runs `git pull && make accept-handoff` (checksums every bundle artifact, validates `make db`, contract check, all 4 audio/hash/caption entries, and hero ID/verdict/narrative before activation). Failures go back to A while B stays on the last passing bundle.

## Herdr Rules (Person A — Max 2 Active Friday Lanes)
- Run at most **2 active worker worktrees** (`wt-ingest` + `wt-preprocess`) plus `orchestrator` + `runtime` shell pane. Only `wt-ingest` edits `services/ds2_ingest/schema_map.yaml`.

## Friday Sync Checkpoints (EET — Hard Submission 18:30 EET / 17:30 CET)
- **11:20:** Mentor escalation (auth/endpoints + exact **DS2 Marketplace Helm chart upload & IDT env specs** + publish-back check).
- **11:45:** Stop catalog exploration; pick 1 primary Greek feed.
- **12:15:** First Parquet handoff (`make handoff`) OR clean cut to rehearsed Hybrid bundle by 12:30.
- **12:30–12:45:** Story Lock (1 hero parcel, 1 decision, 1 source record, `fault` vs `trust_certificate` flag, Demo Clock date).
- **14:45:** Integration Merge (live `POST /api/ask` + zero-key fallback + live `POST /api/ds2/verify-live` QC diff + 4 live MP3s).
- **15:30:** **HARD CODE FREEZE** + `make freeze-demo` (promote atomically ONLY when localized copy, captions, MP3 checksums, hero story & golden Q&A all pass).
- **15:30–16:15:** Build final `linux/amd64` Docker image → public GHCR push → `helm lint && helm package` → **publish Helm Chart on DS2 Portal Marketplace by 16:15 EET (+15 bonus pts)**.
- **16:15–17:45:** Record & edit modular 5-scene **4-minute video** (target 3:45, `<4:00`).
- **17:45–18:30:** Upload MP4 to Google Drive / WeTransfer (verify public link!), verify Marketplace chart, submit before **18:30 EET (17:30 CET)**.
