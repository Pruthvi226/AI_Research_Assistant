# Scientia upgrade baseline

Recorded 28 November 2026 before application changes, at commit `698e2cdc`.
Branch: `upgrade/scientia-3-foundation`. Specification: supplied
`Scientia_Upgrade_Master_Prompt.md`, revision 1.0, read in full. Its proposed
capabilities are requirements, not evidence of implemented features.

## M0 acceptance

Existing regression gates passed outside the restricted Windows sandbox:

| Command | Observed result |
| --- | --- |
| `python scripts/upgrade_baseline.py verify` | 58 backend tests passed; four health/readiness/metrics smoke checks passed |
| `npm run lint` in frontend | Passed, zero warnings |
| `npm test` in frontend | 7 tests passed |
| `npm run build` with isolated `BUILD_PATH` | Passed for static and backend-configured builds |
| `npm run test:e2e` with `E2E_CHROME=true` and backend-configured build | 6 passed, 2 optional connected/live checks skipped; includes accessibility at 1440/768/390px |

Python 3.13.2 and Node 22.14.0 were used. Exact available Python dependencies,
46 registered routes, 22 schema objects and selected response type shapes are
in `baseline-contract.json`. Missing Waitress and pytesseract distributions do
not prevent local Flask/extractive tests; deployment-image installation was not
verified. Existing dependency ranges are not a reproducible ML lock.

Initial sandbox attempts failed on SQLite temporary file access and Vite
`spawn EPERM`. A smoke attempt also exposed an error in the new isolation
helper: an empty `DATABASE_URL` overrides `DATABASE_URI`. The helper now supplies
an explicit isolated SQLite URL. All three attempts are recorded as failures,
not product regressions. A static build cannot satisfy authenticated browser
fixtures; the successful browser run used CI's configured API origin. No
provider calls, Docker deployment or model training were performed for M0.

## Data safety and rollback

The private local snapshot `.codex-test/backups/m0-20261128/` contains 121 files,
including a SQLite backup made through its online backup API and verified by
`PRAGMA integrity_check`. Its manifest records checksums and sizes. Existing
uploads, indexes and database records were retained. This directory is ignored
by Git and must not be published. File copies require a quiescent application
for cross-file consistency; this is a local safety snapshot, not a tested
production disaster-recovery service. `.env` and credentials are excluded.

Before any migration: stop writers, repeat the backup with a fresh name, verify
the manifest, migrate a copy, and check integrity plus ownership invariants.
Restore to a fresh private directory first; compare checksums before pointing
the application at it. Never overwrite a live database or restore stale WAL
files. No production migration or deployment has been executed.

Reproduce using `python scripts/upgrade_baseline.py backup --output
.codex-test/backups/<new-name>`, `snapshot`, and `verify`. The latter two use
explicitly isolated storage and disable external AI credentials and optional
model downloads. Existing `.env` is never loaded by these commands.

## Runtime inventory

The active server is Flask in `backend/app.py`, served through `start.py` /
Waitress in deployment. `backend/app/` is the retained inactive FastAPI
scaffold. New features belong in Flask. Existing route/error middleware,
request IDs, CORS, security headers and response timing must survive.

Routes cover registration/login/me/logout, public health/readiness, protected
metrics/settings, PDF/image upload, documents/list/detail/delete/original PDF,
history/chat, discovery-backed answer/review, PDF synthesis, equation/code/
citations/GitHub/podcast agents, generated audio, jobs/logs/artifacts and
Markdown/PDF downloads. Both legacy and `/api` aliases are in the contract
snapshot. `docs/API_CONTRACT.md` records field semantics; generated PDF workflow
tests capture source labels, local modes, summary/performance/artifact fields.

SQLite WAL tables: documents, chunks, chat_history, chats, agent_logs,
generated_outputs, settings, users, auth_sessions (plus sqlite_sequence).
User passwords are hashed; opaque bearer tokens are hashed at rest, expire
after seven days by default, and are revocable. Owner filters guard documents,
histories, outputs and jobs. Existing unowned records remain inaccessible.
Settings are global; normal users cannot change provider keys. Production
identity verification/reset/MFA and durable storage remain outstanding.

The thread job manager has queued → processing → done/failed states, bounded
workers/in-flight jobs/retention, owner filtering and private tracebacks. It
has no persisted recovery, cancellation or leases. Worker lifetime is tied to
the API process. Do not present it as a durable queue.

Default retrieval is expanded lexical BM25 with lower-is-better returned
distance. Semantic FAISS/sentence-transformer mode is opt-in and replaces
lexical ranking; it is not rank fusion. Index selection is globally mutable
under an RLock; `create_index` writes shared `chunks.txt`. These are M1
isolation targets. B0 scoring/preprocessing must remain unchanged for comparison.
Paper text and page-aware source labels feed local extractive QA; optional
Gemini generates summaries/reviews/chat with provider errors exposed safely.

All eight existing agents are retained: orchestrator, research, RAG, math,
code, citation, GitHub and podcast. Keyword routing may send generic “model”
questions to code. Explicit agent choices work and must remain authoritative.
Generated code is a scaffold, never automatically executed or a reproduction.
Audio depends on optional external TTS. OCR is bounded and best-effort.

React uses existing hash navigation, account/session flow, sidebar/theme,
discovery filters/pagination, library bookmarks/notes, research chat, paper
workspace, literature review, history and settings. Loading/empty/error/static
states, responsive navigation, Markdown/LaTeX rendering, exports and local
storage survive. Static builds retain existing sign-in/connection guidance;
they cannot serve authenticated lab data without an API.

## Deployment and research constraints

`render.yaml`, Dockerfiles, Compose, Nginx and Pages/CI workflows are retained.
Render Free has ephemeral SQLite/files and one bounded worker. Compose uses a
named local data volume. Pages supports subpaths and hash routing. No cloud
resources have been provisioned and no release is authorized by this audit.

Flags include storage folders/DATABASE_URL, CORS_ORIGINS, SECRET_KEY, upload/OCR
limits, JOB_WORKERS/MAX_IN_FLIGHT, rate/session limits, GEMINI_MODEL/API_KEY,
USE_SEMANTIC_EMBEDDINGS and USE_TRANSFORMER_FALLBACK. Provider keys stay server
side; frontend embeds only public API origin/base path. CPU lexical/extractive
mode remains default. New ML requirements must stay outside the API image.

`uploads/` includes a tracked sample PDF and `backend/indices/chunks.txt` is
tracked. Their licensing/provenance is unverified. Preserve originals, do not
train on them, and exclude them from future public research artifacts until
reviewed. The untracked `.github/modernize/` work predates this upgrade and is
left intact. Historical verification docs describe past runs, not current
evidence. New benchmark results must come from actual immutable artifacts with
dataset/revision/split/query denominators and hardware recorded.

M0 is complete with the limitations above recorded. M1 must independently pass
its corpus, resume, isolation, fixture and licensed-pilot gates before M2.
