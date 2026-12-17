# Scientia AI recovery audit

Audit date 28 November 2026. Recovered source at `4a77f350b3526cdc8e233e89a1ee0634d74ba680` on the GitHub upgrade branch. GitHub main remains at `698e2cdc`. The local worktree was clean at recovery. The ref, reflog, stash, worktree and unreachable-object audit found no additional Scientia work. GitHub listed no release, tags, pull requests, or Actions artifacts.

## Available evidence

- M0–M2 acceptance is recorded within the scope described in [upgrade status](docs/upgrade/STATUS.md). M3 remains open. The last verified update added caption filtering and reopened saved figures in a real Flask/Chromium workflow.
- [Tracked reports](research/reports) preserve M1 retrieval, M2 neural runs including checkpoint-resume comparison and official QASPER dev, and M3 SciFact lexical claim classification. The tracked full QASPER dev scores are Answer F1 0.112984, Evidence F1 0.179162, and coverage 0.970149.
- Recovered data consists of the tracked authored fixtures, public source manifests and selection metadata. Kaggle inputs were empty. No matching raw research corpus, optimizer state, or model weights were found in the workspace, available caches or mounted datasets.
- Kaggle listed 11 account notebooks. The latest saved output listings showed no matching artifacts. Older listings exposed unrelated object-detection and VGG16 artifacts. The owned datasets listed were unrelated image datasets. The tracked setup notebook had saved cell outputs. The current virtual source did not parse as a notebook.
- The session has two Tesla T4 GPUs with 15,360 MiB apiece, approximately 20 GB of free workspace storage, Python 3.13.16, Node 22.23.4, PyTorch 2.11.0+cu130, Transformers 5.20.2, and Datasets 4.8.5.

## Historical results supplied with the recovery request

These values are recorded as reported by the user. Original run manifests, denominators, held-out split IDs and weights for these particular measurements were not recovered.

| Experiment | Reported result |
| --- | --- |
| Paper-disjoint SciFact BM25 | 0.806 nDCG@10 |
| Frozen RRF | 0.833 nDCG@10 |
| Retrieval improvement 95% CI | −0.006 to +0.060 |
| Frozen NLI | 0.471 macro F1 |
| Fine-tuned DeBERTa, cited evidence | 0.655 macro F1 |
| Fine-tuned DeBERTa, retrieved evidence | 0.578 macro F1 |
| QASPER | 0.166 Answer F1, 0.291 Evidence F1, 60.2% coverage |
| Caption BM25 | 0.949 Recall@5 |
| OCR | 0.468 Recall@5 |
| SigLIP | 0.063 Recall@5 |
| ColQwen2 | 0.063 Recall@5 |
| DBpedia indexing | 1 million records in approximately 7 minutes |
| Authenticated search | 2.47 s p95 at concurrency four |

## Resume

```sh
git fetch origin
git switch upgrade/scientia-3-foundation
git merge --ff-only origin/upgrade/scientia-3-foundation
python -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements_docker.txt
python scripts/upgrade_baseline.py verify
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Use [M2 commands](docs/upgrade/M2.md) and its data cards to reproduce a tracked training or evaluation when downstream work requires it. Reconstructed weights require matching checksums before claiming equivalence. Reconstruct the later runs only if their original protocols become available or they are required for an outstanding gate. Start M3.1 by verifying document and figure rights, then freeze paper-disjoint partitions and judgments before scoring.

Verified source and reports persist on GitHub. Private artifact persistence requires an approved destination and a checksum-verified separate-session restore. No matching private artifact destination was identified in the audit.

## Portfolio closure recheck

The closure verified the remote upgrade ref, local reflog and stash, GitHub Actions artifact count, available cache and mounted locations, and the version-specific manifests for private Kaggle versions 1–9. The current snapshot restored all 83 files. The offline serving registry then verified the recovered MiniLM model's 11 listed artifacts. No original DeBERTa, calibrated QA, million-record or historical retrieval run package was identified. Earlier QASPER development and claim baselines remain distinct, tracked experiments. [Closure report](FINAL_PROJECT_REPORT.md)
