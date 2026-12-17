# Scientia 5 Production Release

## Release State

- Public website: https://pruthvi226.github.io/AI_Research_Assistant/
- Live backend origin: https://scientia-research-api.onrender.com
- Deployment branch: `main`
- Research source branch: `upgrade/scientia-5-gpu-scientific-research`
- Source tip: `1b31df27dd22b9c6493f9c888e2deff53a8d44bf`
- Production merge: `50d928a601b3c583025a63792e2ade2f19159827`
- Last Render deployment verified in the authenticated dashboard: `84a332edd2cb9546edb50c8b5942a30d4eafab64` from `main` (Free service, Singapore).

The public Pages site and backend were independently reached on 17 December 2026. Pages returned HTTP 200; `/api/system/readiness` returned `ready: true`. This confirms a live demo, not durable production readiness.

## Live Verification (17 December 2026)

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

The current public profile is a disposable FastAPI/Render demo:

- One lightweight CPU web instance.
- Two concurrent API requests.
- One bounded in-process job worker.
- Lexical/BM25 retrieval as the default.
- Semantic embeddings and Transformer fallbacks disabled.
- SQLite only for local/demo use; hosted PostgreSQL requires `DATABASE_URL` and `DATABASE_REQUIRED=postgresql`.
- Render filesystem storage is ephemeral.
- No GPU checkpoints or training dependencies are installed in the API image.
- Current live Render readiness still reports SQLite and the default development secret. Do not treat the PostgreSQL Blueprint variables as proof that the live service uses PostgreSQL.

## Deployment

GitHub Pages deploys from `main` through `.github/workflows/pages.yml`. Set the repository variable `REACT_APP_API_URL` to the verified Render HTTPS origin. Keep API keys and database credentials only in Render secret settings.

GitHub Pages is live and the repository variable `REACT_APP_API_URL` is set to the verified backend origin. The authenticated Render dashboard confirms the service is on `main`, deployed at `84a332edd2cb9546edb50c8b5942a30d4eafab64`, and located in Singapore. Current readiness reports Gemini cloud mode, but also SQLite and the development-default `SECRET_KEY`. Do not upload confidential or irreplaceable documents.

The alternate Render workspace has a dedicated Free PostgreSQL database, `scientia-pg-free`, and the public-repository Blueprint is configured but not deployed. Enter its internal `DATABASE_URL` and `GEMINI_API_KEY` directly in Render; the Blueprint generates `SECRET_KEY`. The Docker command applies Alembic migrations before application startup. Existing SQLite records/files are not automatically migrated. Confirm readiness reports PostgreSQL with no development-secret warning before considering the gate passed. A Render Free database expires after 30 days and is not durable production storage.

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
