---
name: demo-grounding-qa
description: Pre-submission verification checklist covering held-out event-level fault regression, clean-data false-event rate, 20-item diverse EN/EL Q&A, live DS2 QC diff, zero-key IDT container smoke test, Helm chart lint, and 4-minute video quality checks.
---

> **Friday MVP (`AGENTS.md` §0 wins):** the must-run checks are (1) `make test`, (2) 10+ unseen EN/EL questions against `POST /api/ask` in both modes, (3) container boots with zero keys and `/mobile` works, (4) video plays in incognito. Everything else here is optional.

# Demo Grounding, Container Deploy & Video QA Skill (v3)

## Mandatory Verification Gates (Run Thu Evening on Fixtures, Fri at 15:15 Before Code Freeze)

1. **Held-Out Fault Regression & Clean-Data False-Event Rate (No Circular P/R):**
   - Freeze QC thresholds at a commit SHA *before* holdout; match events **one-to-one by `(sensor, type, overlap)`** on a held-out synthetic seed (varying magnitudes/durations + irrigation-lookalike hard negatives) and report **precision/recall with raw counts**.
   - On real Friday data, report **independently adjudicated false events per observed clean probe-day** ONLY with a named independent reviewer & exposure denominator—otherwise display `not assessed`.
2. **20-Item Diverse Multi-Question HTTP Q&A (20 pts Rubric + +10 IDT Bonus):**
   - Run `evals/run_grounding_eval.py` over **HTTP `POST /api/ask`** across **20+ unseen EN/EL queries** (farm overview, parcel comparison via `get_farm_status()`, specific parcel by ID/name/crop/Greek accents, faulty sensor, arbitrary `0–100 mm` incl. Greek decimal comma `25,5 mm`, out-of-range dose, missing/unknown/ambiguous parcel, off-topic refusal, and forced provider failure/timeout) in **BOTH** `llm` mode AND `deterministic_fallback` (zero LLM API key!) mode.
   - Assert per query: selected entity, tool args, deterministic value, `fact_ids[]` citation, `planner_mode`, max 1 tool executed, and total wall-clock latency `< 3.0s`.
3. **3 Honest Attribution Badges Check:**
   - Verify UI uses strictly **`DS2-LIVE`** (shown only after a successful live call, naming exact endpoint & component), **`DS2-PATTERN`** (local companion), and **`METHOD-REF`** (max 2 citations visible). Never overload `ALIGNED`.
4. **Live DS2 QC Diff & Fallback Resilience:**
   - Verify `POST /api/ds2/verify-live` diffs matching keys and UTC windows with equal warm-up and QC versions, budgets retries under one deadline, never mutates the served snapshot, and reports successful call, matched coverage (`comparable | not_comparable`), and `unavailable` distinctly.
5. **+15pt Chart Acceptance Test (Mandatory Thu Evening & Fri 15:45):**
   - Anonymously pull pinned `linux/amd64` public GHCR image; run with `--read-only --tmpfs /tmp` under declared memory limit (`256Mi–512Mi`) and **NO LLM/DS2 keys**; restart container and re-test.
   - Verify BOTH at `/` AND behind a **stripped ingress prefix** (e.g. `/agrisense/`): `GET /healthz` 200 (after DuckDB init), `/mobile` & `/` load cleanly, audio plays, fresh Greek `POST /api/ask` works, `/api/ds2/dcat.jsonld` & `/api/ds2/clean.parquet` return 200, missing `/api/audio/nope.mp3` & `/api/nope` return real **404** (not `index.html`!), and `helm lint charts/agrisense-ds2` passes with 0 errors.
6. **4-Minute Video & Release Tie-Out (Playable Export 17:00, Verified Upload 17:30, Submit 18:00 EET):**
   - Confirm `dist/charts/release_manifest.json` ties together `(git_commit, bundle_hash, chart_version, image_digest)`.
   - Confirm all 4 cached MP3s match `media_manifest.json` (`final_spoken_text`, `caption_en`, `duration_s`, `sha256`).
   - Confirm exported MP4 is `< 4:00` (target `3:45`), Demo Clock announced in first 15s, Greek audio + burned-in EN captions crisp, and shared Drive/WeTransfer link plays cleanly in an incognito browser before **18:00 EET** (cutoff **17:30 CET / 18:30 EET**).
