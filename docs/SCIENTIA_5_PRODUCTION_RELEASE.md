# Scientia 5 Production Release

## Release State

- Public website: https://pruthvi226.github.io/AI_Research_Assistant/
- Proposed backend origin: https://scientia-research-api.onrender.com
- Deployment branch: `main`
- Research source branch: `upgrade/scientia-5-gpu-scientific-research`
- Source tip: `1b31df27dd22b9c6493f9c888e2deff53a8d44bf`

The backend URL is an intended Render origin, not a claim that the service is live until Render deployment and `/api/system/readiness` are independently verified.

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

## Deployment

GitHub Pages deploys from `main` through `.github/workflows/pages.yml`. Set the repository variable `REACT_APP_API_URL` to the verified Render HTTPS origin. Keep API keys and database credentials only in Render secret settings.

Render applies `render.yaml` from `main`. Configure `SECRET_KEY`, `GEMINI_API_KEY`, and `DATABASE_URL` before deployment. Restrict confidential PDFs and irreplaceable work because the default local/file lifecycle is not durable storage.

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
