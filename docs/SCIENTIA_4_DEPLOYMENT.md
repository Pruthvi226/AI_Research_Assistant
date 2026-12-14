# Scientia AI 4.0 deployment guide

## Profiles

| Profile | Intended use | Storage behavior |
| --- | --- | --- |
| Local CPU | Development and portfolio demo | SQLite and local files; no GPU or provider key required for lexical retrieval and extraction |
| Compose CPU | Local integrated stack | Reverse proxy, API, frontend, and named volume; Docker verification is required on a Docker-capable host |
| PostgreSQL | Durable deployment candidate | Alembic schema, PostgreSQL/pgvector, and persistent file volume or object store |
| Render free | Public disposable demo | Ephemeral filesystem; accounts, PDFs, and history may disappear after restart or idle spin-down |
| GPU research | Explicit offline training or staging model | Separate research image and private checkpoint store; not enabled in default serving |

## Local verification commands

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up --build --detach --wait
docker compose down
```

This workspace has no Docker CLI/daemon, so these commands were not run here. The CI file contains CPU Compose and research-image jobs; results must be read from the actual run URL before claiming they pass for this branch.

## Public demo

`render.yaml` and `RENDER_DEPLOYMENT.md` document the disposable Render profile and dashboard setup. Live deployment requires the repository owner to connect the branch, configure authorized secrets, deploy the service, obtain its HTTPS origin, and run the hosted browser/API smoke. The current session has no verified `Pruthvi226` GitHub authentication, Render credentials, or staging target. No service was provisioned or changed.

## Durable private deployment

Use PostgreSQL and pgvector with an approved persistent file/object store, managed secrets, TLS, an identity provider, backups, monitoring, quotas, and multi-worker tenant tests. Apply migrations to a copy first. Verify a full restore including uploaded PDFs and generated artifacts. Run authenticated load for retrieval, QA, upload processing, and fallback at an approved workload. Rehearse application and model rollback before public traffic.

## Recovery and rollback

Keep the last verified app image, database backup, migration version, model manifest, and restore instructions together. Restore into a new private directory or disposable database, verify checksums and ownership, and test readiness before changing the live pointer. For a free ephemeral demo, image rollback does not recover deleted user data.
