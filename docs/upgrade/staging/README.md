# Linux staging preparation

Use an approved private Linux VM with Docker Compose and a host Nginx instance.
Record the source commit and image digests before starting the release. Set
`SCIENTIA_BACKEND_BIND=127.0.0.1` and `SCIENTIA_FRONTEND_BIND=127.0.0.1` in
the Compose environment. Store the runtime `.env` outside source control with
operator-only read access. Configure `CORS_ORIGINS` to the staging HTTPS origin.
Use a durable encrypted volume for `/app/data`, keep the database and all
managed files on that volume, and retain off-host encrypted snapshots.

Run `docker compose config --quiet` and `docker compose up --build --detach
--wait`. Check `/api/system/readiness` locally. Install the supplied Nginx
template with the approved DNS name and certificate paths, run `nginx -t`,
then verify certificate and readiness from a staging client. The host Nginx
template restricts the metrics route to the internal application ports. Scrape
metrics from a host-local collector and verify alert receipt in the approved
monitoring system. The edge read timeout controls the proxy connection. It
does not cancel application work.

Keep experimental retrieval disabled in the staging default profile. See
[LIVE_INFERENCE.md](../LIVE_INFERENCE.md) for the separate authorized model
profile, checksum verification, warm-up and model selection. Use a disposable
tenant and authored fixtures when exercising it.

## Offline backup and restoration

Stop the backend and any separate workers before backing up. From an operator
environment with the data volume mounted, run the commands below. All paths
must reside on trusted operator-managed storage and the destination parent
must already exist. Run backups and restores serially.

```sh
python scripts/scientia_snapshot.py backup /mnt/scientia-data /mnt/backups/release-01
python scripts/scientia_snapshot.py restore /mnt/backups/release-01 /mnt/restore/release-01
```

The restore requires a new directory. Mount it into a disposable backend at
the original container path, with ownership set for the backend account.
Start the exact captured application image and verify readiness, account
ownership, document and artifact access, and job handling. Store reviewed
image references with the snapshot metadata. Start a planned application
rollback using the previous image and its compatible data snapshot, then
verify health and account isolation before reconnecting staging traffic.

## Authenticated hosted load profile

Use the existing indexed fixture corpus in a disposable staging tenant with a
short-lived bearer token. Provide `SCIENTIA_STAGING_ORIGIN` with the approved
HTTPS origin, `SCIENTIA_STAGING_TOKEN` from the secret manager,
`SCIENTIA_CORPUS_VERSION` with the tenant's indexed version,
`SCIENTIA_QUESTION` with a fixture-specific question, and
`SCIENTIA_FIXTURE_PDF` with an authored PDF. The workload disables redirects
and removes each processed fixture document after its job completes. Sweep
any leftovers using the disposable tenant's approved retention procedure.

```sh
SCIENTIA_PHASE=cold k6 run --out json=cold-k6.json scripts/staging_load.js
SCIENTIA_PHASE=warm SCIENTIA_VUS=4 SCIENTIA_ITERATIONS=40 \
  k6 run --out json=warm-k6.json scripts/staging_load.js
```

Run the cold profile from a freshly restarted instance and repeat independent
cold starts for quantiles. Prime the fixture and model before the warm profile.
Set `SCIENTIA_MODEL_MODE=experimental` only on the separately authorized
experimental profile. Its fallback rate uses successful experimental responses
as the denominator. The k6 output includes request timings, tagged operation
failures and upload-to-job-completion latency. Capture CPU, GPU, memory and
readiness during the same time windows with the host collector. The application
does not expose a production neural claim-verification endpoint. The QA load
covers the current authenticated extraction endpoint. Research generation and
claim diagnostics run offline.
