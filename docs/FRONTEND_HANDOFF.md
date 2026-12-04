# AgriSense DS2 frontend handoff

## Branch and integration

`git pull --ff-only` confirmed that `feat/backend-api` was current with its upstream before these fixes. This work builds on `6d74f34` and incorporates the frontend edits already in the checkout. The pull also advanced `origin/main` to `e30cd71`, which includes the newer snapshot and the original verification restoration in `731f47a`.

Land these changes against current `main` for the demo. The browser checks served the snapshot from `e30cd71` with the frontend and API in this checkout. The older `feat/backend-api` snapshot can still load. The newer snapshot supplies the shared-probe facts, irrigation provenance and seeded regression result.

## GitHub issues

- **#9** restores Verify Live, provenance and method citations, and adds probe history, shared-probe evidence and per-variable scorecards. The raw chart opens when quality checks excluded all readings. The field advice stays on the cleaned verdict until a viewer explicitly switches the desktop lens. Both routes use the selected language and describe the feed as AgroNIT, Greece. [Frontend evidence audit](https://github.com/marioscodes/ds2-greece-agri-agent/issues/9)
- **#11** replaces the parcel menu with an urgency-ranked farm overview. The verdict cards distinguish sensor checks, watering and no action. The irrigation card cites the configured dose and Athens time, and unavailable KPIs explain what is missing. Recorded clips play from the verdict card, and parcels without recordings have a transcript. The desktop layout fits the phone, chart, callout and fact chips in the viewport. The Ask shortcuts follow the selected verdict and language. [Frontend redesign](https://github.com/marioscodes/ds2-greece-agri-agent/issues/11)
- **#3** prevents an unknown parcel code or crop from silently falling back to the currently open parcel. Selecting a clarification option keeps the original operation and dose. Greek questions about which field needs watering first now return the farm ranking. [Ask parcel clarification](https://github.com/marioscodes/ds2-greece-agri-agent/issues/3)

## Run and verify

Build and start the app from the repository root in PowerShell after installing the Python and frontend dependencies.

```powershell
npm.cmd --prefix frontend run build
$env:DATA_SOURCE = 'snapshot'
uv run uvicorn services.agent_api.app:app --host 127.0.0.1 --port 8000
```

Open `/` for the recording layout or `/mobile` for the field view. The optional `parcel` and `lang` query parameters set the opening field and language. With the latest snapshot, O11.1 shows the shared-probe history, Z1.1 shows the watering plan, and D3.1 shows the quiet no-water verdict. Under **Why this verdict**, open **DS2 verification** to compare against the saved window. A successful request shows the `DS2-LIVE` badge, the endpoint, the window and the server's comparison message. The saved provenance is visible before a live check.

- The production frontend build, generated contract check and 72 Ask and contract tests passed.
- Chrome checks covered all four parcels at 390 × 844 and 1440 × 900 in English and Greek, plus the hero at 320 × 740 and 1920 × 1080. The checks exercised relative URLs under `/agrisense`, audio playback, keyboard parcel selection, Ask clarification and the raw/cleaned chart. The local verification endpoint returned `unavailable`. A mocked success verified the live badge and result details.
- The full Windows suite reported 175 passes and 12 failures. Untouched `6d74f34` reproduced the same five preprocessing date-format errors from `%-d` and seven direct shell-script launch errors (`WinError 193`). Windows needed `tzdata` in the local virtual environment for the suite to collect. The generated contract check passed with `PYTHONUTF8=1`.

The contract-dependent irrigation markers and translated server capability reasons are deferred, as described in #9. The frontend keeps the existing system font stack. GitHub issues remain open for review.
