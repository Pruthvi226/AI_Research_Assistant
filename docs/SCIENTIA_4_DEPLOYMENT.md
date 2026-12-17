# Scientia AI 4.0 deployment guide

## Profiles

| Profile | Intended use | Storage behavior |
| --- | --- | --- |
| Local CPU | Development and portfolio demo | SQLite and local files; no GPU or provider key required for lexical retrieval and extraction |
| Compose CPU | Local integrated stack | Reverse proxy, API, frontend, and named volume; Docker verification is required on a Docker-capable host |
| PostgreSQL | Durable deployment candidate | Alembic schema, PostgreSQL/pgvector, and persistent file volume or object store |
| Render free | Public disposable demo | 0.1 CPU, 512 MB RAM, 15-minute idle spin-down, and ephemeral filesystem; uploaded files and SQLite data are lost on restart/spin-down. Free Postgres is 1 GB and expires after 30 days. |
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

`render.yaml` historically targeted `upgrade/scientia-4-applied-science-prototype`. The current release blueprint targets `main` and is for a disposable demo only. The free web tier cannot retain user uploads, SQLite, or documents across restarts. A Render persistent disk requires a paid service; paid disks are single-service-instance and prevent zero-downtime deploys. Live deployment requires the owner to connect the repository, review the proposed service and charges, configure authorized secrets, deploy, obtain its HTTPS origin, and run browser/API checks. No Render dashboard session or deployment authorization is available in this session, so no service was provisioned or changed. See [Render free limits](https://render.com/docs/free), [compute plans](https://render.com/docs/compute-plans), and [persistent disk limits](https://render.com/docs/disks).

## Durable private deployment

Use PostgreSQL and pgvector with an approved persistent file/object store, managed secrets, TLS, an identity provider, backups, monitoring, quotas, and multi-worker tenant tests. Apply migrations to a copy first. Verify a full restore including uploaded PDFs and generated artifacts. Run authenticated load for retrieval, QA, upload processing, and fallback at an approved workload. Rehearse application and model rollback before public traffic.

## Recovery and rollback

Keep the last verified app image, database backup, migration version, model manifest, and restore instructions together. Restore into a new private directory or disposable database, verify checksums and ownership, and test readiness before changing the live pointer. For a free ephemeral demo, image rollback does not recover deleted user data.
