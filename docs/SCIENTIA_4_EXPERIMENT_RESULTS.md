# Scientia AI 4.0 experiment results

## Evidence policy

Every value below comes from a tracked report or a regression run in this workspace. The branch's historical Kaggle and loopback reports are attributed to their original run records. The local test results in the last section were observed during this workspace session. No metrics were generated from mock predictions.

## Scientific evaluations

| Dataset / task | Method | Population and result | Main caveat |
| --- | --- | --- | --- |
| QASPER official test, QA | Extraction | 1,451 questions; Answer F1 0.115; Evidence F1 0.194; coverage 97.9% | Reference agreement; extraction is weak on abstractive and boolean items |
| QASPER official test, QA | Evidence-grounded generation | Answer F1 0.233; Evidence F1 0.289; coverage 89.2% | No independent human factuality judgment |
| QASPER official test, QA | Generation at shared mask | 87.5% mask; Answer F1 0.233, Evidence F1 0.297; extraction 0.130/0.218 | NLI gate selected threshold zero on calibration and changed no outputs |
| SciFact dev, claim verification | Fine-tuned DeBERTa seeds 13/29/41 | Macro F1 0.693 / 0.671 / 0.681 | Previously evaluated dev cohort; do not call a final test result |
| SciFact-Open judged evidence, claim verification | Fine-tuned DeBERTa seeds 13/29/41 | Cited macro F1 0.713 / 0.741 / 0.725; retrieved known-evidence macro F1 0.796 / 0.802 / 0.783 | Two judged classes only, pooled gallery; no true-neutral recall or full-corpus result |
| PMC matched gallery | Caption BM25 / dense caption / OCR BM25 / CLIP / equal RRF | Hit@1: 0.923 / 1.000 / 0.308 / 0.615 / 0.769. MRR: 0.962 / 1.000 / 0.417 / 0.753 / 0.885. | 13 figures, five papers, nine caption-informed queries; exploratory |
| MuLMS published association diagnostic | Caption BM25 / dense caption | Hit@5 0.868 / 0.934; paired 95% interval on difference 0.000–0.145 | 76 queries, 43 candidates; unlisted pairs are unjudged; no paper-cluster correction |

Full confusion matrices, per-class scores, splits, checksums, and per-query scores are in [`LEVEL_B_FINAL_REPORT.md`](../LEVEL_B_FINAL_REPORT.md) and the corresponding JSON files under [`research/reports`](../research/reports).

## Engineering verification in this workspace

| Check | Result |
| --- | --- |
| Backend verification on upgraded branch | 79 tests passed, 3 skipped; four API smoke endpoints returned 200 |
| Skip reasons | Tesseract is not installed; Windows symlink privilege is unavailable |
| Frontend unit tests | 7 passed |
| ESLint | Passed with zero warnings |
| Vite production build | Passed |
| npm audit after lockfile repair | Zero known vulnerabilities reported |
| Local Docker / Compose | Not run; Docker CLI/daemon is unavailable in this environment |
| Hosted GitHub CI | Not run for this branch; branch has not been pushed |

## Negative results and non-results

Tiny fine-tuning reduced nDCG relative to frozen RRF in the earlier 30-query retrieval pilot, and the paired intervals spanned zero. Lexical temperature scaling worsened Brier score (0.6436 to 0.6662) and ECE (0.0483 to 0.0826) in the paper-disjoint SciFact diagnostic. The QASPER NLI cutoff selected zero and did not change test predictions. These results do not support promoting a calibration gate or adaptive router.

H1 and H3 remain untested because there is no policy learned over retrieval actions and no matched-cost selective-reranking evaluation. H4 remains exploratory. Production capacity at 1k/10k/100k, hosted inference, 100k document retrieval, and end-to-end private deployment have not been measured here.
