# SciFact evidence acquisition: final experiment report

**Date:** 14 December 2026
**Branch:** `upgrade/scientia-4-applied-science-prototype`
**Status:** one frozen official query-partition run completed. A post-run audit found cross-partition evidence-paper overlap, so this is not a fully paper-disjoint generalization estimate. The cost-saving policy also fails the predeclared noninferiority gate. BM25 remains the default.

## Finding

A query-only direct utility router selected among BM25, TF-IDF, and RRF using train-only mean action costs and a validation-selected 50% BM25 latency budget. On 300 official SciFact test queries grouped into 247 within-test evidence-connected units, it reduced mean measured latency by 122.35 ms/query (48.5%) relative to BM25. Its paired nDCG@10 change was **−0.00968**, with a 95% within-test-group bootstrap interval **[−0.02602, +0.00660]**. The lower limit does not exceed the predeclared −0.01 noninferiority margin, so the router **fails noninferiority**. Its realized test mean latency (129.95 ms) also exceeded the 115.16 ms validation ceiling. A post-run audit found 91 positive evidence documents shared by train/test, 46 by validation/test, 44 by calibration/test, and two normalized claim texts shared by train/test; 196 test queries are in components that span development and test. Therefore the 247 test clusters do not repair cross-split dependence, and these intervals are exploratory rather than a fully paper-disjoint generalization estimate. No policy or threshold was changed after the audit.

The uncertainty-calibrated marginal policy achieved nDCG@10 0.64445 at 252.30 ms/query, approximately BM25's 0.64456 at 252.29 ms. Its difference from the direct router was +0.00958 [−0.00665, +0.02581], which is inconclusive. The direct router's +0.00592 difference over a random policy with action frequency and latency matched had interval [−0.00305, +0.01487]. All three paired cluster randomization tests were nonsignificant after Holm correction (adjusted p=0.578). These results do not establish an uncertainty benefit or superiority over random routing.

## Fixed and adaptive outcomes

| Policy | nDCG@10 | Recall@10 | MRR@10 | MAP@100 | Mean latency/query |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 0.64456 | 0.76783 | 0.61023 | 0.60530 | 252.29 ms |
| TF-IDF cosine | 0.61891 | 0.77350 | 0.57675 | 0.57069 | 6.71 ms |
| RRF (BM25 + TF-IDF) | 0.63556 | 0.77517 | 0.59672 | 0.59209 | 258.84 ms |
| BM25 → TF-IDF rerank top 100 | 0.61905 | 0.77350 | 0.57692 | 0.57084 | 253.92 ms |
| Direct utility, validation 50% budget | 0.63488 | — | — | — | 129.95 ms |
| Marginal gain + uncertainty | 0.64445 | — | — | — | 252.30 ms |
| Random, action-frequency/latency matched | 0.62896 | — | — | — | 129.92 ms |

The learned policy selected BM25 for 70 queries, TF-IDF for 163, and RRF for 67; rerank was never selected at the validation-fixed operating point. The aggregate budget is a soft validation target, not a hard per-query runtime cap. Cost and quality varied on the test population.

## Statistical analysis

Primary endpoint: macro query nDCG@10. Noninferiority margin: −0.01 absolute. Within the test partition, the resampling unit was a connected component of queries sharing a positive evidence document or normalized query text. Test size was 300 queries and 247 within-test groups. Intervals use 10,000 paired group bootstrap replicates (seed 42); paired randomization tests flip outcomes at the within-test-group level. Holm correction covers three comparisons. The post-hoc audit shows that this grouping did not enforce independence between train, validation, calibration, and test: 196 test queries lie in source-paper/query components shared across the partitions. Thus the reported intervals and p-values do not account for all fitted-model/test dependence and should be treated as exploratory. See the [split-overlap audit](reports/scifact-acquisition-split-overlap-audit.json).

| Paired comparison | nDCG@10 delta | 95% group bootstrap CI | Randomization p | Holm-adjusted p |
| --- | ---: | ---: | ---: | ---: |
| Direct 50% budget − BM25 | −0.00968 | [−0.02602, +0.00660] | 0.245 | 0.578 |
| Marginal uncertainty − direct | +0.00958 | [−0.00665, +0.02581] | 0.251 | 0.578 |
| Direct − randomized matched control | +0.00592 | [−0.00305, +0.01487] | 0.193 | 0.578 |

Direct-vs-BM25 mean latency difference was −122.35 ms/query (95% grouped interval [−141.20, −104.17]); direct-vs-random matched latency difference was +0.024 ms/query. The primary quality comparison is inconclusive and fails the specified noninferiority condition despite the clear measured latency reduction.

## Protocol and action model

The official train qrels contain 809 judged queries. A deterministic, paper-grouped development manifest assigned 485 train, 162 validation, and 162 calibration queries. Test qrels were not accessed until the development action archive, report, model, policy thresholds, protocol, and evaluation code were frozen in [`adaptive-evidence-acquisition-freeze-v1.json`](protocols/adaptive-evidence-acquisition-freeze-v1.json). The held-out test qrels hash is `0864bb985e0ca2367ba217977e72004d549054b2b06666ed9d4825ac7c21284c`. Grouping was performed separately within train/development and test because test qrels were sealed. The later audit found this was insufficient for a cross-partition paper-disjoint design; the limitation is retained rather than changing the frozen test analysis.

Each document is title followed by abstract. Missing qrels are unjudged. Four action rankings were measured on the same 5,183-document corpus: expanded BM25; TF-IDF cosine; RRF with constant 60 over the top 50 of each ranking; and TF-IDF reranking of BM25's top 100. Index build times are separate from warm query timing. Decision-time action cost estimates are train-only means, so the initial router does not execute all candidate actions to decide. Stage-zero feature extraction is charged to policy cost.

For state `s`, action `a`, query `q`, the supervised marginal target is

`ΔQ(q,s,a) = nDCG@10(q,s after a) − nDCG@10(q,s)`.

Candidate regressors were Ridge, Huber, gradient-boosted Huber, and median quantile gradient boosting; a logistic positive-gain classifier was a comparison. Validation selected gradient-boosted Huber on marginal-target MSE. The post-BM25 score is `μ̂ − βr90 − λC`, where `r90` is a group-level 90th percentile of calibration absolute residuals, `β=0.5`, and `λ=0`. The residual quantile is an empirical calibration penalty. Without exchangeability and monotone-loss guarantees, it is not a formal prediction or risk guarantee.

The direct action-utility comparator predicts absolute nDCG@10 from query-only features and chooses the action maximizing `Q̂ − λ·(training mean action cost / training mean action cost)`. Validation selected `λ=0.01` at the primary aggregate latency ceiling of 50% of always-BM25 validation mean latency; other predeclared ceilings were 25%, 75%, and 100%. The policy is held fixed on test.

## Failure diagnosis and implementation changes

The historical 30-query development router had an nDCG@10 delta of +0.076 over BM25, but its 95% paired interval was [−0.044, +0.192]. It was fit/evaluated with leave-one-query-out on training queries, had no independent validation or calibration set, and incurred 223.4 ms/query versus 19.3 ms for dense retrieval. Its small sample, collinear lexical features, noisy per-action deltas, fixed hand-chosen latency coefficient, and lexical-first execution made its routing utility unstable.

The old BM25/dense benchmark built each index once before the timing loop, so per-query index construction did not explain its sixfold gap. The lexical implementation scanned documents in Python and sorted the corpus for every query, while dense retrieval used FAISS vector search. A postings-based lexical scorer now preserves reference scores and ordering in regression tests. The API separately rebuilt frozen lexical indexes on each request; it now caches indexes by owner, version, and data checksums in a bounded four-entry process-local LRU. Still, BM25 measured 252 ms/query on the full test corpus versus 6.7 ms for TF-IDF. Candidate text normalization is still repeated in the BM25 query path. These times are implementation-specific, not evidence that lexical retrieval is inherently slower.

All indexes were built on one Windows CPU host; there was no CUDA device, usable encoder checkpoint, or active authorized VS Code remote/Kaggle GPU session. The neural baseline from the earlier 30-query pilot is not comparable to the full-corpus test and is kept as historical development evidence. No full-test dense or cross-encoder claim is made.

## Reproducibility and artifacts

- Development action archive: [`scifact-acquisition-development-runs-v1.jsonl.gz`](artifacts/scifact-acquisition-development-runs-v1.jsonl.gz), SHA-256 `1a81c216e5e126f56650e458500b1186d6657f47aa1161893008450598d40acf` (full rankings for all train/validation/calibration queries).
- Held-out action archive: [`scifact-acquisition-test-runs-v1.jsonl.gz`](artifacts/scifact-acquisition-test-runs-v1.jsonl.gz), SHA-256 `fb23f07445e77d738ffd21b451e29a1e4651999642aedb21d88d35790eb6f3ea` (300 valid JSONL rows; full rankings retained).
- Test report and per-query policy predictions: [`scifact-acquisition-test-v1.json`](reports/scifact-acquisition-test-v1.json).
- Post-run partition audit: [`scifact-acquisition-split-overlap-audit.json`](reports/scifact-acquisition-split-overlap-audit.json), produced by `scripts/audit_scifact_acquisition_split_overlap.py`.
- Trained development model bundle: [`scifact-acquisition-development-v1.joblib`](reports/scifact-acquisition-development-v1.joblib); its checksum and selected configurations are embedded in the development report.
- Development report: [`scifact-acquisition-development-v1.json`](reports/scifact-acquisition-development-v1.json).
- Protocol and source/license details: [`adaptive-evidence-acquisition-v2.md`](protocols/adaptive-evidence-acquisition-v2.md), [`scifact-acquisition-splits-v1.json`](data_cards/scifact-acquisition-splits-v1.json).
- Literature review: [`novelty_audit_adaptive_acquisition_v2.md`](novelty_audit_adaptive_acquisition_v2.md).
- Graphs: `manuscript/figures/scifact-acquisition-test-v1-{quality-cost,paired-intervals,latency-distribution}.{svg,png,pdf}`.

The full test retrieval runner produced and closed all 300 ranking rows, then returned a summary-only error because the test manifest lacked a summary-hash field. The gzip archive was verified at 300 rows and evaluated once without rerunning retrieval. A metadata compatibility fix was then added to the runner and test-split helper. The original frozen source hashes remain in the freeze manifest; this post-run fix changes neither scores nor policy decisions.

Local reproduction, after installing [`requirements-adaptive.txt`](requirements-adaptive.txt) and retrieving the public BEIR corpus/query Parquet and qrels files, is:

```powershell
python scripts/prepare_scifact_acquisition_splits.py `
  --corpus .codex-test/research/scifact/corpus.parquet `
  --queries .codex-test/research/scifact/queries.parquet `
  --train-qrels .codex-test/datasets/scifact-train-qrels.tsv `
  --output research/data_cards/scifact-acquisition-splits-v1.json
python scripts/run_scifact_sparse_actions.py `
  --corpus .codex-test/research/scifact/corpus.parquet `
  --queries .codex-test/research/scifact/queries.parquet `
  --train-qrels .codex-test/datasets/scifact-train-qrels.tsv `
  --split-manifest research/data_cards/scifact-acquisition-splits-v1.json `
  --output .codex-test/research/scifact/acquisition-dev-runs.jsonl.gz
python scripts/evaluate_scifact_acquisition_policy.py `
  --input .codex-test/research/scifact/acquisition-dev-runs.jsonl.gz `
  --output research/reports/scifact-acquisition-development-v1.json
python scripts/freeze_scifact_acquisition.py `
  --raw .codex-test/research/scifact/acquisition-dev-runs.jsonl.gz `
  --raw-summary .codex-test/research/scifact/acquisition-dev-runs.jsonl.summary.json `
  --development-report research/reports/scifact-acquisition-development-v1.json `
  --model research/reports/scifact-acquisition-development-v1.joblib
# Only after the freeze step, retrieve official test.tsv from BeIR/scifact-qrels.
python scripts/prepare_scifact_test_splits.py `
  --corpus .codex-test/research/scifact/corpus.parquet `
  --queries .codex-test/research/scifact/queries.parquet `
  --test-qrels .codex-test/datasets/scifact-test-qrels.tsv `
  --output .codex-test/research/scifact/scifact-test-manifest.json
python scripts/run_scifact_sparse_actions.py `
  --corpus .codex-test/research/scifact/corpus.parquet `
  --queries .codex-test/research/scifact/queries.parquet `
  --train-qrels .codex-test/datasets/scifact-test-qrels.tsv `
  --split-manifest .codex-test/research/scifact/scifact-test-manifest.json `
  --output .codex-test/research/scifact/acquisition-test-runs.jsonl.gz
python scripts/evaluate_scifact_acquisition_test.py `
  --input .codex-test/research/scifact/acquisition-test-runs.jsonl.gz `
  --model research/reports/scifact-acquisition-development-v1.joblib `
  --test-manifest .codex-test/research/scifact/scifact-test-manifest.json `
  --output research/reports/scifact-acquisition-test-v1.json
python scripts/audit_scifact_acquisition_split_overlap.py `
  --train-qrels .codex-test/datasets/scifact-train-qrels.tsv `
  --test-qrels .codex-test/datasets/scifact-test-qrels.tsv `
  --queries .codex-test/research/scifact/queries.parquet `
  --development-manifest research/data_cards/scifact-acquisition-splits-v1.json `
  --test-manifest .codex-test/research/scifact/scifact-test-manifest.json `
  --output research/reports/scifact-acquisition-split-overlap-audit.json
```

## Research-question disposition

| Question | Result |
| --- | --- |
| RQ1: marginal gains vs direct utility at matched budget | PARTIAL / INCONCLUSIVE. Held-out marginal and direct policies differ in realized cost; direct vs frequency/cost-matched random is inconclusive. No strict matched-cost marginal advantage is shown. |
| RQ2: uncertainty improves over expected-gain routing | PARTIAL / INCONCLUSIVE. The conservative policy is not statistically separable from direct utility, and a separate frozen expected-gain endpoint was not reported confirmatorily. |
| RQ3: selective cross-encoder preserves quality while reducing compute | BLOCKED_EXTERNAL for this full-corpus protocol. No matched encoder checkpoint/GPU run; the earlier 30-query selective reranker failed to improve RRF. |
| RQ4: evidence sufficiency reduces unsupported answers | NOT TESTED here. Existing QA benchmarks and automated diagnostics do not provide independent factuality/human sufficiency labels. |
| RQ5: cross-domain generalization | BLOCKED_EXTERNAL. Only SciFact retrieval was evaluated. |

## Internal scientific review

**Originality:** The combination of marginal gain, uncertainty penalties, and cost-aware selection is standard and has close prior art in adaptive retrieval, budgeted evidence selection, bandit routing, and conformal risk control. The study supports no algorithmic novelty claim.
**Method:** Leakage controls and group splits are explicit, but the query-connected components are an imperfect proxy for independent source papers. Calibration groups are modest and do not automatically satisfy exchangeability. Action costs are local wall times.
**Evidence:** The official held-out run and paired intervals are stronger than the earlier 30-query replay, yet one dataset, missing dense baselines, incomplete judgments, and failure of the predeclared noninferiority criterion prevent a positive efficacy claim.
**Baseline fairness:** Sparse actions share corpus, hardware, and warm indexes; all selected path costs include feature extraction. Neural actions are absent from the full-corpus comparison, so no statement should compare their held-out quality or speed.
**Statistics:** Group bootstrap and randomization tests use 247 connected clusters within the test partition; these are not independent of development because the post-hoc audit found cross-partition overlap. The adjustment is over three comparisons. Intervals and p-values are exploratory. The direct-vs-BM25 result is negative/inconclusive, not a pass.
**Reproducibility:** Local source IDs, split manifests, full ranking archives, SHA-256, dependencies, and model bundle are retained. Test archive generation ended with a metadata-only error after all rows were closed; this is disclosed. A fresh Kaggle restore was unavailable.
**Review status:** This is an internal AI-assisted critique, not independent peer review or human evaluation.

## Acceptance matrix

| Gate | Status | Evidence |
| --- | --- | --- |
| S1 novelty audit (20+ relevant works) | PASS | Focused review includes 25 linked papers/methods and a detailed closest-method comparison; not exhaustive. |
| S2 mathematical formulation and implementation | PARTIAL | Marginal/direct models and offline policies implemented; no supported superiority or API promotion. |
| S3 leakage-controlled protocol frozen | PARTIAL | Protocol and thresholds were frozen before test qrels access, but post-run auditing found positive paper/query overlap across train, validation, calibration, and test; full cross-partition group independence was not achieved. |
| S4 held-out benchmark | PARTIAL | 300 official test queries and one frozen action run; post-run audit found positive evidence-paper overlap across development/test partitions. |
| S5 strong fixed/adaptive baselines | PARTIAL | BM25, TF-IDF, RRF, rerank, direct utility, uncertainty, and random controls; no full test dense/cross-encoder or complete literature competitor replication. |
| S6 matched-budget comparison | PARTIAL | Direct-vs-random action-frequency and measured-cost control completed; direct selected policy exceeded its validation mean-latency ceiling on test; no strict marginal-vs-direct matched-cost result. |
| S7 statistical inference | PARTIAL | 10,000 within-test-group bootstrap, randomization, Holm correction; post-hoc cross-split overlap means the independence assumptions are not fully met. Direct policy also fails noninferiority. |
| S8 ablation/sensitivity | PARTIAL | Model families, fixed actions, and four validation budget ceilings compared; no power/learning-curve or comprehensive feature ablation. |
| S9 cross-dataset generalization | BLOCKED_EXTERNAL | No second retrieval dataset evaluated under this protocol. |
| S10 claim verification scope | PARTIAL | Existing SciFact-Open support/contradiction reports; no true-neutral/open-world test or human validation. |
| S11 QA calibration/selective QA | PARTIAL | Existing QASPER metrics and zero-threshold NLI gate; no new calibrated unsupported-answer result. |
| S12 reproducibility/checkpoint recovery | PARTIAL | Hashes, full train/validation/calibration/test ranking archives, scripts, environment pins, and model bundle are versioned. No fresh Kaggle checkpoint recovery. |
| S13 manuscript updated | PASS | Markdown manuscript updated; PDF generated with this report package. |
| S14 prototype regression tests | PASS | 83 backend tests passed, 3 skipped, 12 subtests passed. |
| S15 superiority assessed honestly | PASS | Direct route fails noninferiority; uncertainty and random comparisons are inconclusive; BM25 retained as default. |
| S16 independent human evaluation | BLOCKED_EXTERNAL | No independent human labels available. |
| Deployment | NOT_IN_SCOPE | No deployment performed. |
