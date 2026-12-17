# Render demonstration deployment

Scientia uses the existing React static frontend and a separate Docker API. The Render Blueprint on `main` builds the FastAPI image from `backend/Dockerfile`; Uvicorn binds to Render's assigned `PORT` with one worker. `/api/system/readiness` is the health check. The free profile keeps BM25 retrieval as the production default and disables semantic embeddings, transformer fallbacks, and live neural inference.

## Verified live state — 17 December 2026

- **Website:** [GitHub Pages](https://pruthvi226.github.io/AI_Research_Assistant/) returned HTTP 200. Its deployed JavaScript bundle contains the verified backend origin.
- **Backend:** [Render API](https://scientia-research-api-e23l.onrender.com), service `srv-dchu0jugekts73bo0jog`, [service dashboard](https://dashboard.render.com/web/srv-dchu0jugekts73bo0jog).
- **Deployment:** commit `c04ba132adeb98eec5bbd6ab240b3a47be82c408`, deployment `dep-dchu9e3tqb8s73dmjgbg`, live on the Free plan.
- **Readiness:** HTTP 200, `ready: true`, database engine `postgresql`, database check 9.52 ms, LLM mode `cloud`, retrieval mode `hybrid_bm25`. The Pages-origin CORS preflight returned HTTP 200 and allowed `https://pruthvi226.github.io`.
- **GitHub Actions:** [CI run 50065010844](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50065010844) and [Pages run 50067996866](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50067996866) passed. The Pages workflow runs frontend lint, tests, and production build.
- **API response time:** Five client-observed readiness requests ranged from 280.9 to 686.5 ms (median 316.1 ms). This includes network and hosting time and is not an application-only percentile. The readiness database check reported 9.52 ms.
- **Memory:** Hosted memory consumption was not measurable from the available Render dashboard view. Render documents the Free web instance as 0.1 CPU and 512 MB; do not treat that limit as a measured application footprint.

## Database and file retention

The API connects to the `scientia-research` Neon Free PostgreSQL project in Oregon. The deployed service requires PostgreSQL, and readiness verifies the migrated schema. No paid service was activated. PostgreSQL persistence across a backend restart has not been independently tested.

Render Free has an ephemeral filesystem and may spin down after inactivity. PDFs, generated reports, and other local files are not durable and may be lost after a restart, redeploy, or spin-down. No object-storage adapter or bucket is configured. The frontend labels this profile as a disposable demo; do not store confidential or irreplaceable files. Database connectivity alone does not provide durable file storage.

## Runtime configuration

`render.yaml` sets `DATABASE_REQUIRED=postgresql`, `VECTOR_BACKEND=bm25`, and `RUN_DB_MIGRATIONS=true`. The Docker command is the simple `python start.py`; `backend/start.py` runs Alembic as a checked subprocess before launching Uvicorn. PostgreSQL statement timeouts are applied transaction-locally to support Neon transaction pooling. Migration errors prevent the API from starting.

Keep `DATABASE_URL`, `GEMINI_API_KEY`, and `SECRET_KEY` in Render's environment settings only. The Pages repository variable `REACT_APP_API_URL` is set to `https://scientia-research-api-e23l.onrender.com`; do not put credentials in the repository or chat.

## Verification still required

The public website, backend readiness, database connection, CORS, and Pages bundle origin were verified. Authenticated registration/login, PDF upload and processing, summaries, research Q&A, citations, downloads, workspace operations, account isolation, and logout were not re-tested against this new backend after the cutover. The browser was at sign-in after the old session token was rejected, and live workflow testing was stopped before creating new test data. CI integration tests do not substitute for those production browser checks.

Database recovery after a Render restart and durable file retention remain unverified. Hosted memory measurement and an object-storage configuration are also outstanding. Until these are tested, treat Scientia as a disposable research demo rather than a production data store.

For rollback, use the Render dashboard and then repeat readiness and browser checks. Free filesystem data cannot be recovered through image rollback.

[Render Docker](https://render.com/docs/docker) · [Blueprint reference](https://render.com/docs/blueprint-spec) · [Neon pricing](https://neon.com/pricing) · [Loopback measurements](research/benchmarks/FLASK_VS_FASTAPI.md)
