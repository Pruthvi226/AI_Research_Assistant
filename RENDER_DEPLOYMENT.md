# Render demonstration deployment

Scientia uses the existing React static frontend and a separate Docker API. The Blueprint points to the FastAPI image in `backend/Dockerfile` on `continuation/scientia-level-b-c`. Uvicorn binds to Render's `PORT` with one worker. Readiness is checked at `/api/system/readiness`. The free profile permits two active requests and one workspace job worker. Neural models remain disabled by default. The separate Lab worker is available in local Compose and requires a separate authorized worker deployment for durable processing.

Render lists 0.1 CPU and 512 MB of memory for its free web service. It spins idle services down and provides an ephemeral filesystem. Accounts, sessions, documents and artifacts can be lost on restart. Use disposable accounts and public or sample documents in this profile. The loopback process measurement was approximately 155 MiB peak for lightweight requests. Container and free-instance memory verification remain open. [Render free limitations](https://render.com/docs/free) · [Compute plans](https://render.com/docs/compute-plans)

## Dashboard setup

1. Push the continuation branch and wait for its CI jobs, including the CPU Compose build and smoke checks.
2. Sign in to Render and select **New > Blueprint**. Connect `Pruthvi226/AI_Research_Assistant`, choose `continuation/scientia-level-b-c`, and select `render.yaml`. Review the proposed Free service and use an authorized demo workspace.
3. Set `GEMINI_API_KEY` only for an authorized provider. The application can serve lexical and other local features without it. Render generates `SECRET_KEY`. Set `CORS_ORIGINS` to the exact HTTPS origin of the React frontend. The tracked default is `https://pruthvi226.github.io`.
4. Apply the Blueprint when authorized to make the service public. Obtain its HTTPS URL and build the existing frontend with `REACT_APP_API_URL` set to that service origin. Publish through the authorized frontend workflow. Auto-deploy is off for the API.
5. Verify readiness, disposable registration and logout, PDF upload, BM25 retrieval, citation and artifact downloads, and cross-account isolation in the deployed browser. Check for clear disabled-feature messages. Record real startup, memory, error rates and response times before calling the deployment verified.

Use the Render events and service logs for failed startup, and verify the expected Blueprint branch, port binding, health route and origin. Missing provider credentials surface through the existing feature availability controls. For rollback use the last verified image or deploy in the Render dashboard and repeat readiness and authenticated smoke checks. A free service's previous data cannot be recovered through image rollback.

A private deployment requires an authorized host, persistent storage and recovery drills. Local Compose currently supports SQLite and persistent managed files. Hosted PostgreSQL, private object storage, identity-provider configuration, monitoring and restart recovery remain production gates. Avoid pointing production at the free SQLite demo configuration.

[Render Docker](https://render.com/docs/docker) · [Blueprint reference](https://render.com/docs/blueprint-spec) · [Loopback measurements](research/benchmarks/FLASK_VS_FASTAPI.md)

## PostgreSQL-backed profile

The [database migration guide](docs/upgrade/DATABASE_MIGRATION.md) describes the PostgreSQL and pgvector profile, connection limits and migration commands. For approved hosted database testing, set `DATABASE_URL` and `DATABASE_REQUIRED=postgresql` on the Docker web service and apply Alembic separately. Keep `VECTOR_BACKEND=bm25` unless testing the explicit pgvector endpoints. Managed PostgreSQL alone leaves PDFs and generated files on Render's ephemeral filesystem. Use the local persistent Compose overlay to test the full relational and file lifecycle, and provision approved durable binary storage before hosting confidential data.
