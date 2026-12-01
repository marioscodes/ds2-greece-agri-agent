---
name: contract-sync-workflow
description: Coordinate parallel development across Person A (Herdr max 2 lanes + Claude Code / agy / Codex) and Person B (Codex only) using Thursday output-contract freeze, generated TS types, golden fixtures, and Parquet + make db handoff.
---

# Contract Sync & Parallel Workflow Skill (v2)

## Ownership Boundaries (Rebalanced)
- **Person A owns:** `contracts/` (lead), `mock_sandbox/`, `services/ds2_ingest/`, `services/preprocess/` (including the 3 deterministic L1 tools, rules engine, and verifier), `evals/`.
- **Person B (Codex only) owns:** `services/agent_api/` (thin FastAPI wrapper + 1 LLM phrasing call + cached TTS), `frontend/`.

## Output-Contract Freeze & Codegen Rule
- Output contracts (`Observation`, `QCFlag`, `SensorScorecard`, `CapabilityReport`, `KPIValue`, `GroundedFact`, `ActionCard`, `Provenance`) freeze on **Thursday**.
- Every Pydantic v2 contract change MUST regenerate JSON Schema, TypeScript types (`frontend/src/types/contracts.ts`), and validated `contracts/fixtures/*.json`, and pass `pytest tests/test_contracts.py`.
- Person B NEVER hand-writes contract types; on Friday, schema surprises are absorbed solely in `services/ds2_ingest/` adapters mapping into `obs_long`.

## Parquet + `make db` Handoff (No Binary `.duckdb` Sharing)
- Never share or commit `.duckdb` binaries.
- Person A commits/ships compact Parquet snapshots (`data/snapshots/*.parquet`); Person B runs `make db` to rebuild DuckDB identically in <2 seconds.

## Herdr Rules (Person A — Max 2 Active Friday Lanes)
- On Friday, run at most **2 active worker worktrees** (`wt-ingest` + `wt-preprocess`) plus the main orchestrator + 1 runtime shell pane, so human diff review never becomes the bottleneck.

## Friday Sync Checkpoints (EET)
- **11:00 – 12:15:** Sandbox recon + map live DS2 endpoints into `obs_long` via `schema_map.yaml`.
- **12:15:** First live Parquet snapshot (`make db` green); Person B verifies live cards render with zero contract changes.
- **14:30:** Integration Merge #1 (live DS2 proof drawer + cleaned dataset DCAT export + cached TTS audio).
- **16:30:** Integration Merge #2 (polish + fault-detection precision/recall badge + 10-item golden Q&A eval).
- **17:00:** Feature Freeze + capture fresh verified Friday demo snapshot.
- **17:30 – 18:15:** Rehearse 4-min demo + record backup video by 18:00 + re-run golden Q&A at 18:15.
