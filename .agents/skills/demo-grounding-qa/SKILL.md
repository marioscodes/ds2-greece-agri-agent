---
name: demo-grounding-qa
description: Pre-demo verification checklist covering held-out event-level fault regression, clean-data false-flag rate, 10-item golden Q&A, live DS2 QC diff, live 3-tool Ask planner, Linux call-platform audio + EN captions, and 3:30 rehearsal.
---

# Demo Grounding & QA Skill (v2 — Red-Team Hardened)

## Mandatory Verification Gates (Run Wed/Thu on Mock, Fri at 15:00, 16:30, 18:15)

1. **Held-Out Fault Regression & Clean-Data False-Event Rate (No Circular P/R):**
   - Freeze QC thresholds at a commit SHA *before* holdout; match events **one-to-one by `(sensor, type, overlap)`** on a held-out synthetic seed (varying magnitudes/durations + irrigation-lookalike hard negatives) and report **precision/recall with raw counts**.
   - On real Friday data, report **independently adjudicated false events per observed clean probe-day**.
2. **10-Item Golden Q&A & Live Tool-Planner Grounding Check:**
   - Run `evals/run_grounding_eval.py` across 10 realistic queries (EN/EL + 1 off-topic refusal check).
   - Assert: every numeric value in `ActionCard` and `POST /api/ask` traces to a `GroundedFact` (`fact_ids[]`), max 1 allowlisted tool call, zero invented numbers, off-topic prompt cleanly refused, `POST /api/ask` latency `< 3.0s`.
3. **3 Honest Attribution Badges Check:**
   - Verify UI uses strictly **`DS2-LIVE`** (shown only after a successful live call, naming exact endpoint & component), **`DS2-PATTERN`** (local companion), and **`METHOD-REF`** (max 2 citations visible). Never overload `ALIGNED`.
4. **Live DS2 QC Diff & Fallback Resilience:**
   - Verify `POST /api/ds2/verify-live` diffs matching keys and UTC windows with equal warm-up and QC versions, and reports unmatched coverage separately (`comparable | not_comparable | unavailable`).
   - Simulate DS2 timeout / HTTP 502 / 401 and confirm circuit breaker + `DATA_SOURCE=fixtures|snapshot|live` fallback works cleanly with zero crash.
5. **Audio, Captions & 720p Call-Platform Check (Test Wednesday!):**
   - Promote ONLY when localized copy, EN captions, and decoded MP3 checksums all match `media_manifest.json` (HTTP 200, valid duration).
   - Confirm **live EN captions + animated waveform** drive off playback time and EN transcript stays visible if playback fails.
   - Test actual audio playback + legibility (`>=18px` body text) with teammate on the real call platform (Zoom/Meet/Teams on Fedora/PipeWire).
6. **December 4 Seasonality & Backup Video Check:**
   - Confirm **Demo Clock** date pill is visible and announced in the first 10 seconds if historical summer data.
   - Confirm progressive backup videos exist and play back cleanly (`v0` Thu 18:00, `v1` Fri 15:30, final Fri 18:00).
