# Scientia AI 4.0 reproducibility guide

## Software environment

The serving stack uses Python 3.11 on CI and Node 22 for the frontend. Use a virtual environment and install the runtime/test dependencies:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements_docker.lock.txt -r backend/requirements_test.txt
python scripts/verify_backend.py --smoke
cd frontend
npm ci
npm test
npm run lint
npm run build
```

The test dependency `httpx2` is needed by the repository's Starlette 1.10 test client. The API does not need a hosted model key for BM25 and extractive QA. Keep credentials in environment variables. Do not load `.env` for research CLI runs unless the experiment explicitly requires it.

## Run locally

Use the command in [`README.md`](../README.md) for the current API and frontend. For the CPU Compose profile, copy `.env.example` to `.env` and run `docker compose up --build`. Docker was unavailable in this verification environment, so the branch's Compose startup still needs a local or hosted runner check.

## Reproduce tracked research

The original protocol, run configs, inputs, model revisions, and output paths are retained in `research/`, `configs/`, `scripts/`, and `research/reports/`. Start with:

```powershell
python scripts/lab.py doctor
python scripts/level_b_scifact.py <verified-scifact-archive> research/corpora/scifact-level-b-splits.json --report <new-private-report.json>
python scripts/level_b_scifact_open.py <verified-scioL-or-scipool-input> <new-private-report.json>
python scripts/level_b_qa_test.py <verified-qasper-test-archive> <verified-evaluator> <new-private-report.json>
python scripts/level_b_figure_replay.py <approved-gallery> <frozen-queries> <new-private-report.json>
```

The named inputs are intentionally placeholders for private, checksum-verified downloads. Raw text, private checkpoints, and restricted figure assets must remain outside the public repository. Follow `LEVEL_B_FINAL_REPORT.md` for exact SHA-256 values and model revisions. Use fresh output paths; do not overwrite historical runs.

## Recovery

`CHECKPOINT_MANIFEST.json`, `RECOVERY_MANIFEST.json`, and `SESSION_HANDOFF.md` record the private Kaggle version 14 readback of 211 files and the matching source patch. Recovery requires Kaggle authorization and network access. The checkpoint is not present in this checkout; do not claim that this session freshly restored it.

For SQLite, stop all writers, take a new private backup, verify hashes and integrity, restore into a new location, and test ownership. PostgreSQL has a separate documented migration and dump/restore procedure in [`upgrade/DATABASE_MIGRATION.md`](upgrade/DATABASE_MIGRATION.md).

## Current session results

On the new branch, `scripts/verify_backend.py --smoke` passed 79 tests with 3 environment skips and four smoke endpoints. Frontend unit tests passed 7 tests, lint passed, the Vite build passed, and `npm audit` reported zero vulnerabilities after a compatible lockfile repair. No GPU training, Kaggle restore, Docker build, hosted browser run, GitHub Actions run, or deployment occurred in this session.
