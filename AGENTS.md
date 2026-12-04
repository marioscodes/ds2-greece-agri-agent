# DS2 Hackathon — Greece Precision Agriculture AI Agent (`AGENTS.md`)

Single source of truth for **all coding agents** (Claude Code, Codex, `agy`). `CLAUDE.md` is a symlink to this file.

> ## ⚠ §0 FRIDAY MVP OVERRIDE (Fri 2026-12-04) — read this first
> The Thursday build did not happen. We build the **MVP** below in one day. **If anything later in this repo
> (docs/, skills) conflicts with §0, §0 wins.** Do not build anything on the CUT list unless a human asks.
>
> **Deadline:** submit by **18:00 EET** (hard cutoff 18:30 EET / 17:30 CET). **Code freeze 15:30 EET.**
> **Scoring:** usefulness 40 · video 40 · works on more than one question 20 · Marketplace/IDT bonus +15.
>
> **BUILD (in priority order)**
> 1. One real DS2 feed → `obs_long` (DuckDB) → QC (range, stuck-vs-outage via received uplinks, simple Hampel spike) → `SensorScorecard` → verdict (`CHECK_SENSOR` > `WATER` > `NO_WATER`) → `bundle_state.json`.
> 2. The 3 tools in `services/preprocess/tools.py` (signatures frozen).
> 3. `POST /api/ask`: deterministic EN/EL fallback first, then 1 LLM provider on top. 3 s budget, max 1 tool.
> 4. `/mobile`: parcel switcher, verdict, 3 KPIs, EN/ΕΛ toggle, transcript (+ 🔊 if MP3 exists).
> 5. `/`: phone frame + X-Ray panel (raw-vs-cleaned chart, fact popovers, Ask panel, Verify Live button).
> 6. One real `verify_live()` DS2 call (plain timeout, no circuit breaker).
> 7. `Dockerfile` (single container, non-root, `0.0.0.0:8000`, relative base `./`).
> 8. **Stretch, only if 7 works by 15:00:** Helm chart + Marketplace upload (+5), IDT deploy (+10).
>
> **CUT (do not build):** SHA-bound `media_manifest` promotion rules · `handoff_manifest` checksums / `make accept-*`
> ceremony · circuit breaker · DCAT-AP JSON-LD · 3-stop slider + `slider_grid.json` · FAO-56 water-balance fallback ·
> Hargreaves/Open-Meteo ET₀ gating · held-out regression eval harness · `mock_sandbox/` chaos switches ·
> stripped-prefix Helm acceptance matrix · GHCR release manifest. Show `"not assessed"` where a stat is missing.
>
> **Video is 40 points:** recording starts **15:30 at the latest** with whatever works.

## 1. Mission
Turn messy DS2 sensor telemetry from the Greece pilot (Thessaly / AgroNIT) into a trustworthy cleaned data
product (`obs_long`), a plain-word mobile field view (`/mobile`), and an agent that answers questions using
**only** deterministic tools, with every number traceable to a `fact_id`.

## 2. Non-negotiable rules (still apply under §0)
1. **Deterministic core.** Python + DuckDB compute all QC, verdicts, numbers and `fact_ids`. The LLM only picks one
   allowlisted tool and phrases the answer. It never computes numbers or reads raw IoT data.
2. **Contract is frozen** in `contracts/models.py` (`CONTRACT_VERSION`). TS types in `frontend/src/types/contracts.ts`
   are generated. Changing a shape needs both people to agree → edit `models.py` → `make contracts` → commit together.
   `make contract-check` must pass on `main`.
3. **Honest badges:** `DS2-LIVE` (a real DS2 endpoint was actually called, shown only after success),
   `DS2-PATTERN` (our consumer-side component), `METHOD-REF` (peer-reviewed method; max 2 citations on screen).
   Synthetic or assumed values carry `origin: synthetic | assumed`.
4. **Time:** store UTC; display `Europe/Athens`. "Now" is the **Demo Clock** = max accepted observed `ts_utc`, never `NOW()`.
   Say the observation date in the first 15 s of the video.
5. **Watermark sensors:** kPa, higher = drier. 200 kPa is the sensor's dry ceiling (not saturation).
   Count received `uplink_id`s: < 50 % of expected → `OUTAGE`, not `STUCK`. Never fill missing rain with 0.
6. **Subpath safety:** frontend uses relative URLs (`./api/...`, Vite `base: './'`); SPA fallback only on `/` and `/mobile`,
   so unknown `/api/*` returns a real 404.
7. **Token hygiene:** never paste raw JSON/CSV into agent context. Run `uv run python scripts/profile_raw.py <file>` first.
8. **Never commit** `.env`, keys, `.duckdb` files, or raw multi-MB datasets. Run `./scripts/check_secrets.sh` before pushing.

## 3. Two-person split (one seam: A produces data, B shows it)

| | **Person A — data & brains** | **Person B — API, UI & video** |
|---|---|---|
| Owns | `services/ds2_ingest/`, `services/preprocess/`, `contracts/` (lead), `Dockerfile`, `charts/` | `services/agent_api/`, `frontend/`, the video |
| Never edits | `frontend/`, `services/agent_api/` | `services/preprocess/` internals, `services/ds2_ingest/` |
| Handoff | writes `data/snapshots/latest/bundle_state.json` (shape = `BundleState`) and keeps `tools.py` working | serves it (`DATA_SOURCE=snapshot`) and calls `tools.py`; builds against `contracts/fixtures/` until then |

**Interfaces (frozen):** `BundleState` JSON · `get_farm_status()` · `get_parcel_diagnostics(parcel)` ·
`simulate_irrigation_plan(parcel, planned_mm, tariff_eur_m3=None)` · `/api/*` shapes · `verify_live() -> VerifyLiveResponse`.

**Timeline (EET):** see `docs/FRIDAY_PLAN.md` §3. Merge points to `main`: **12:15, 13:30 (story lock), 15:00, 15:30 (freeze)**.

**Branches:** `feat/data` (A), `feat/app` (B). Keep `main` green (`make test`). One coding agent per lane, told to stay in its own folders.

## 4. Commands
```bash
uv sync                       # Python 3.14 + pinned deps (uv.lock)
make contracts                # regenerate fixtures + contracts.ts from contracts/models.py
make contract-check           # TS current + fixtures validate + tool behaviour tests
make test                     # all tests
uv run python scripts/profile_raw.py <file>   # <2 KB profile of a raw file
```

## 5. Reference docs (background; §0 overrides them)
- `docs/FRIDAY_PLAN.md` — timeline, split, video storyboard.
- `docs/MOBILE_UI_PLAN.md` — `/mobile` + `/` UI spec and `/api/*` route table (Person B).
- `docs/SCIENCE_AND_PRESENTATION.md` — QC methods, thresholds, citations (Person A). Use the MVP subset.
- `.agents/skills/` — domain skills. Their older process steps (handoff checksums, Thursday freeze) are superseded by §0.
- Export to the official repo: `./scripts/export_to_hackathon_repo.sh <target-clone-dir> [ref]`.
