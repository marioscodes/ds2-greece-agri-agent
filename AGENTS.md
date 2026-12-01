# DS2 Hackathon — Greece Precision Agriculture AI Agent (`AGENTS.md`)

This file is the single source of truth for **all coding agents** working on this repository (**Claude Code**, **Codex**, and **Antigravity / `agy`**). `CLAUDE.md` is symlinked to this file.

## 1. Mission
Build a **preprocessing-first AI agent** on top of the **DS2 (DataSpace, DataShare 2.0)** APIs for the **Greece Precision Agriculture Pilot** (Thessaly / AgroNIT / DigiAgro DS: crop yield, irrigation, soil & microclimate sensors).
The agent translates complex, messy raw sensor telemetry into **plain-word, grounded, actionable advice** (English + Greek) with full DS2 data lineage and sensor-quality awareness.

## 2. Core Architectural Rules (Non-Negotiable)
1. **Preprocessing First — Zero LLM Math:** All resampling, deduplication, sensor fault detection, anomaly scoring, $ET_0$/VPD/GDD calculations, and aggregations happen deterministically in Python + DuckDB (`services/preprocess/`). The runtime LLM NEVER receives raw unfiltered IoT JSON dumps.
2. **Contract-Driven Boundaries:** All cross-module data shapes live in `contracts/`. Never invent ad-hoc JSON fields in `services/` or `frontend/` without updating `contracts/` and passing `pytest tests/test_contracts.py`.
3. **Token Hygiene for Coding Agents:**
   - NEVER paste raw JSON/CSV data files into agent context.
   - Always run `python scripts/profile_raw.py <file>` to generate a compact `<2 KB` `schema_profile.json` before writing adapters.
4. **Honest Grounding & Provenance:** Every numeric metric returned by the runtime agent must trace to a DuckDB view/tool result, a DS2 dataset ID, and a `SensorQualityScorecard` status.
5. **Live-First with Graceful Snapshot Fallback:** Ingestion queries live DS2 APIs first and persists a timestamped snapshot; if the sandbox stalls during the demo, the backend transparently serves the latest verified snapshot with an explicit `mode: "cached_snapshot"` + timestamp badge.

## 3. Repository Ownership (2-Person Parallel Workflow)
To avoid merge conflicts on Friday:
- **Shared Contract (`contracts/`):** Coordinated updates only; always run contract tests before committing.
- **Person A (Herdr + Claude Code / agy / Codex):**
  - `mock_sandbox/`
  - `services/ds2_ingest/`
  - `services/preprocess/`
  - `evals/`
- **Person B (Codex):**
  - `services/agent_api/`
  - `frontend/`

## 4. Shared Custom Skills
Read the relevant skill in `.agents/skills/` before working in its domain:
- `.agents/skills/ds2-api-explorer/SKILL.md` — Auth (Keycloak/Basic), DS2 catalog discovery, compact schema profiling.
- `.agents/skills/agri-preprocess-contract/SKILL.md` — Canonical units, sensor QA bounds, agronomic KPI formulas, DuckDB conventions.
- `.agents/skills/contract-sync-workflow/SKILL.md` — Safe branch/worktree workflow between Person A (Herdr) and Person B (Codex).
- `.agents/skills/demo-grounding-qa/SKILL.md` — Pre-demo verification for grounding, latency, fallback, and provenance.

## 5. Git & Branching Conventions
- Keep `main` always runnable (`pytest` green).
- Use short-lived feature branches: `feat/ds2-ingest`, `feat/preprocess`, `feat/agent-api`, `feat/frontend`, `feat/eval-qa`.
- Never commit `.env`, API keys, raw multi-MB datasets, or `.duckdb` binaries.
- Use `./scripts/export_to_hackathon_repo.sh <target-remote-url>` to cleanly push a squashed/sanitized copy to the official hackathon submission repository without internal notes or private history.
