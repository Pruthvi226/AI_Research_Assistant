# Scientia AI 4.0 security report

## Implemented controls

- Native password authentication with hashed passwords and hashed opaque bearer tokens.
- Session expiry/revocation and owner checks for documents, conversations, jobs, artifacts, and figures.
- Request validation, bounded upload size, PDF checks, rate limits, bounded request admission, timeouts, CORS allowlists, and structured errors.
- Owner-scoped lab tables and immutable dataset manifests. Model artifacts are checksum-verified before opt-in load; model serialization is restricted to an allowlisted module set.
- Frontend Markdown disables raw HTML and rejects unsafe links. Generated code remains a scaffold and is never automatically executed.
- Secrets remain server-side. The public demo uses a generated server secret; provider keys are optional and never belong in frontend builds.
- `npm audit` reported zero known frontend vulnerabilities after updating compatible lockfile dependencies.

## Verification evidence

In this workspace the backend suite passed 79 tests with 3 skipped, including authentication, tenant isolation, request bounds, figure asset ownership, and database workflows. Four health, readiness, and metrics smoke requests returned 200. CI definitions include container and PostgreSQL checks, but the current feature branch has not been pushed, so no new hosted run is claimed. Docker and production environment checks were unavailable locally.

## Open risks

The service still needs an independent security review, durable secret management, a real identity provider, account recovery and MFA, multi-worker rate limiting, production monitoring, retention/export/deletion verification, hostile PDF and prompt-injection evaluation, hosted backup restoration, and a rehearsed rollback. The free hosting profile uses ephemeral storage. Do not upload confidential documents there.

Retrieved scientific papers and uploaded files remain untrusted data. The existing prompt and citation controls reduce some risks but do not establish prompt-injection resistance. A model score measures agreement with its labels, not truth.

## Incident and release procedure

Disable experimental model selection, revert the application to the last verified commit, rotate exposed credentials, preserve relevant logs privately, and validate restored data in a fresh location before reconnecting users. Production release requires the gates in [`SCIENTIA_4_DEPLOYMENT.md`](SCIENTIA_4_DEPLOYMENT.md) and documented operator approval.
