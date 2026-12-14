# Adaptive retrieval and selective reranking: first measured prototype

> **Historical pilot.** The 30-query results below are preserved as the original development record. A later 809-query grouped development study and single 300-query held-out evaluation supersede the promotion conclusion; see [the final SciFact acquisition report](../research/SCIFACT_ACQUISITION_FINAL.md). The held-out direct router failed noninferiority and BM25 remains the default.

## Status and scope

This is an implemented, cost-aware linear utility router integrated into the
authenticated Research Lab retrieval endpoint and UI. The first model was fit
on 30 selected SciFact **training** queries using outcomes from the repository's
paired BM25, dense, RRF, and cross-encoder comparison. Leave-one-query-out (LOO)
evaluation refit the router without each scored query. This is development
evidence; it is not a held-out test result and does not establish generalization.

The public BEIR SciFact corpus and query parquet files were cached locally for
feature reconstruction. Their SHA-256 values, the frozen 1,000-record pilot
selection, source report checksums, query IDs, measured per-action quality and
latency, and generated features are retained in
[`adaptive-router-train-rows.json`](../research/reports/adaptive-router-train-rows.json).
The source comparison is the earlier 30-query train-pilot report. Data terms and
attribution are described in [`SCIFACT_PILOT.md`](../research/data_cards/SCIFACT_PILOT.md).

## Current grouped development study

### ArguAna grouped GPU study

A separate BEIR ArguAna evaluation now provides the first grouped external result for the routing hypothesis. It used a frozen 60/15/15/10 group split with 844/211/211/140 queries, CUDA inference on an RTX 3050, and 140 distinct held-out groups. Since qrels were used to construct the global groups, this is a retrospective grouped partition, not a pristine official test. Validation chose TF-IDF (nDCG@10 0.5580); the calibration residual check triggered the predeclared fixed-reference fallback. On test, TF-IDF reached nDCG@10 0.5360 at 47.31 ms/query. The selected policy always called TF-IDF, so it had exactly the same result and cost and offered no adaptive benefit. Dense, RRF, cross-encoder, and train-adapted dense variants did not surpass TF-IDF; the adapter scored 0.2887 nDCG@10. The full methods, uncertainty intervals, and GPU setup costs are in the [ArguAna study card](../research/data_cards/ARGUANA_EXTERNAL_RETRIEVAL_V1.md).

The previously frozen NFCorpus design could not supply an independent test: 3,214 of 3,237 queries collapse into one evidence-connected component, leaving zero test queries. No NFCorpus ranking metrics were computed. See the [grouping blocker report](../research/reports/nfcorpus-grouping-blocker.md).

The ArguAna GPU latency values are a separate hardware condition from the SciFact CPU study below and must not be compared as if hardware were the same.

## Earlier pilot policy

For query state `s`, action `a` and measured per-query latency `C`, the fitted
utility target is `U(q,a) = nDCG@10(q,a) - 0.0001 * C(q,a)`, with latency in
milliseconds. The coefficient is fixed for this first exploratory replay; it
was not selected on an independent validation set. The model uses ridge utility regression over lexical-stage
features only: query length/specificity, scientific-term count, top BM25 score,
score margin, normalized score entropy, lexical coverage, candidate diversity,
and a fixed action-cost prior. The runtime never supplies dense scores or
retrieval disagreement to the stage-one model. If the selected neural path is
not ready, the API returns BM25 results and records the requested action and
fallback reason.

The API supports `variant: "adaptive"`; the Research Lab UI exposes this policy
beside the BM25 baseline. It reports requested/selected action, predicted
utilities, fallback reason, routing features, per-stage latency, reranking
decision, and whether evidence sufficiency has actually been validated. At
present that sufficiency field correctly reports `unvalidated`.

## Static paired action comparison

The following are the existing measured four-way comparison results on the same
30 training-pilot queries. Latency is warm CPU per query; model/index loading
was excluded by the source experiment. CIs are paired query bootstrap intervals
for the nDCG@10 difference from BM25 (2,000 resamples, seed 42).

| Action | nDCG@10 | MRR@10 | Recall@10 | Recall@50 | Mean ms | P50 ms | P95 ms | 95% CI for nDCG delta vs BM25 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| BM25 | 0.616 | 0.567 | 0.767 | 0.867 | 121.3 | 111.7 | 246.1 | reference |
| Dense | 0.705 | 0.652 | 0.867 | 0.933 | 19.3 | 18.8 | 28.4 | [-0.061, 0.234] |
| RRF hybrid | 0.675 | 0.593 | 0.933 | 1.000 | 140.7 | 131.4 | 273.8 | [-0.021, 0.138] |
| RRF + cross-encoder | 0.738 | 0.687 | 0.900 | 1.000 | 1670.8 | 1631.6 | 2019.4 | [-0.012, 0.276] |

The three non-baseline intervals include zero. Dense has the best mean quality
per observed millisecond on this sample; hybrid has the highest Recall@10; and
always reranking has the highest mean nDCG@10 but about 13.8x BM25 latency. The
sample does not establish that these differences will repeat.

## Learned policy result

The single deterministic ridge model fit on all 30 train rows is packaged at
[`adaptive-router-v1.json`](../backend/research_lab/models/adaptive-router-v1.json)
with a checksum. LOO action choices were BM25 5, dense 18, RRF 4, and
RRF-rerank 3. LOO mean nDCG@10 was 0.692, MRR@10 0.646, Recall@10 0.833,
Recall@50 0.967, and latency 223.4 ms. Against BM25, the paired nDCG@10 delta
was +0.076 with 95% CI [-0.044, 0.192]. This result is inconclusive. It does
not beat the dense baseline on mean nDCG or latency in this replay.

At query-upgrade caps of 10%, 25%, 50%, 75%, and 100%, the LOO learned router
selected respectively 3, 8, 15, 22, and 25 positive-predicted upgrades. On the
same queries, the matched random control used the same query count and the same
selected-action mix. The learned route scored nDCG@10 0.608, 0.596, 0.646,
0.679, and 0.692; the matched random control scored 0.637, 0.687, 0.583, 0.596,
and 0.723. Neither policy consistently wins. Margin and entropy heuristics are
also reported in the raw evaluation artifact.

## Selective reranking

The stage-one learned utility difference between `RRF + rerank` and `RRF` is
used as a selective gate: only positive predicted increments are reranked, up
to the requested call cap. With budgets of 10%, 25%, 50%, 75%, and 100%, the
gate made 3, 8, 10, 10, and 10 cross-encoder calls. Its nDCG@10 was 0.650,
0.636, 0.637, 0.637, and 0.637, against all-query RRF at 0.675. The gate
therefore failed to improve the baseline on this development sample. Matched
random, BM25-margin, and lexical-entropy call selections are included in the
raw artifact. Always-on cross-encoder reranking remains the best mean-quality
static method, at a much higher measured latency.

This first gate is a real policy execution, but its benefit estimates come from
small train-set action outcomes. There is no independent calibration partition,
no external held-out estimate, and no convincing reason to promote it as a
reliability improvement. Operators should treat it as an experimental mode.

## Figures and reproducibility

These SVG plots are generated from the evaluation JSON, not hand-authored or
simulated:

- [Quality versus latency](../research/manuscript/figures/adaptive-router-pareto.svg)
- [Reranking budget curve](../research/manuscript/figures/adaptive-rerank-budget.svg)
- [LOO action counts](../research/manuscript/figures/adaptive-router-actions.svg)

Rebuild the local benchmark inputs after installing `pyarrow` in the research
environment, then run:

```powershell
python scripts/prepare_adaptive_router_rows.py `
  --report research/reports/m2-retrieval-comparison.json `
  --baseline research/reports/m1-scifact-pilot.json `
  --corpus .codex-test/research/scifact/corpus.parquet `
  --queries .codex-test/research/scifact/queries.parquet `
  --output research/reports/adaptive-router-train-rows.json
python scripts/train_adaptive_router.py `
  --input research/reports/adaptive-router-train-rows.json `
  --output backend/research_lab/models/adaptive-router-v1.json `
  --lambda-cost 0.0001
python scripts/evaluate_adaptive_router.py `
  --input research/reports/adaptive-router-train-rows.json `
  --output research/reports/adaptive-router-train-evaluation.json
python scripts/render_adaptive_router_figures.py `
  --input research/reports/adaptive-router-train-evaluation.json `
  --output-dir research/manuscript/figures
```

## Research interpretation and remaining gates

Ridge utility regression was selected as the first low-complexity learned policy.
No logistic action classifier, boosted tree or MLP was compared. This is a
standard cost-sensitive routing formulation, not a novelty claim. The code
does not yet provide a validation-fitted calibration threshold, neural
disagreement features in the rerank gate, additional evidence acquisition, or
an independently labeled sufficiency/abstention decision. The underlying
30-query pilot is small and selected from the official training split. Obtain
paper-disjoint validation and held-out queries, rerun each action in a single
controlled session with cold and warm timings, and conduct independent review
before promoting this policy.
