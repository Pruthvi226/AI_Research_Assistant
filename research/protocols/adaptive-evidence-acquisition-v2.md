# Adaptive evidence acquisition protocol v2

**Status:** frozen before any held-out test qrels are accessed.
**Date:** 14 December 2026.
**Scope:** offline, paper-level retrieval on the official BEIR SciFact corpus. This protocol does not establish deployment readiness or answer-generation quality.

## Questions and claim boundary

The primary empirical question is whether query-only and post-BM25 features can predict the marginal retrieval-quality gain of an additional sparse retrieval action, and whether that prediction can select actions under an explicit cost constraint. Comparisons include direct action-utility prediction, gain-only, gain-per-cost, uncertainty-penalized, fixed, complexity-threshold, and random policies. This is a domain-specific empirical evaluation of standard routing and uncertainty techniques; no algorithmic novelty is presumed.

Neural dense retrieval and cross-encoder actions are not part of the full-corpus confirmatory experiment because no usable checkpoint or GPU environment was available for a matched full-data run. Their prior 30-query pilot remains development evidence and is reported separately. RQ3 (selective cross-encoder savings), answer sufficiency, and cross-dataset generalization are outside the confirmatory scope of this experiment.

## Data, labels, and split

Use the 5,183-record SciFact corpus and official train qrels only. There are 809 train queries. The deterministic split manifest `research/data_cards/scifact-acquisition-splits-v1.json` assigns 485 query IDs to train, 162 to validation, and 162 to calibration. Groups are formed by shared positive evidence-document IDs or identical normalized query text; groups are assigned intact. Split IDs, source revisions, licenses, and hashes are stored in that manifest. The official 300-query test partition remains sealed until development, policy selection, thresholds, and analysis code are frozen.

Qrels missing for a query-document pair mean unjudged; they are not classifier negatives. For BEIR-style ranking metrics, only explicit positive qrels count as relevant and all other corpus records do not contribute gain. This convention can understate relevance because SciFact judgments are incomplete. Binary relevance is used for nDCG@10, MRR@10, MAP@100, and Recall@k.

## Retrieval actions and costs

Paper records concatenate title and abstract with a newline. Fixed actions are BM25, normalized TF-IDF cosine, reciprocal-rank fusion (RRF; constant 60, top-50 lists), and BM25 followed by TF-IDF reranking of its top 100. A learned initial policy may choose BM25 or TF-IDF from inexpensive query-only features. A post-BM25 policy may stop, run TF-IDF for RRF, or rerank the BM25 top 100. No action's result is available as a feature before that action executes.

Primary cost is observed warm, single-query wall-clock milliseconds on the same process and in-memory indexes. Index build time is measured and reported separately; it is not silently charged per query. Stage-zero feature extraction cost is measured and added to each learned route. Policy cost is the sum of exactly the operations it executes. Report cold index-build cost and amortized totals separately as a sensitivity analysis. The CPU, hardware, Python/library versions, and timing procedure accompany results. Wall time is environment-specific and is not a hardware-independent compute measure.

The sparse action runner uses top-100 retrieval for serving-path timing. Full rankings are retained for offline metric reproducibility. Candidate depth and costs are fixed before held-out evaluation.

## Targets, models, and policy selection

For action `a` at state `s`, target `ΔQ(q,s,a) = Q(s after a) - Q(s)` is computed from paired rankings and nDCG@10. Secondary targets use Recall@10 and MRR@10. The initial-action problem also compares direct action utility `Q(q,a) - λC(q,a)` against marginal-gain prediction relative to the cheapest fixed action selected on validation.

Candidate model families are Ridge regression (MSE), Huber regression, gradient-boosted regression, quantile regression, and logistic improvement classification. Train queries fit model parameters; validation queries alone select features/model hyperparameters, starting action, cost weight λ, uncertainty penalty β, and stopping thresholds. Any resampling uncertainty estimate is fitted from train groups. Calibration queries are reserved for group-level residual calibration and are not used for model/hyperparameter fitting. The selected model and policy are frozen before the test qrels are opened.

Policies compared are: each fixed action; a query-complexity threshold; score-margin/entropy thresholds; direct utility; expected-gain-only; gain/cost; cost-only; uncertainty-penalized `μ - βσ - λC`; group-calibrated lower-bound acquisition; and random policies. Random policies use 100 fixed seeds and preserve selected action frequencies; their assignments are sampled to match observed mean latency. The direct utility ridge operating point is selected on validation from `λ ∈ {0, .01, .02, .05, .1, .2, .4, .8, 1.6, 3.2, 6.4, 12.8}` under mean latency ceilings of 25%, 50%, 75%, and 100% of always-BM25 mean validation latency. The 50% ceiling is the primary budget; other ceilings are sensitivity points. At routing time, action costs are estimated only from training-partition mean action timings; the policy does not probe every candidate action to obtain query-specific costs. Measured query costs are used only for offline evaluation. The marginal policy uses `β ∈ {0, .5, 1, 1.5, 2}` and `λ ∈ {0, .02, .05, .1, .2, .4, .8, 1.6}` as defined in the script. Its hard per-query operation limit is one initial action and, after BM25, at most one additional action. This operation limit and aggregate latency ceilings are reported distinctly; they are not interchangeable.

Uncertainty in the estimated conditional mean and query-level realized gain are distinct. Bootstrap spread across fitted models is treated as a model-instability proxy, not a predictive confidence interval. Group-calibrated residual quantiles can be described as conformal bounds only under exchangeability of independent groups and the specified calibration construction; otherwise they are empirical calibration intervals. The heuristic `μ - βσ` is never described as a guarantee.

## Outcomes and inference

Primary metric is macro query nDCG@10, with average measured milliseconds and action frequency reported jointly. The practical noninferiority margin is 0.01 absolute nDCG@10. A claimed cost saving at preserved quality requires the paired 95% group-bootstrap lower confidence limit for quality difference to exceed -0.01 and a lower measured mean cost than the frozen baseline. A claimed quality improvement at matched cost requires the paired 95% group-bootstrap lower limit for quality difference to exceed zero. Failure of either condition is reported as negative or inconclusive, not reframed by choosing another operating point.

The independent resampling unit is the paper/query connected component from the frozen manifest. Use at least 10,000 paired cluster bootstrap replicates for confirmatory test intervals, plus a paired randomization test, effect sizes, and Holm correction over predeclared primary policy comparisons. Report query count and effective group count. Validation is developmental and not inferential evidence.

## Sealing, reproducibility, and permitted claims

Do not read or evaluate test qrels until: (1) the raw training action file is complete and hashed; (2) model/policy selection and budget grid are saved; (3) this protocol and analysis script are frozen and hashed. Evaluate the test partition once. Do not tune after inspecting test outcomes. Preserve per-query rankings, predictions, action traces, costs, seeds, dependency versions, and checksums.

This study can support conclusions only about SciFact paper retrieval under the declared sparse actions and local CPU timing setup. It cannot establish cross-domain generalization, neural retrieval superiority, evidence sufficiency for generated answers, or independent human validation. Those claims remain blocked pending separate datasets, models, or human judgments.
