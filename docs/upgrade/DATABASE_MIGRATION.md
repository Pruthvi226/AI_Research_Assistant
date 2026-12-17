# PostgreSQL and pgvector migration

PostgreSQL is the relational profile for persistent deployments. SQLite remains the default for local development and the disposable Render demo. Both profiles use the same FastAPI handlers and bearer session contract. PostgreSQL uses SQLAlchemy 2.x Core with Psycopg 3 and a bounded pool. Transactions belong to the database operation, and FastAPI sends the synchronous handlers to worker threads. Provider calls and inference run outside those transactions. The Lab worker retains short transactions and uses a transaction advisory lock to serialize operations that previously relied on SQLite's immediate writer lock.

## Schema and search

Workspace entities follow the existing application schema. Alembic installs ownership foreign keys, the Lab's frozen-record and immutable-run guards, and search indices. Historical application JSON fields remain text so their byte representation and parsers survive migration. Embedding metadata is JSONB. PostgreSQL FTS uses `to_tsvector('english', content)`, a GIN index and `ts_rank`. Existing BM25 remains the default. Existing FAISS research and experimental serving routes remain available under their prior flags.

```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : authenticates
    USERS ||--o{ DOCUMENTS : owns
    USERS ||--o{ CHAT_HISTORY : owns
    USERS ||--o{ GENERATED_OUTPUTS : owns
    DOCUMENTS ||--o{ CHUNKS : contains
    USERS ||--o{ CORPORA : owns
    CORPORA ||--o{ DATASET_VERSIONS : freezes
    DATASET_VERSIONS ||--o{ RECORDS : contains
    DATASET_VERSIONS ||--o{ LAB_JOBS : queues
    DATASET_VERSIONS ||--o{ EXPERIMENT_RUNS : measures
    USERS ||--o{ RESEARCH_EMBEDDINGS : owns
    DOCUMENTS o|--o{ RESEARCH_EMBEDDINGS : sources
```

Opt in with `VECTOR_BACKEND=pgvector`. Owner-authenticated operations are `POST /api/v2/lab/vectors`, `/vectors/search`, `/vectors/delete` and `/retrieve/full-text` under the same prefix. Uploads to the vector endpoint contain already-computed vectors. The server has no embedding-model startup requirement. Exact cosine and inner-product retrieval filter by owner, model, revision, entity kind, dimensions and optional document. HNSW is available for the existing 384-dimensional cosine space. A composite document foreign key prevents using another owner's document as the source for an embedding. Query predicates enforce owner isolation. RLS requires a deployment role and per-transaction tenant context, which still need operational verification.

## Local PostgreSQL profile

Set `SCIENTIA_POSTGRES_PASSWORD` and `SCIENTIA_POSTGRES_URL` privately in `.env`. Percent-encode reserved characters in the URL password. The database has an internal Compose address at `postgres:5432`, with no host port published by the overlay.

```bash
docker compose -f docker-compose.yml -f compose.postgres.yml config --quiet
docker compose -f docker-compose.yml -f compose.postgres.yml build
docker compose -f docker-compose.yml -f compose.postgres.yml up --wait
```

The migration service waits for PostgreSQL and applies Alembic before API and worker startup. Install `backend/requirements_postgres.txt` to use the same driver and migration tool outside Docker. A manually managed deployment applies `python -m alembic -c backend/alembic.ini upgrade head` from the repository root. Database startup fails when the configured PostgreSQL schema is missing or outdated. A PostgreSQL configuration never falls back to SQLite.

## Verified copy and cutover

1. Stop SQLite writers for the cutover. Back up the full managed file root using `python scripts/scientia_snapshot.py backup <active-data-root> <private-snapshot>`. Use a dedicated PostgreSQL target and grant its migration role permission for the vector extension.
2. Export the authorized `DATABASE_URL` outside version control. Run `python scripts/migrate_sqlite_to_postgres.py <sqlite-file> --backup <private-copy.db> --report <private-report.json>`. The utility uses SQLite's online backup API, validates foreign keys and schema, loads parent records first and compares pre-existing data by primary key. It resets identity sequences after copying preserved IDs. `--reuse-backup` repeats a copy using the exact saved SQLite bytes. Use a fresh report filename on retry.
3. Verify the report, including missing file references, before switching traffic. The database utility preserves file paths. Copy the managed files and place them at the same paths in the new runtime. Validate the separate managed-file snapshot by SHA-256. An older SQLite schema with missing columns must be initialized through the SQLite app **on a copy** before transfer.
4. Verify new and old login sessions, owner-only documents, jobs, retrieval and artifact downloads on the copied deployment. Cut over after verification. Maintain the original SQLite database and file snapshot for rollback. A rollback selects that preserved database and assets after stopping writes. Reconcile writes received after cutover before restoring normal traffic.
5. Back up PostgreSQL with `pg_dump --format=custom` using an authorized backup identity. Store it privately together with a consistent managed-file backup and test `pg_restore` into an isolated database. Keep the API and worker pool budgets separate. Initial defaults are three connections per process, zero overflow, and a ten-second statement timeout.

## Managed deployment

For an authorized Render API instance, configure `DATABASE_URL` and `DATABASE_REQUIRED=postgresql`. External PostgreSQL requires TLS. Prefer `sslmode=verify-full` with the provider's CA setup. Apply Alembic from an authorized migration runner before startup. Neon lists 1 GB per Free project. Supabase lists a 500 MB Free database and pauses inactive projects. Compare current connection limits, extension availability, recovery, and total storage before selecting either provider. [Neon Free storage](https://neon.com/blog/neon-free-plan-1-gb-per-project) · [Supabase limits](https://supabase.com/pricing) · [Supabase pooling](https://supabase.com/docs/guides/database/connecting-to-postgres/pooling-and-limits)

Render Free's local filesystem remains ephemeral even if local database state is replaced by managed PostgreSQL. The verified local profile uses a volume for binary documents and artifacts. Hosted production still requires durable binary storage, a verified identity provider, monitoring and authorized deployment. Optional S3-compatible storage, Redis, and hosted failover remain outside the verified profile.

[Migration regression](../../backend/tests/test_postgres_profile.py) · [Render guide](../../RENDER_DEPLOYMENT.md)

An isolated PostgreSQL integration test transferred a frozen authored corpus, old users, sessions, legacy document and artifact metadata. The counter check confirmed that newly inserted IDs follow imported IDs. PostgreSQL backup and restore were also exercised with `pg_dump` and `pg_restore`, recovering both accounts, the document and Alembic revision `0002_search`. The validated local engine was PostgreSQL 16.15 with Ubuntu's pgvector 0.6.0 package. The Compose and CI image pins pgvector 0.8.1 on PostgreSQL 16 and awaits execution.
