# Render demonstration deployment

Scientia uses the existing React static frontend and a separate Docker API. The Blueprint points to the FastAPI image in `backend/Dockerfile` on `upgrade/scientia-4-applied-science-prototype`. Uvicorn binds to Render's `PORT` with one worker. Readiness is checked at `/api/system/readiness`. The free profile permits two active requests and one workspace job worker. Neural models remain disabled by default. The separate Lab worker is available in local Compose and requires a separate authorized worker deployment for durable processing.

As checked 14 December 2026, Render lists 0.1 CPU and 512 MB of memory for its Free web service. Free services spin down after 15 minutes idle and use an ephemeral filesystem: uploads and local SQLite changes are lost on restart, redeploy, and spin-down. Free Postgres has 1 GB storage and expires 30 days after creation. Free web services cannot attach persistent disks. This profile is suitable only for disposable demo data and accounts. Paid persistent disks are single-instance and prevent zero-downtime deploys. See [Render free limits](https://render.com/docs/free), [compute plans](https://render.com/docs/compute-plans), and [persistent disk limits](https://render.com/docs/disks).
The loopback process measurement was approximately 155 MiB peak for lightweight requests. Hosted memory and latency remain unmeasured; the 512 MB constrained CI container does not replace a live service test.

## Dashboard setup

1. Select the pushed branch `upgrade/scientia-4-applied-science-prototype` and wait for the final source commit CI jobs, including CPU Compose and research-image verification.
2. Sign in to Render and select **New > Blueprint**. Connect `Pruthvi226/AI_Research_Assistant`, choose `upgrade/scientia-4-applied-science-prototype`, and select `render.yaml`. Review the proposed Free service and use an authorized demo workspace.
3. Set `GEMINI_API_KEY` only for an authorized provider. The application can serve lexical and other local features without it. Render generates `SECRET_KEY`. Set `CORS_ORIGINS` to the exact HTTPS origin of the React frontend. The tracked default is `https://pruthvi226.github.io`.
4. Apply the Blueprint when authorized to make the service public. Obtain its HTTPS URL and build the existing frontend with `REACT_APP_API_URL` set to that service origin. Publish through the authorized frontend workflow. Auto-deploy is off for the API.
5. Verify readiness, disposable registration and logout, PDF upload, BM25 retrieval, citation and artifact downloads, and cross-account isolation in the deployed browser. Check for clear disabled-feature messages. Record real startup, memory, error rates and response times before calling the deployment verified.

Use the Render events and service logs for failed startup, and verify the expected Blueprint branch, port binding, health route and origin. Missing provider credentials surface through the existing feature availability controls. For rollback use the last verified image or deploy in the Render dashboard and repeat readiness and authenticated smoke checks. A free service's previous data cannot be recovered through image rollback.

A private deployment requires an authorized host, persistent storage and recovery drills. Local Compose currently supports SQLite and persistent managed files. Hosted PostgreSQL, private object storage, identity-provider configuration, monitoring and restart recovery remain production gates. Avoid pointing production at the free SQLite demo configuration.

[Render Docker](https://render.com/docs/docker) · [Blueprint reference](https://render.com/docs/blueprint-spec) · [Loopback measurements](research/benchmarks/FLASK_VS_FASTAPI.md)

## PostgreSQL-backed profile

The [database migration guide](docs/upgrade/DATABASE_MIGRATION.md) describes the PostgreSQL and pgvector profile, connection limits and migration commands. For approved hosted database testing, set `DATABASE_URL` and `DATABASE_REQUIRED=postgresql` on the Docker web service and apply Alembic separately. Keep `VECTOR_BACKEND=bm25` unless testing the explicit pgvector endpoints. Managed PostgreSQL alone leaves PDFs and generated files on Render's ephemeral filesystem. Use the local persistent Compose overlay to test the full relational and file lifecycle, and provision approved durable binary storage before hosting confidential data.
