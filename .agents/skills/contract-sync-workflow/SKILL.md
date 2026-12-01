---
name: contract-sync-workflow
description: Coordinate parallel development across Person A (Herdr max 2 lanes + Claude Code / agy / Codex) and Person B (Codex only, ~12 deliverables) using Wednesday 14:00 output-contract freeze, committed TS types, uv.lock, and Parquet + handoff_manifest.json + make accept-handoff.
---

# Contract Sync & Parallel Workflow Skill (v3 — Red-Team Hardened)

## Ownership Boundaries (~12 Tight Items for Person B)
- **Person A owns:** `contracts/` (lead), `mock_sandbox/`, `services/ds2_ingest/` (incl. `services/ds2_ingest/schema_map.yaml`, `verify_live()` with timeout & circuit breaker, static DCAT JSON-LD), `services/preprocess/` (QC, 3 deterministic tools, precomputed 3-stop slider grid, raw/cleaned verdict pair, proof/closing stats, rules engine, verifier, phrasing + 4 cache-locked MP3s + `media_manifest.json`), `evals/`.
- **Person B (Codex only) owns:** `services/agent_api/` (thin FastAPI `/api/*` snapshot endpoints, live `POST /api/ask` 3-tool planner, pass-through `POST /api/ds2/verify-live`, static `/api/audio/*` & `/api/ds2/*` serving), `frontend/` (`/mobile` Concept 1 + `/` 2-state Stage & Closing Slide).

## Wednesday 14:00 Full Contract Freeze & Environment Pinning
- Freeze BOTH domain models AND canonical `/api/*` request/response/error shapes + Person A's Python adapter signatures on **Wednesday 14:00** (NOT Thursday!) so Person B builds stably Wed–Thu.
- Commit generated `frontend/src/types/contracts.ts` + full `/api/*` endpoint fixtures + playable audio for **BOTH** hero narratives (`fault` and `trust_certificate`, plus missing-data, Ask refusal/timeout, and Verify unavailable/not-comparable states).
- Enforce freeze mechanically via `make contract-check` (plain diff on `contracts.ts` + `pytest tests/test_contracts.py`).
- Store UTC everywhere; use `Europe/Athens` for UI display and pre-dawn (`[03:00, 05:00)`) grouping; pin Python in `.python-version` and DuckDB in `uv.lock`.

## Parquet + `handoff_manifest.json` + `make accept-handoff`
- Never commit or share `.duckdb` binaries.
- Person A runs `make handoff` → ships `snapshots/latest/*.parquet`, slider grid, static DCAT, 4 decoded MP3s + `media_manifest.json`, regenerated `live_golden.json`, and `handoff_manifest.json` (checksums for EVERY bundle artifact, `CONTRACT_VERSION`, `dataset_id`, `data_span_days`, `cadence`, `fetched_at`, expected hero ID, verdict, and narrative).
- Person B runs `git pull && make accept-handoff` (checksums every bundle artifact, validates `make db`, contract check, all 4 audio/hash/caption entries, and hero ID/verdict/narrative before activation). Failures go back to A while B stays on the last passing bundle.

## Herdr Rules (Person A — Max 2 Active Friday Lanes)
- Run at most **2 active worker worktrees** (`wt-ingest` + `wt-preprocess`) plus `orchestrator` + `runtime` shell pane. Only `wt-ingest` edits `services/ds2_ingest/schema_map.yaml`.

## Friday Sync Checkpoints (EET)
- **11:20:** Mentor escalation (auth/endpoints + push publish-back check).
- **11:45:** Stop catalog exploration; pick 1 primary Greek feed.
- **12:15:** First Parquet handoff (`make handoff`) OR clean cut to rehearsed Hybrid bundle by 12:30.
- **12:30–12:45:** Smoke Merge #0 & Story Lock (1 hero parcel, 1 decision, 1 source record, `fault` vs `trust_certificate` flag).
- **14:30:** Integration Merge #1 (live `POST /api/ask` + live `POST /api/ds2/verify-live` QC diff + 4 MP3s).
- **15:30:** Record `v1` backup video.
- **16:30:** Hard Feature Freeze + `make freeze-demo` (promote atomically ONLY when localized copy, captions, MP3 checksums, hero story & golden Q&A all pass).
- **18:00:** Final backup video verified; **18:15:** final golden Q&A + live token check.
