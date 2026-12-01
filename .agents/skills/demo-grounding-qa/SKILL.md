---
name: demo-grounding-qa
description: Pre-demo verification checklist ensuring runtime agent responses are numerically grounded in DuckDB, cite live DS2 dataset IDs, respond under 3 seconds, and gracefully survive sandbox outages.
---

# Demo Grounding & QA Skill

## Mandatory Pre-Demo Checks
Run before Integration Merge #2 and again at Feature Freeze (17:00 EET):

1. **Numeric Grounding Check:**
   - Run `evals/run_grounding_eval.py` against 8–10 realistic farmer & jury prompts (both English and Greek).
   - Verify every number mentioned by the agent matches a tool output from `data/agri.duckdb` within rounding tolerance (`±0.1`).
2. **DS2 Provenance Check:**
   - Confirm every agent response includes or links to exact DS2 `dataset_id`, data freshness timestamp, and sensor trust score (`DINS` scorecard).
3. **Sensor Fault Honesty Check:**
   - Verify that when asked about a plot with a flatlined/gappy sensor, the agent explicitly warns the user rather than guessing or silently interpolating over outages.
4. **Latency & Token Budget Check:**
   - Median end-to-end response time `< 3.0s` (streaming first token `< 1.0s`).
   - Prompt input tokens per turn `< 4,000` tokens.
5. **Fallback Resilience Test:**
   - Simulate DS2 sandbox timeout / HTTP 502 and confirm the app smoothly switches to `cached_snapshot` mode with a clear honest status badge (no crash, no blank screen).
6. **1080p Demo Viewport Check:**
   - Verify no horizontal scrollbars, no raw JSON overflow, crisp contrast for screen-sharing during the 4-minute live demo.
