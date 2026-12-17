# Flask to FastAPI migration

The original GitHub foundation ends at `d8212722` and contains the unchanged Level A reference `4b06a09e`. The SHA-256 verified Kaggle v13 patch restored the three continuation commits onto that foundation. Replaying the patch produced local Flask reference `322b2b09` with the source changes recorded for `c057c0f7`. Keep both the verified v13 snapshot and the Flask reference for rollback.

The FastAPI application runs from `backend/app.py` through `backend/start.py`. The existing workspace and Lab handlers use a native ASGI router and Starlette responses. Socket reads and multipart parsing run asynchronously. Synchronous SQLite, PDF, research calls, and model inference execute in worker threads. A per-process admission limit returns HTTP 503 when capacity is exhausted. SQLite transactions, WAL storage, owner identifiers, password hashes, opaque bearer sessions, and the separate SQLite-backed Lab worker are shared with the baseline. The lifespan drains the bounded workspace executor during shutdown. The optional model policies and default lexical serving behavior follow the existing configuration.

Built-in OpenAPI, Swagger UI, and ReDoc are available locally at `/openapi.json`, `/docs`, and `/redoc`. The production profile disables these routes. The request boundary retains the established 400 response for invalid bounded scientific text and the registration routes retain their existing conflict and credential responses. API bearer authorization is documented per operation. Cookie-authenticated routes would require their own CSRF design. The current frontend sends the opaque token through the Authorization header.

The two independent snapshots contain an identical SQLite schema with 22 SQL objects and identical response shapes, statuses and request IDs for five representative public and anonymous requests. The route audit covers all 69 legacy application operations. Flask's implicit empty static directory is outside the application contract. GET also accepts HEAD. CORS preflight is handled by middleware.

## Route migration matrix

The Flask path appears first. FastAPI path syntax is shown in the second column. Regression labels reference files in `backend/tests`. Rows with contract only were compared for path and method registration. They require additional behavioral coverage before full release acceptance. JSON details follow the existing handler contracts in `backend/app.py` and `backend/routes`; OpenAPI models are partial.

| Flask path | FastAPI path | Method | Request schema or payload | Response | Auth | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| `/api/agent-logs` | `/api/agent-logs` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/api/auth/login` | `/api/auth/login` | POST | email, password | JSON result or error | Public | test_app_security |
| `/api/auth/logout` | `/api/auth/logout` | POST | No body | JSON result or error | Bearer | test_app_security |
| `/api/auth/me` | `/api/auth/me` | GET | Path or query parameters | JSON result or error | Bearer | test_app_security |
| `/api/auth/register` | `/api/auth/register` | POST | email, password | JSON result or error | Public | test_app_security |
| `/api/chat` | `/api/chat` | POST | JSON object | JSON result or error | Bearer | test_document_workflow |
| `/api/citations` | `/api/citations` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/api/code` | `/api/code` | POST | JSON object | JSON result or error | Bearer | test_document_workflow |
| `/api/documents` | `/api/documents` | GET | Path or query parameters | JSON result or error | Bearer | test_app_security |
| `/api/documents/<doc_id>` | `/api/documents/{doc_id}` | DELETE | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/api/documents/<doc_id>` | `/api/documents/{doc_id}` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/api/documents/<doc_id>/export/briefing.pdf` | `/api/documents/{doc_id}/export/briefing.pdf` | GET | Path or query parameters | File or structured error | Bearer | test_document_workflow |
| `/api/documents/<doc_id>/export/markdown` | `/api/documents/{doc_id}/export/markdown` | GET | Path or query parameters | File or structured error | Bearer | test_document_workflow |
| `/api/documents/<doc_id>/file` | `/api/documents/{doc_id}/file` | GET | Path or query parameters | File or structured error | Bearer | Contract only |
| `/api/equation` | `/api/equation` | POST | JSON equation or multipart image | JSON result or error | Bearer | test_document_workflow |
| `/api/generated-audio/<session_id>.mp3` | `/api/generated-audio/{session_id}.mp3` | GET | Path or query parameters | File or structured error | Bearer | Contract only |
| `/api/generated-outputs` | `/api/generated-outputs` | GET | Path or query parameters | JSON result or error | Bearer | test_app_security |
| `/api/generated-outputs/<int:output_id>` | `/api/generated-outputs/{output_id}` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/api/generated-outputs/<int:output_id>/download` | `/api/generated-outputs/{output_id}/download` | GET | Path or query parameters | File or structured error | Bearer | Contract only |
| `/api/github` | `/api/github` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/api/health` | `/api/health` | GET | Path or query parameters | JSON result or error | Public | Contract only |
| `/api/history` | `/api/history` | GET | Path or query parameters | JSON result or error | Bearer | test_app_security |
| `/api/jobs` | `/api/jobs` | GET | Path or query parameters | JSON result or error | Bearer | test_app_security |
| `/api/jobs/<job_id>` | `/api/jobs/{job_id}` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/api/podcast` | `/api/podcast` | POST | JSON object | JSON result or error | Bearer | test_document_workflow |
| `/api/research/answer` | `/api/research/answer` | POST | question, optional history | JSON result or error | Bearer | test_research_routes |
| `/api/research/review` | `/api/research/review` | POST | paper_ids | JSON result or error | Bearer | test_research_routes |
| `/api/settings` | `/api/settings` | GET | Path or query parameters | JSON result or error | Bearer | test_app_security |
| `/api/settings` | `/api/settings` | POST | JSON object | JSON result or error | Bearer | test_app_security |
| `/api/synthesis` | `/api/synthesis` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/api/system/health` | `/api/system/health` | GET | Path or query parameters | JSON result or error | Public | Contract only |
| `/api/system/metrics` | `/api/system/metrics` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/api/system/readiness` | `/api/system/readiness` | GET | Path or query parameters | JSON result or error | Public | Contract only |
| `/api/upload/image` | `/api/upload/image` | POST | Multipart file and optional form fields | File or structured error | Bearer | Contract only |
| `/api/upload/pdf` | `/api/upload/pdf` | POST | Multipart file and optional form fields | JSON result or error | Bearer | test_document_workflow |
| `/api/v2/lab/capabilities` | `/api/v2/lab/capabilities` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/corpora` | `/api/v2/lab/corpora` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/corpora` | `/api/v2/lab/corpora` | POST | name | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/corpora/<corpus>/imports` | `/api/v2/lab/corpora/{corpus}/imports` | POST | records, source, idempotency_key | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/corpora/<corpus>/versions/<version>` | `/api/v2/lab/corpora/{corpus}/versions/{version}` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/corpora/<corpus>/versions/<version>/freeze` | `/api/v2/lab/corpora/{corpus}/versions/{version}/freeze` | POST | JSON object | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/corpora/<corpus>/versions/<version>/index` | `/api/v2/lab/corpora/{corpus}/versions/{version}/index` | POST | JSON object | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/documents/<document>/figures` | `/api/v2/lab/documents/{document}/figures` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_figures |
| `/api/v2/lab/documents/<document>/figures` | `/api/v2/lab/documents/{document}/figures` | POST | JSON object | JSON result or error | Bearer | test_lab_figures |
| `/api/v2/lab/documents/<document>/figures/<figure>/image` | `/api/v2/lab/documents/{document}/figures/{figure}/image` | GET | Path or query parameters | File or structured error | Bearer | test_lab_figures |
| `/api/v2/lab/jobs/<job>` | `/api/v2/lab/jobs/{job}` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/jobs/<job>/cancel` | `/api/v2/lab/jobs/{job}/cancel` | POST | JSON object | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/models/readiness` | `/api/v2/lab/models/readiness` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/qa` | `/api/v2/lab/qa` | POST | dataset_version_id, question | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/retrieve` | `/api/v2/lab/retrieve` | POST | dataset_version_id, query, top_k | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/retrieve/experimental` | `/api/v2/lab/retrieve/experimental` | POST | dataset_version_id, query, top_k | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/runs` | `/api/v2/lab/runs` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/runs` | `/api/v2/lab/runs` | POST | JSON object | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/runs/<run>` | `/api/v2/lab/runs/{run}` | GET | Path or query parameters | JSON result or error | Bearer | test_lab_workflow (suite) |
| `/api/v2/lab/runs/<run>/artifacts/result` | `/api/v2/lab/runs/{run}/artifacts/result` | GET | Path or query parameters | File or structured error | Bearer | test_lab_workflow (suite) |
| `/ask` | `/ask` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/citation` | `/citation` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/documents` | `/documents` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/documents/<doc_id>` | `/documents/{doc_id}` | DELETE | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/documents/<doc_id>` | `/documents/{doc_id}` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/health` | `/health` | GET | Path or query parameters | JSON result or error | Public | Contract only |
| `/history` | `/history` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/podcast` | `/podcast` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/podcast/<session_id>.mp3` | `/podcast/{session_id}.mp3` | GET | Path or query parameters | File or structured error | Bearer | Contract only |
| `/settings` | `/settings` | GET | Path or query parameters | JSON result or error | Bearer | Contract only |
| `/settings` | `/settings` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/synthesis` | `/synthesis` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/synthesize_code` | `/synthesize_code` | POST | JSON object | JSON result or error | Bearer | Contract only |
| `/upload` | `/upload` | POST | Multipart file and optional form fields | JSON result or error | Bearer | Contract only |
| New | `/api/jobs/{job_id}/events` | GET | Owner-scoped job ID | Server-sent status events | Bearer | test_app_security |

## Release gates

The loopback comparison covers lightweight readiness and authenticated document listing. Docker images, container resource limits, and production operation require the hosted checks recorded in the release matrix. The application exposes job progress via server-sent events, while scientific-answer streaming and fully asynchronous provider adapters are still open. Preserve the authenticated historical Flask reference until the remaining migration acceptance checks pass.

[Benchmark report](../../research/benchmarks/FLASK_VS_FASTAPI.md) · [Render deployment](../../RENDER_DEPLOYMENT.md) · [Acceptance matrix](FINAL_ACCEPTANCE_MATRIX.md)

## Copied database and ASGI verification

A disposable Flask database was seeded with two accounts, saved bearer sessions and an owner-scoped document. The existing snapshot tooling verified the backup and restored it to a new path. A fresh FastAPI process authenticated the saved tokens and old password, returned the owner's document, returned 404 for the other account and returned 401 for anonymous access. Its SQLite schema required no application migration. The test fixture included no original PDF, so the metadata check did not verify original-file restoration. PDF file and artifact access were exercised by the existing backend and connected browser suites.

The 74-test Flask regression passed before migration. The FastAPI CI entry point passed 78 backend tests and four authenticated and public smoke checks. The backend suite includes bounded request admission, multipart size enforcement, graceful executor shutdown, CORS, and owner-only job-event streaming. Chromium passed nine local scenarios on the production React build. The lightweight dependency lock was scanned with pip-audit. A Docker-capable runner is needed for the image and Compose checks.

The opt-in Crossref browser smoke also passed after signing in with a disposable account. The experimental retrieval smoke restored the exact checksum-listed MiniLM artifacts and ran GPU, CPU and GPU rollback through Uvicorn. Warm medians were 13.6 ms GPU and 37.5 ms CPU on two authored documents. At concurrency four, one response used dense retrieval and three used the bounded lexical fallback per profile. Missing-model selection also fell back to lexical retrieval. This was a two-document serving control.

[CPU and GPU HTTP evidence](../../research/reports/fastapi-live-inference.json)
