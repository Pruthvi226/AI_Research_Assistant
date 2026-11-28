# Experimental authenticated retrieval

Set `LAB_LIVE_INFERENCE=1`, `LAB_MODEL_REGISTRY`, `LAB_LIVE_MODEL_ID` and `LAB_LIVE_MODEL_VERSION` in an isolated staging API. The default is disabled. The experimental control in Corpus Studio calls `POST /api/v2/lab/retrieve/experimental` on the selected owned frozen and indexed corpus. Standard retrieval and QA continue to use the lexical baseline.

The operator-selected CPU/GPU artifact is checksum-checked and loaded on its first request. At most one dense request runs per process, with no dense queue, a 128-record limit, 2,000-character query limit, 128-token model length and a 15-second wait. The worker slot stays occupied until work is finished, even after a timeout. Busy, timed-out, unavailable and oversized candidates fall back to lexical hits. The response includes evidence IDs, text, source metadata and selected version or fallback reason. Restricted corpus IDs are rejected before candidate work. The preview is single-process and encodes documents per request.

Revert by setting `LAB_LIVE_INFERENCE=0` or selecting the previous verified registry version and restarting the staging API. Configure a new version identity whenever artifact bytes or deployment settings change. Run the verification against a local registry with two immutable entries pointing at the verified checkpoint and distinct CPU/GPU profiles. Use the same interpreter with the application and research dependencies available.

```sh
python scripts/verify_live_inference.py registry.json output.json --cpu minilm-cpu/step2 --gpu minilm-gpu/step2
python scripts/upgrade_baseline.py verify
```

The [measured smoke](../../research/reports/m4-live-inference-smoke.json) ran actual authenticated Flask HTTP with two authored documents. It verified CPU and GPU ranking, version re-selection, concurrent requests, unavailable-artifact fallback and cross-account access denial. The browser control is experimental. Hosted deployment, representative load, and production promotion are separate gates.

Chromium verified the experimental control and rendered real GPU evidence. During the initial cold browser run the 15-second deadline returned lexical hits. The worker finished loading and the next browser run returned dense hits. Run the opt-in scenario with `E2E_LAB=true E2E_LAB_LIVE_INFERENCE=true npm run test:e2e -- e2e/lab.spec.js -g 'real corpus import'` against the documented staging API configured with the fixture's GPU model.
