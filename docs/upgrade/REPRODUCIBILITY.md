# Scientia AI 3.0 reproducibility package

Use the clean release-candidate commit on the GitHub upgrade branch. Python 3.11 is the hosted CI target, Node 22 is the frontend target, and the Kaggle research measurements used Python 3.13 with two Tesla T4 devices. Install `backend/requirements_docker.txt` for the keyless CPU API. Install the optional research dependencies and pinned weights separately as described in [M2](M2.md). Keep the default CPU service keyless or configure approved provider credentials through environment variables.

| Evidence | Configuration, provenance and exact commands |
| --- | --- |
| Scientific retrieval, training and QA | [M2 protocols and commands](M2.md), [configs](../../configs/), [tracked reports](../../research/reports/), [dataset cards](../../research/data_cards/) |
| External figure captions | [Frozen annotation commit, file digests and commands](M3_EXTERNAL_JUDGMENTS.md). Dense captions used the pinned MiniLM revision recorded in the report. Paired query-bootstrap seed 42, 2,000 resamples. |
| Rights-reviewed PMC figures | [Acquisition, source and license manifests](../../research/corpora/pmc-figure-pilot/). Run `python scripts/ocr_pmc_pilot.py <restored-pilot> <new-report.json>` against the approved acquisition. |
| Experimental CPU/GPU HTTP | [Live model instructions](LIVE_INFERENCE.md) and [model cards](../../research/model_cards/). Resolve checkpoint and model hashes with the [recovery manifest](../../RECOVERY_MANIFEST.json). |
| Release verification | [CPU preview](M5_PREVIEW.md), [acceptance matrix](FINAL_ACCEPTANCE_MATRIX.md), [production guide](../../PRODUCTION.md). |
| Figure regeneration | `python scripts/plot_research_results.py` from the tracked report pairs. The PNG and PDF are in [the manuscript directory](../../research/manuscript/). |

Restore persistent artifacts with `python scripts/kaggle_checkpoints.py restore .codex-test/research/recovered` using the approved account. Use a fresh destination. Verify the frozen source hashes and keep the reviewer packets and coordinator mapping private. [Kaggle operations](KAGGLE_CHECKPOINTS.md)

## Demo

Start the isolated API with `python scripts/upgrade_baseline.py serve`; run the React app against the local API. Sign in with a test account, upload a PDF, retrieve cited evidence, then import the authored corpus fixture in Research Lab. Freeze and index it and run the lexical baseline. If the experimental profile is configured, use **Try experimental retrieval** and inspect the model or fallback status. The [application screenshots](../screenshots/) show the workspace and responsive layout. Hosted staging is a separate authorization and validation step.

For model serving, use an isolated copy of the restored `training/step2` directory. Keep the snapshot's added `run/` metrics folder outside the serving model directory so the runtime matches the training file manifest. Preserve both in the private snapshot.
