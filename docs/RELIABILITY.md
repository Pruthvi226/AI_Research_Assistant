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
