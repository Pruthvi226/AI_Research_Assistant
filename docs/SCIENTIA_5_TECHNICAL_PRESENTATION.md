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

## References

- RankNet: Burges et al., [Learning to Rank using Gradient Descent](https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/).
- BEIR: Thakur et al., [Heterogeneous benchmark for zero-shot IR evaluation](https://arxiv.org/abs/2104.08663).
- DPR: Karpukhin et al., [Dense Passage Retrieval](https://aclanthology.org/2020.emnlp-main.550/).
- ColBERT: Khattab and Zaharia, [late interaction retrieval](https://arxiv.org/abs/2004.12832).
- SPLADE: Formal et al., [sparse lexical expansion](https://arxiv.org/abs/2107.05720).
- Contriever: Izacard et al., [unsupervised dense retrieval](https://arxiv.org/abs/2112.09118).
