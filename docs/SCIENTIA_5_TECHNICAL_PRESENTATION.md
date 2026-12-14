# Scientia AI 5.0: GPU retrieval diagnostic

**Suggested defense length:** 7 minutes. This is a development-only result; do not present it as a test-set improvement.

## Slide 1 — Question

Can a small learned ranker improve the ordering of a candidate set assembled from lexical and dense retrievers? The session goal was a reproducible GPU-trained experiment on available hardware, with explicit label boundaries and negative findings.

## Slide 2 — Data boundary and baselines

ArguAna includes 1,406 queries and 8,674 documents. This continuation used the prior grouped manifest's 844 training and 211 validation queries. New code restricts qrels/ranking outcomes to these IDs. It excludes calibration and test labels. The existing split was formed retrospectively using qrel-linked groups, and validation had prior action-selection use. Fixed references are TF-IDF and simple fusion over expanded BM25, TF-IDF, and frozen MiniLM.

## Slide 3 — Model and GPU run

Scientia-EAR is a 12→32→16→1 FP32 MLP with 961 trainable parameters and pairwise RankNet softplus loss. It combines existing retriever scores/ranks with term-coverage signals. CuPy custom backpropagation trained three seeds on an RTX 3050 (6 GB). CUDA finite-difference probes passed with relative errors below 0.05%. This is a compact GPU training demonstration, not a transformer.

## Slide 4 — Result

| Validation model | nDCG@10 |
| --- | ---: |
| TF-IDF | 0.5580 |
| Simple base fusion | 0.5665 |
| Residual MLP, 3-seed mean ± SD | 0.5507 ± 0.0224 |
| Direct learned fusion, 3-seed mean ± SD | 0.5284 ± 0.0223 |

The paired interval for mean residual minus base fusion is [−0.0380, +0.0062]. This interval is exploratory; it is not an untouched validation result. The rank-50 proxy-negative sensitivity score is 0.5224 ± 0.0508.

![Validation development comparison](../research/manuscript/figures/scientia-ear-development.svg)

## Slide 5 — Interpretation and prior art

The model does not improve over fixed fusion in this sample. Pairwise neural ranking, hybrid retrieval, dense encoders, late interaction, and sparse expansion are established directions. This project makes no algorithmic novelty claim, no evidence-reasoning claim, and no cross-domain claim. Unjudged candidates used as proxy negatives can be false negatives; the sensitivity run illustrates that concern. Candidate generation also misses a few known relevant documents.

## Slide 6 — Decision

Keep the model as a reproducible local diagnostic. Do not promote it. BM25 remains the application default. The prior ArguAna test and all calibration/test qrels were excluded from this continuation. Independent evaluation, labels, and fresh external checkpoint access remain open. No deployment was attempted.

## 30-minute technical defense

| Time | Topic | Evidence |
| --- | --- | --- |
| 0–2 min | Problem and research question | Scientific retrieval quality, evidence traceability, and compute cost. |
| 2–5 min | Prior art / gap | RankNet, LambdaRank/MART, DPR, E5, BGE, Contriever, SPLADE, ColBERT and adaptive retrieval already cover the core method families. |
| 5–9 min | Data and leakage | SciFact overlap audit; retrospective qrel-grouped ArguAna; NFCorpus no-test blocker; previously observed QASPER/SciFact-Open tests. |
| 9–13 min | Mathematical formulation | BM25/cosine/RRF; pairwise RankNet; residual score; nDCG and paired inference. |
| 13–17 min | GPU and training | RTX 3050, CuPy MLP and gradient evidence; explicitly distinguish this from blocked transformer fine-tuning. |
| 17–21 min | Results | SciFact failed NI; ArguAna fallback tied TF-IDF; EAR validation below fixed fusion. Include split, population and uncertainty for each. |
| 21–24 min | Verify, QA, UQ and MM | Historical measurements and their label/coverage limitations; no unsupported human-review claim. |
| 24–27 min | Prototype and serving | FastAPI/React/Postgres/pgvector, model registry, CPU fallback, passing local suites, current ONNX CUDA DLL issue. |
| 27–29 min | Failure analysis and next study | Candidate recall, proxy-negative sensitivity, independent labels, Python 3.12 CUDA environment. |
| 29–30 min | Decision / questions | Baseline retained; no superiority or novelty claim. |

## Verified resume bullets

- Evaluated the SciFact adaptive router on 300 official test queries: mean CPU latency fell 48.5%, but nDCG@10 changed −0.00968 (95% grouped interval [−0.02602, +0.00660]) and missed the prespecified −0.01 noninferiority gate.
- Compared seven retrieval actions on a retrospective 140-query/group ArguAna partition; TF-IDF reached nDCG@10 0.5360 at 47.31 ms/query and the calibration fallback selected it for every test query.
- Trained and gradient-checked a three-seed 961-parameter pairwise MLP on RTX 3050 with CuPy; development nDCG@10 was 0.5507 ± 0.0224 versus fixed fusion 0.5665, so it was not promoted.
- Ran local project checks: backend 86 passed, 3 skipped, 16 subtests; frontend 7 passed with lint and production build clean.

## References

- RankNet: Burges et al., [Learning to Rank using Gradient Descent](https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/).
- BEIR: Thakur et al., [Heterogeneous benchmark for zero-shot IR evaluation](https://arxiv.org/abs/2104.08663).
- DPR: Karpukhin et al., [Dense Passage Retrieval](https://aclanthology.org/2020.emnlp-main.550/).
- ColBERT: Khattab and Zaharia, [late interaction retrieval](https://arxiv.org/abs/2004.12832).
- SPLADE: Formal et al., [sparse lexical expansion](https://arxiv.org/abs/2107.05720).
- Contriever: Izacard et al., [unsupervised dense retrieval](https://arxiv.org/abs/2112.09118).
