# Single-node recovery and release checks

The API owns one bounded executor. Before returning 202 for an asynchronous PDF upload it writes a private job record under DATA_FOLDER/pdf-jobs using fsync and atomic rename. Use one instance per volume. On restart, the same UUID and owner follow the same saved file. A committed document is reused. A missing file or three interrupted starts produces a terminal failure. Terminal jobs are pruned at the configured retention count. Side effects before the document commit, including provider calls, can repeat. Lab tasks are outside this guarantee.

Mount the entire private data directory, including UPLOAD_FOLDER if overridden. Restrict access to the API account and encrypt volumes and backups. Never mount it as a public static directory. Run a cold backup with writes stopped, capture PostgreSQL plus files at the same point, and test restore in an isolated instance. An ephemeral disk cannot recover after replacement.

## Release drill

1. Check /api/system/readiness, including database, retrieval and storage. Gemini configuration alone does not prove a model call works.
2. With two synthetic accounts submit a PDF asynchronously. Keep the job ID. Verify a second account gets 404. Stop the staging container before completion and restart with the same volume.
3. Poll /api/jobs/{id} as the owner. Verify one document, an increment in checks.jobs.recovered and no duplicate history. Delete the document and verify the job is gone.
4. Ask a question supported by a specific page, check its evidence and test a question absent from the paper. Record model, latency and errors. Do not enable experimental retrieval without a held-out evaluation.
5. Drain jobs before rollback to the old image. Retain the journal and files. Do not run both images against one volume.
Run frontend tests with Node 22 and npm ci. Keep parse5 at 8.1.1 or above and verify npm audit before building.

## Monitoring and performance

Set a dedicated random METRICS_TOKEN of at least 32 characters in the server secret store. Restrict /internal/metrics to private monitoring traffic at the ingress. Configure Prometheus with an authorization credentials_file for that bearer token. The default without a token returns 404. Scrapes contain response classes, a latency histogram in seconds, concurrency and job counts only. Alert on increased 5xx rate, sustained rejections and failed jobs. The histogram covers complete requests including streamed responses.

Run scripts/staging_load.js with k6 and the disposable authenticated workspace variables documented in the script. The acceptance thresholds are less than 1% workload errors and under 500 ms p95 asynchronous upload acceptance. Record retrieval and answer quality separately. /ask now uses the same source filter as the RAG agent. A source marker must appear in both retrieved evidence and the actual model context. This checks references, not semantic entailment.
