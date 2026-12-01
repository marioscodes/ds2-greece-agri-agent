---
name: contract-sync-workflow
description: Coordinate parallel development across Person A (Herdr + Claude Code / agy / Codex) and Person B (Codex only) without merge conflicts or schema drift.
---

# Contract Sync & Parallel Workflow Skill

## Ownership Boundaries
- **Person A owns:** `mock_sandbox/`, `services/ds2_ingest/`, `services/preprocess/`, `evals/`.
- **Person B owns:** `services/agent_api/`, `frontend/`.
- **Shared (`contracts/`):** Schema changes require passing `pytest tests/test_contracts.py` and a short commit message prefixed with `contract:`.

## Herdr Multi-Worktree Rules (Person A)
- Run each parallel agent in its own git worktree (`herdr worktree create --branch feat/<name> --no-focus`) so agents never stomp on each other's working tree.
- Never run `git merge` inside worker worktrees; merge completed branches from the main orchestrator workspace after `pytest` passes.

## Teammate Sync Protocol (Person B — Codex Only)
1. Before starting a new Codex task: `git fetch origin && git rebase origin/main`.
2. Regenerate local DuckDB + L0 briefs from the latest contract/snapshot via `./scripts/refresh_local_db.sh`.
3. Keep PRs/branches scoped strictly to `services/agent_api/` or `frontend/`.
4. Never edit `services/preprocess/` or `services/ds2_ingest/` directly — if a new metric or DuckDB column is needed, request it in `contracts/` first.

## Friday Sync Checkpoints (EET)
- **12:30 EET:** Contract Freeze after live DS2 sandbox schema inspection.
- **14:30 EET:** Integration Merge #1 (live DuckDB + live agent API + UI).
- **16:30 EET:** Integration Merge #2 (differentiator features + EN/EL polish).
- **17:00 EET:** Feature Freeze (bugfixes, QA, and demo rehearsal only).
