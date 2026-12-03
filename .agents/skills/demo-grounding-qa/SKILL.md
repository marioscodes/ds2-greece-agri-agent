---
name: demo-grounding-qa
description: Pre-submission verification checklist covering held-out event-level fault regression, clean-data false-event rate, 20-item diverse EN/EL Q&A, live DS2 QC diff, zero-key IDT container smoke test, Helm chart lint, and 4-minute video quality checks.
---

# Demo Grounding, Container Deploy & Video QA Skill (v3)

## Mandatory Verification Gates (Run Thu Evening on Fixtures, Fri at 15:15 Before Code Freeze)

1. **Held-Out Fault Regression & Clean-Data False-Event Rate (No Circular P/R):**
   - Freeze QC thresholds at a commit SHA *before* holdout; match events **one-to-one by `(sensor, type, overlap)`** on a held-out synthetic seed (varying magnitudes/durations + irrigation-lookalike hard negatives) and report **precision/recall with raw counts**.
   - On real Friday data, report **independently adjudicated false events per observed clean probe-day**.
2. **20-Item Diverse Multi-Question Q&A & Live Tool-Planner Grounding Check (20 pts Rubric + +10 IDT Bonus):**
   - Run `evals/run_grounding_eval.py` across **20+ diverse unseen queries** (EN + EL: farm overview, specific parcel by ID/name/crop, faulty sensor explanation, arbitrary `0–100 mm` irrigation simulation, parcel comparison, missing-data parcel, nonexistent parcel, and off-topic refusal) in **BOTH** `llm` mode AND `deterministic_fallback` (zero LLM API key!) mode.
   - Assert: every numeric value in `ActionCard` and `POST /api/ask` traces to a `GroundedFact` (`fact_ids[]`), max 1 allowlisted tool call, zero invented numbers, off-topic prompt cleanly refused, `POST /api/ask` latency `< 3.0s`.
3. **3 Honest Attribution Badges Check:**
   - Verify UI uses strictly **`DS2-LIVE`** (shown only after a successful live call, naming exact endpoint & component), **`DS2-PATTERN`** (local companion), and **`METHOD-REF`** (max 2 citations visible). Never overload `ALIGNED`.
4. **Live DS2 QC Diff & Fallback Resilience:**
   - Verify `POST /api/ds2/verify-live` diffs matching keys and UTC windows with equal warm-up and QC versions, and reports unmatched coverage separately (`comparable | not_comparable | unavailable`).
   - Simulate DS2 timeout / HTTP 502 / 401 and confirm circuit breaker + `DATA_SOURCE=fixtures|snapshot|live` fallback works cleanly with zero crash.
5. **+15pt DS2 Marketplace Helm & IDT Container Smoke Test (Mandatory!):**
   - Run `docker run --rm --read-only --tmpfs /tmp -p 8000:8000 <ghcr-image>` with **NO LLM API keys set**.
   - Verify: `GET /healthz` returns HTTP 200, `/` and `/mobile` render with zero console errors, `GET /api/parcels` + `POST /api/ask` (deterministic fallback) + `/api/audio/*` + `/api/ds2/dcat.jsonld` all return HTTP 200, and `helm lint charts/agrisense-ds2` passes with 0 errors.
6. **4-Minute Video & Audio Quality Gate (Fri 17:30 EET):**
   - Confirm all 4 cached MP3s match `media_manifest.json` checksums and decode cleanly.
   - Confirm exported MP4 is strictly `< 4:00` (target `3:45`), 1080p readable, Demo Clock date announced in first 15s, Greek audio clearly audible with **burned-in EN subtitles**, and Google Drive / WeTransfer link plays cleanly in an incognito browser before **18:30 EET (17:30 CET)**.
