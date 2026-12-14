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

### Grouped ArguAna GPU retrieval experiment

The v1 grouped ArguAna run is preserved in the [study card](../research/data_cards/ARGUANA_EXTERNAL_RETRIEVAL_V1.md), [protocol](../research/protocols/arguana-gpu-retrieval-v1.md), and [test freeze](../research/protocols/arguana-test-freeze-v1.json). Install the separately pinned research dependencies and provide the verified BEIR archive plus the pinned ONNX files at the paths below. The local ONNX files and raw dataset are intentionally not committed. The runner currently retains its historical name, `run_nfcorpus_retrieval.py`, but accepts the ArguAna corpus and manifest paths shown here.

```powershell
python -m pip install -r research/requirements-adaptive.txt
python scripts/cache_dense_embeddings.py `
  --corpus .codex-test/research/arguana/arguana/corpus.jsonl `
  --queries .codex-test/research/arguana/arguana/queries.jsonl `
  --model .codex-test/models/all-MiniLM-L6-v2/model_quantized.onnx `
  --tokenizer .codex-test/models/all-MiniLM-L6-v2/tokenizer.json `
  --output .codex-test/research/arguana/minilm-embeddings.npz --require-cuda
python scripts/run_nfcorpus_retrieval.py `
  --corpus .codex-test/research/arguana/arguana/corpus.jsonl `
  --queries .codex-test/research/arguana/arguana/queries.jsonl `
  --splits research/data_cards/arguana-global-grouped-splits-v1.json `
  --embeddings .codex-test/research/arguana/minilm-embeddings.npz `
  --adapter .codex-test/research/arguana/minilm-diagonal-adapter.npz `
  --encoder-model .codex-test/models/all-MiniLM-L6-v2/model_quantized.onnx `
  --encoder-tokenizer .codex-test/models/all-MiniLM-L6-v2/tokenizer.json `
  --cross-model .codex-test/models/ms-marco-MiniLM-L-6-v2/model_quantized.onnx `
  --cross-tokenizer .codex-test/models/ms-marco-MiniLM-L-6-v2/tokenizer.json `
  --output .codex-test/research/arguana/rankings.jsonl.gz `
  --mask-query-document --require-cuda --repeats 3 --seed 42
python scripts/evaluate_retrieval_policy.py --phase select `
  --runs .codex-test/research/arguana/rankings.jsonl.gz `
  --qrels .codex-test/research/arguana/arguana/qrels/test.tsv `
  --splits research/data_cards/arguana-global-grouped-splits-v1.json `
  --queries .codex-test/research/arguana/arguana/queries.jsonl `
  --policy .codex-test/research/arguana/selected-policy.json `
  --output .codex-test/research/arguana/selection-report.json
```

After selection, create and checksum a test freeze that names the exact policy, ranking archive, qrels, and source files before invoking `--phase test` with the frozen policy. The tracked test report is the one-time scored result; re-running evaluation creates another look at the same test labels and must be reported as such. The test partition was constructed using qrels and is therefore a retrospective grouped partition. CUDA checks ensure ONNX and dense-vector inference use the GPU; the sparse retrieval baselines still execute on CPU.

## Recovery

`CHECKPOINT_MANIFEST.json`, `RECOVERY_MANIFEST.json`, and `SESSION_HANDOFF.md` record the private Kaggle version 14 readback of 211 files and the matching source patch. Recovery requires Kaggle authorization and network access. The checkpoint is not present in this checkout; do not claim that this session freshly restored it.

For SQLite, stop all writers, take a new private backup, verify hashes and integrity, restore into a new location, and test ownership. PostgreSQL has a separate documented migration and dump/restore procedure in [`upgrade/DATABASE_MIGRATION.md`](upgrade/DATABASE_MIGRATION.md).

## Current session results

On the new branch, `scripts/verify_backend.py --smoke` passed 79 tests with 3 environment skips and four smoke endpoints. Frontend unit tests passed 7 tests, lint passed, the Vite build passed, and `npm audit` reported zero vulnerabilities after a compatible lockfile repair. No GPU training, Kaggle restore, Docker build, hosted browser run, GitHub Actions run, or deployment occurred in this session.
