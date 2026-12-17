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

## Startup warm-up and readiness

Set `LAB_LIVE_STARTUP_WARMUP=1` in the experimental single-process API to schedule artifact verification, model initialization and a fixed nonprivate embedding probe during startup. Initialize after any process fork. The existing system readiness endpoint still reports base service readiness. Authenticated `GET /api/v2/lab/models/readiness` reports `cold`, `warming`, `ready`, `unavailable` or `disabled`. Model readiness returns 503 until the selected artifact passes verification and produces a finite probe embedding. A cold process can serve the lexical path while the model warms. No second load is started while the slot is held.

`LAB_LIVE_TIMEOUT_SECONDS` accepts 0.1 through 15 seconds for request wait time. Invalid values use 15 seconds. When the startup warm-up already holds the slot, the route returns immediate lexical fallback. This moves initialization off the first request path. Model initialization itself can still take several seconds. The benchmark groups tokenizer setup, model deserialization and device transfer because the loader does these inside one library call.

```sh
python scripts/verify_live_inference.py registry.json output.json \
  --cpu minilm-cpu/step2 --gpu minilm-gpu/step2 --warmup --records 80 --load-requests 100
```

The harness runs on loopback with temporary databases and authored long research records. It raises only the isolated process rate limit to separate concurrency behavior from HTTP throttling. Production configuration is unchanged. Report mixed request latency with the measured dense/lexical counts. A fast fallback is not a fast dense response.

The neural route caches one document embedding matrix in memory. The key includes the authenticated owner, immutable corpus version and verified record checksum. An owner, corpus or model change replaces that cache. The first dense request for a corpus still encodes its documents. Lexical fallback does not read the neural cache.

### Measured local workload

All three runs used the same 80 authored records and the recovered CPU/GPU artifacts in fresh processes. On-demand GPU took **11.72 s** for its first HTTP response. With background warm-up and cache enabled, the first request returned lexical evidence in **19.5 ms**, model readiness was observed at **12.42 s** after startup, and the first dense request after readiness took **271 ms**. Dedicated warm GPU medians were **151 ms** without the corpus cache and **21 ms** with it. Dedicated warm CPU medians were **2.50 s** and **31 ms**, respectively, after corpus priming. Single-run phase timings group library initialization and are not a cross-host guarantee.

| Concurrent callers | Requests | p50 / p95 / p99 ms | Requests/s | Lexical fallbacks | HTTP errors / timeouts |
| --- | ---: | --- | ---: | ---: | ---: |
| 1 | 100 | 20.6 / 22.3 / 23.9 | 47.7 | 0 | 0 / 0 |
| 4 | 100 | 85.5 / 183.7 / 215.0 | 38.7 | 78 | 0 / 0 |
| 8 | 100 | 189.9 / 456.1 / 493.7 | 36.5 | 91 | 0 / 0 |

Concurrency 4 and 8 serve mixed dense and lexical responses. The high fallback fraction and worsened mixed p95 compared with warm-up alone leave a clear capacity limit. The experiment did not measure GPU saturation, representative service throughput, or public network latency. [On-demand control](../../research/reports/m4-startup-on-demand.json) · [Warm-up-only control](../../research/reports/m4-startup-warmup-uncached.json) · [Cached workload](../../research/reports/m4-startup-warmup-load.json)
