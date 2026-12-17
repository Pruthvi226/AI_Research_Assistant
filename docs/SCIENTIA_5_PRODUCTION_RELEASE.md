# Scientia 5 Production Release

## Release State

- Public website: https://pruthvi226.github.io/AI_Research_Assistant/
- Live backend origin: https://scientia-research-api.onrender.com
- Deployment branch: `main`
- Research source branch: `upgrade/scientia-5-gpu-scientific-research`
- Source tip: `1b31df27dd22b9c6493f9c888e2deff53a8d44bf`
- Production merge: `50d928a601b3c583025a63792e2ade2f19159827`

The public Pages site and backend were independently reached on 17 December 2026. Pages returned HTTP 200; `/api/system/readiness` returned `ready: true`. This confirms a live demo, not durable production readiness.

## Live Verification (17 December 2026)

- CI and Pages deployment passed: [main CI](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50003936690) and [Pages workflow](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/50003936756).
- Live readiness reported SQLite, `hybrid_bm25`, no active index, Gemini cloud mode, one worker and five in-flight jobs. It warned that `SECRET_KEY` is the development default.
- Crossref search returned live publication metadata. Browser registration, sign-in and logout were exercised with disposable accounts.
- A public repository PDF was uploaded and processed. A document question returned a response with five supporting sources and a page/chunk citation. The briefing PDF endpoint returned HTTP 200 and `application/pdf`.
- A separate account's library showed zero documents after another account uploaded a paper. CORS preflight allowed the Pages origin and did not grant `https://evil.example`.
- Twelve live readiness probes: client-observed median 309 ms, p95 858 ms, max 858 ms. These include network and hosting latency; they are not application-only latency percentiles.
- Hosted memory was not observable. The local Docker smoke container used about 68 MiB of a 512 MiB limit; this is not a hosted measurement.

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

GitHub Pages is live and the repository variable `REACT_APP_API_URL` is set to the verified backend origin. The Render dashboard is not authenticated in this session, so the existing service has not been reconfigured. Current readiness reports Gemini cloud mode, but also SQLite and the development-default `SECRET_KEY`. Do not upload confidential or irreplaceable documents.

To finish the hosted database and secret setup, sign in at the [Render service dashboard](https://dashboard.render.com/web/srv-dbb69tgm7kps73c96rq0). Verify the service deploys `main`, set a fresh strong `SECRET_KEY` directly in Render (never in chat or source), and attach a free PostgreSQL database in the same region. Render Free PostgreSQL is limited and expires after 30 days; it is not durable production storage. Set `DATABASE_URL` to its internal connection URL and `DATABASE_REQUIRED=postgresql`, apply the existing Alembic migrations using [DATABASE_MIGRATION.md](./upgrade/DATABASE_MIGRATION.md), and redeploy. Confirm readiness reports `engine: postgresql` and no development-secret warning before considering that gate passed. Back up and validate existing SQLite records/files before migration.

## Object Storage Assessment

[Cloudflare R2 Standard](https://developers.cloudflare.com/r2/pricing/) is a candidate free-tier object store: the published allowance includes 10 GB-month storage, 1 million Class A requests and 10 million Class B requests monthly, with no egress fees. Use beyond included quotas can incur charges. [R2 supports an S3-compatible API](https://developers.cloudflare.com/r2/api/s3/).

The backend currently writes uploaded PDFs and generated files to local paths; no S3/R2 adapter or S3 client dependency is present. No Cloudflare account, bucket or access keys were available or configured. R2 is therefore an option to evaluate, not active durable storage. Integration would require a private bucket, least-privilege credentials held in Render secrets, owner-scoped object keys, bounded upload/download access, lifecycle/deletion handling and restart-persistence tests. Until then, the current ephemeral-file warning must remain.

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
