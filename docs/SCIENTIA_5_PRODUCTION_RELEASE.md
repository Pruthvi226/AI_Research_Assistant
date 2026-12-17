# Scientia 5 Production Release

## Current Deployment Update — 17 December 2026

- Public site: https://pruthvi226.github.io/AI_Research_Assistant/
- Backend: https://scientia-research-api-e23l.onrender.com
- Render live deployment: `c04ba132adeb98eec5bbd6ab240b3a47be82c408` (`dep-dchu9e3tqb8s73dmjgbg`, Free plan).
- GitHub Actions passed: [CI](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50065010844) and [Pages](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50067996866).
- Pages serves the new Render API origin. Readiness reports PostgreSQL, Gemini cloud mode, and `hybrid_bm25`; the Pages CORS preflight succeeded.
- The database is Neon Free in Oregon. PostgreSQL restart recovery has not been verified. Uploaded PDFs and generated artifacts remain on Render's ephemeral filesystem; no object storage is configured.
- The public site and service readiness were verified, but authenticated production workflows were not re-tested after the cutover. Hosted memory usage was not measured. See [Render deployment evidence](../RENDER_DEPLOYMENT.md) for measurements and remaining gates.

## Release Lineage

- Deployment branch: `main`
- Research source branch: `upgrade/scientia-5-gpu-scientific-research`
- Source tip: `1b31df27dd22b9c6493f9c888e2deff53a8d44bf`
- Production merge: `50d928a601b3c583025a63792e2ade2f19159827`

The current live deployment is recorded in the update at the top of this document. The following verification is historical evidence from the earlier SQLite demo and is not a claim about the current PostgreSQL cutover.

## Historical SQLite Demo Verification (17 December 2026; Before PostgreSQL Cutover)

- CI and Pages deployment passed: [main CI](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50003936690) and [Pages workflow](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50003936756).
- Live readiness reported SQLite, `hybrid_bm25`, no active index, Gemini cloud mode, one worker and five in-flight jobs. It warned that `SECRET_KEY` is the development default.
- Crossref search returned live publication metadata. Browser registration, sign-in and logout were exercised with disposable accounts.
- A public repository PDF was uploaded and processed. A document question returned a response with five supporting sources and a page/chunk citation. The briefing PDF endpoint returned HTTP 200 and `application/pdf`.
- A separate account's library showed zero documents after another account uploaded a paper. CORS preflight allowed the Pages origin and did not grant `https://evil.example`.
- Twelve live readiness probes: client-observed median 309 ms, p95 858 ms, max 858 ms. These include network and hosting latency; they are not application-only latency percentiles.
- Hosted memory was not observable. The local Docker smoke container used about 68 MiB of a 512 MiB limit; this is not a hosted measurement.
- The authenticated Render dashboard shows the existing service on `main` at the commit above. Its live readiness confirms SQLite and warns that the development-default secret is active. A separate Free PostgreSQL database has been provisioned in another Render workspace; its backend deployment and frontend cutover are pending.

These checks do not establish PostgreSQL persistence, restart recovery, durable file storage, a full comparison workflow, or production secret hygiene.

## Hosting Profile

The current public profile is a disposable FastAPI/Render demo connected to Neon Free PostgreSQL:

- One lightweight CPU web instance, two concurrent API requests, and one bounded in-process job worker.
- BM25 retrieval remains the production default; semantic embeddings and transformer fallbacks are disabled.
- `DATABASE_REQUIRED=postgresql`; startup applies Alembic migrations before serving requests.
- Render filesystem storage is ephemeral. PDFs and generated files are not durable.
- No GPU checkpoints or training dependencies are loaded into the free API instance.
- PostgreSQL connectivity is verified, but restart recovery, durable file storage, hosted memory usage, and authenticated post-cutover workflows remain unverified. Do not upload confidential or irreplaceable documents.

## Deployment

GitHub Pages deploys from `main` through `.github/workflows/pages.yml`. The repository variable `REACT_APP_API_URL` is set to `https://scientia-research-api-e23l.onrender.com`. The Render Blueprint uses `python start.py`; when `RUN_DB_MIGRATIONS=true`, startup runs Alembic before Uvicorn. Keep API keys and database credentials only in Render secret settings.

## Object Storage Assessment

[Cloudflare R2 Standard](https://developers.cloudflare.com/r2/pricing/) is a candidate free-tier object store: the published allowance includes 10 GB-month storage, 1 million Class A requests and 10 million Class B requests monthly, with no egress fees. Use beyond included quotas can incur charges. [R2 supports an S3-compatible API](https://developers.cloudflare.com/r2/api/s3/).

The backend currently writes uploaded PDFs and generated files to local paths; no S3/R2 adapter or S3 client dependency is present. No bucket or access keys are configured. R2 is therefore an option to evaluate, not active durable storage; creating an empty bucket would not make application files persistent. Integration would require a private bucket, least-privilege credentials held in Render secrets, owner-scoped object keys, bounded upload/download access, lifecycle/deletion handling and restart-persistence tests. Until then, the current ephemeral-file warning must remain.

## Validation

Run:

```powershell
python -m pytest -q backend/tests
Set-Location frontend
npm ci
npm run lint
npm test
npm run build
Set-Location ..
docker compose config --quiet
docker build -t scientia-api:release backend
```

Post-deployment verify `GET /api/system/readiness`, registration/login, PDF upload, retrieval, citation response generation, logout, and cross-account document isolation.

## Rollback

Restore the previously verified commit on `main`, or redeploy the verified Render image/commit in the Render dashboard. Re-run readiness and authenticated browser smoke tests. Data rollback is not possible for ephemeral files or demo SQLite data lost during restarts.
