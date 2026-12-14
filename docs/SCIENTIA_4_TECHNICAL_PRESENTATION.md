# Scientia AI: technical interview presentation

**Suggested length:** 5 minutes. Use verified project measurements and state the limits plainly.

## Slide 1 — The problem

Scientific QA needs useful evidence, source traceability, and a way to abstain when support is weak. A retrieval system also needs to control compute cost. The research question asks whether the system should choose a retrieval path per query.

## Slide 2 — The application

React research workspace; authenticated FastAPI API; owner-scoped documents and corpora; SQLite and PostgreSQL profiles; keyless BM25 plus extractive QA; optional local neural model registry with checksum verification and fallback.

## Slide 3 — Evaluation design

Use official QASPER splits, paper-screened SciFact cohorts, and a rights-reviewed PMC figure gallery. Preserve source hashes and model revisions. Compare fixed methods on shared populations. Bootstrap at the paper level when papers are the independent unit. Keep unjudged evidence unlabeled.

## Slide 4 — Results that matter

- QASPER official test: grounded generation reached Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage. Extraction scored 0.115/0.194 at 97.9% coverage.
- Three DeBERTa seeds reached SciFact-Open cited macro F1 0.713–0.741 on support/contradiction pairs.
- On a nine-query, thirteen-figure pilot, caption BM25 MRR was 0.962 and dense caption MRR was 1.000. This is exploratory.
- Full-corpus SciFact test: 300 queries over 5,183 abstracts. The validation-selected router cut mean latency 48.5%, but nDCG@10 fell by 0.0097 (95% within-test-group CI −0.0260 to +0.0066); the predeclared −0.01 noninferiority test failed. A post-run cross-partition overlap audit makes this inference exploratory.

## Slide 5 — Negative and inconclusive evidence

The 50% validation budget was 115 ms/query; the router measured 130 ms on test and missed that ceiling. Its quality difference from BM25 had an interval crossing the noninferiority margin, and comparisons to the uncertainty policy and matched random control were inconclusive. RRF and TF-IDF reranking did not improve BM25 on test. The old 30-query LOO pilot was training-only. No quality-cost superiority or selective cross-encoder result is established.

## Slide 6 — Transfer to an application

Versioned corpora, saved manifests, source IDs, owner checks, bounded inference, CPU fallback, separate training jobs, and opt-in model promotion make experiments inspectable. Local PostgreSQL migration and backup tests exist. Hosted capacity and production recovery remain unverified.

## Slide 7 — What the study establishes

The protocol and thresholds were frozen before test-qrels access; all 300 test queries were evaluated once with 10,000 bootstrap resamples over within-test evidence-connected groups. A post-run audit found 91 positive evidence documents shared train/test, 46 validation/test, 44 calibration/test, and 196 test queries in cross-partition components. Inference is exploratory, not a paper-disjoint generalization estimate. Inverted-index BM25 preserves legacy ranking in regression checks, and frozen per-owner indexes are cached. The new router is not promoted. Next, obtain a second scientific retrieval dataset and independent evidence judgments, then re-test under a globally disjoint, pre-registered protocol.

## Slide 8 — Close

Scientia is a working research engineering prototype with retrieval, NLI, QA, and small multimodal evaluations. BM25 remains the default. Scientific superiority, cross-domain generalization, independent human review, and hosted deployment remain open. No publication or production claim is made.

## Supplemental grouped external result

A later BEIR ArguAna study evaluated seven actions on 1,406 queries and an 8,674-document corpus. It used CUDA on an RTX 3050 for neural inference and CuPy dense scoring. The qrels-informed global grouping assigned 140 queries to 140 held-out groups, making this a retrospective grouped partition rather than the official untouched test. Validation selected TF-IDF; the predeclared calibration fallback used it on every test query. TF-IDF achieved nDCG@10 0.5360 at 47.31 ms/query, so the selected policy exactly tied the fixed reference and showed no adaptive benefit. The train-adapted MiniLM projection scored 0.2887 nDCG@10. NFCorpus could not support the global split: 3,214/3,237 queries formed one evidence-connected component, leaving no test queries. See the [study card](../research/data_cards/ARGUANA_EXTERNAL_RETRIEVAL_V1.md) and [blocker report](../research/reports/nfcorpus-grouping-blocker.md).
