# Flask and FastAPI loopback benchmark

Both servers ran sequentially on the same Kaggle host, Python 3.13, one server process, new SQLite storage, CPU-only lexical defaults, and empty provider credentials. Flask used Waitress with four threads. FastAPI used one Uvicorn worker and four admitted requests. Each warm row sent 150 independent HTTP requests with the stated client concurrency. The readiness probe polls at 20 ms intervals. Cold latency is the first measured operation after readiness and account setup. RSS is process memory from Linux /proc. Peak is the cumulative process high-water mark. CPU usage is server CPU time over wall time, where 100% corresponds to one core.

| Server | Startup to readiness | Idle RSS |
| --- | ---: | ---: |
| Flask | 587.3 ms | 85.6 MiB |
| FastAPI | 1114.9 ms | 106.3 MiB |

| Server | Operation | Concurrency | Cold ms | p50 ms | p95 ms | p99 ms | Req/s | Errors | Timeouts | Peak MiB | CPU % |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Flask | `/api/system/readiness` | 1 | 1.99 | 1.65 | 2.46 | 6.07 | 522.0 | 0 | 0 | 117.5 | 73.1 |
| Flask | `/api/system/readiness` | 4 | 1.99 | 7.3 | 12.06 | 14.22 | 509.4 | 0 | 0 | 117.5 | 112.1 |
| Flask | `/api/documents` | 1 | 3.33 | 2.02 | 3.07 | 7.24 | 438.8 | 0 | 0 | 117.5 | 79.0 |
| Flask | `/api/documents` | 4 | 3.33 | 6.78 | 9.67 | 11.81 | 512.7 | 0 | 0 | 119.7 | 188.0 |
| FastAPI | `/api/system/readiness` | 1 | 2.57 | 2.72 | 3.87 | 5.74 | 342.1 | 0 | 0 | 138.0 | 77.5 |
| FastAPI | `/api/system/readiness` | 4 | 2.57 | 11.51 | 18.05 | 23.67 | 320.3 | 0 | 0 | 138.0 | 106.8 |
| FastAPI | `/api/documents` | 1 | 3.09 | 2.59 | 2.92 | 3.57 | 368.4 | 0 | 0 | 138.8 | 88.4 |
| FastAPI | `/api/documents` | 4 | 3.09 | 8.52 | 11.63 | 19.66 | 425.7 | 0 | 0 | 155.3 | 173.1 |

FastAPI started slower, consumed more memory, and served fewer requests per second on these two workloads. Readiness was probed before timing, so its cold row represents the first separately timed request. Results include network and application costs and come from one run per server. The FastAPI peak was about 155 MiB under this workload. Render's 512 MB and 0.1 CPU limits require separate container and hosted measurements. PDF ingestion, BM25 quality, provider latency, streaming time to first event, and GPU utilization have no measurements in this comparison. Regression tests exercise keyless document retrieval and citation grounding.

[Render compute limits](https://render.com/docs/compute-plans)

## Authenticated k6 workflow

The same hosts also ran k6 2.4.0 against both servers. Each run imported, froze and indexed the same three authored records with the separate Lab worker. The probe ran lexical retrieval, extractive QA, async PDF upload, job polling and deletion. The cold run made one lifecycle iteration with one client. Warm ran 25 lifecycle iterations with two clients. Both servers returned the same top record, `lexical`. These measurements include polling and application work. The one-second polling interval limits workflow throughput.

| Server | Phase | HTTP requests | p50 ms | p95 ms | p99 ms | Req/s | HTTP failures | Workload failures | Peak API RSS MiB | API CPU % | Median upload completion ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Flask | Cold | 6 | 7.59 | 12.41 | 12.58 | 5.72 | 0 | 0 | 142.8 | 23.8 | 1019 |
| FastAPI | Cold | 6 | 7.64 | 14.76 | 14.77 | 5.68 | 0 | 0 | 160.2 | 23.5 | 1024 |
| Flask | Warm | 150 | 6.32 | 28.77 | 93.82 | 11.03 | 0 | 0 | 205.2 | 46.5 | 1016 |
| FastAPI | Warm | 150 | 5.97 | 23.95 | 66.90 | 11.00 | 0 | 0 | 233.7 | 41.2 | 1015 |

The warm workflow had comparable throughput and upload timing. The observed FastAPI latency tails were lower and its API process used more memory. There were zero timeouts. Experimental-model fallback frequency is inapplicable because both servers used the default lexical mode. The peak is the API process high-water mark and excludes the separate worker and client. The higher warm-workload peak of about 234 MiB needs verification at the documented container CPU and RAM limits.

To reproduce the lightweight comparison, run `python scripts/benchmark_api_servers.py <flask-checkout> <fastapi-checkout>` from a Linux environment that can load both revisions. Use `scripts/staging_load.js` for the authenticated workflow. The script accepts an explicitly enabled local origin at `http://127.0.0.1:<port>` through `SCIENTIA_ALLOW_LOCAL_HTTP=1`. Provide an isolated account token, the authored frozen corpus version and PDF fixture, and select `cold` or `warm`.
