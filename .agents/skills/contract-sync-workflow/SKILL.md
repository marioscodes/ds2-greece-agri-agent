---
name: contract-sync-workflow
description: Coordinate the 2-person Friday MVP build (Person A data & brains, Person B API/UI/video) around the frozen contract in contracts/models.py — generated contracts.ts, worked fixtures, 3 tool signatures, make contract-check, merge points, and the change procedure.
---

# Contract Sync & Parallel Workflow Skill (v5 — Friday MVP)

`AGENTS.md` §0 wins over anything here.

## The contract (frozen Fri 2026-12-04 10:15 EET, `CONTRACT_VERSION` 1.0.0)
| File | What | Who edits |
|---|---|---|
| `contracts/models.py` | All domain + `/api/*` shapes (Pydantic v2, `extra="forbid"`) | A leads, both agree |
| `frontend/src/types/contracts.ts` | **Generated** TS types — never hand-edit | `make contracts` |
| `contracts/fixtures/bundle_state.json` | Worked `BundleState`: 3 parcels (CHECK_SENSOR hero w/ stuck probe + unavailable tank, WATER, NO_WATER) | `scripts/make_fixture.py` |
| `contracts/fixtures/api/*.json` | One example per endpoint + edge state (ask answered/clarification/out-of-range/refusal, verify comparable/unavailable, 404) | `scripts/make_fixture.py` |
| `services/preprocess/tools.py` | The 3 tool signatures; work on the fixture today | A owns internals |

**Shape is frozen; values are not.** A replaces fixture values with real data freely as long as the shape validates.

## Changing a shape (rare)
1. Say it out loud to the other person; both agree.
2. Edit `contracts/models.py`, bump `CONTRACT_VERSION` (minor for additive, major for breaking).
3. Update `scripts/make_fixture.py` if needed → `make contracts` → `make contract-check`.
4. Commit models + fixtures + `contracts.ts` in ONE commit; tell the other person to pull.

## Data handoff (no ceremony)
- A writes `data/snapshots/latest/bundle_state.json` (+ `obs_long.parquet`, `audio/*.mp3`) and commits it at each merge point.
- B runs with `DATA_SOURCE=snapshot SNAPSHOT_DIR=data/snapshots/latest`. Until the first real bundle, `DATA_SOURCE=fixtures`.
- Before pushing a bundle, A validates it: `uv run python -c "from contracts.models import BundleState; BundleState.model_validate_json(open('data/snapshots/latest/bundle_state.json').read())"`.
- Never commit `.duckdb`; build it from Parquet at startup.

## Merge points (EET)
**12:15** first real bundle · **13:30** story lock (together, 15 min) · **15:00** container + question run · **15:30** hard code freeze.
Branches: `feat/data` (A), `feat/app` (B). `main` must stay green (`make test`).
