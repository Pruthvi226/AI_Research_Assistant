# Scientia AI 5.0: GPU retrieval diagnostic

**Suggested defense length:** 7 minutes. This is a development-only result; do not present it as a test-set improvement.

## Slide 1 — Question

Can a small learned ranker improve the ordering of a candidate set assembled from lexical and dense retrievers? The session goal was a reproducible GPU-trained experiment on available hardware, with explicit label boundaries and negative findings.

## Slide 2 — Data boundary and baselines

ArguAna includes 1,406 queries and 8,674 documents. This continuation used the prior grouped manifest's 844 training and 211 validation queries. New code restricts qrels/ranking outcomes to these IDs. It excludes calibration and test labels. The existing split was formed retrospectively using qrel-linked groups, and validation had prior action-selection use. Fixed references are TF-IDF and simple fusion over expanded BM25, TF-IDF, and frozen MiniLM.

## Slide 3 — Model and GPU run

Scientia-EAR is a 12-32-16-1 FP32 MLP with 961 trainable parameters and pairwise RankNet loss; three CuPy seeds ran on the RTX 3050. In a later bounded training request, a separate two-layer, 128-dimensional Transformer bi-encoder trained from random initialization on the same GPU. CuPy custom backward and Adam completed 540 updates; nine finite-difference probes had maximum relative error 0.00150. Peak process RSS was 0.78 GB and the CuPy pool reserved 0.42 GB, within the 20 GiB process cap. No pretrained weights were loaded.

## Slide 4 — Result

| Validation model | nDCG@10 |
| --- | ---: |
| TF-IDF | 0.5580 |
| Simple base fusion | 0.5665 |
| Residual MLP, 3-seed mean ± SD | 0.5507 ± 0.0224 |
| Direct learned fusion, 3-seed mean ± SD | 0.5284 ± 0.0223 |

The paired interval for mean residual minus base fusion is [−0.0380, +0.0062]. This interval is exploratory; it is not an untouched validation result. The rank-50 proxy-negative sensitivity score is 0.5224 ± 0.0508.

## Slide 4b ? Bounded Transformer result

On query-disjoint NFCorpus train/dev, the from-scratch Transformer scored nDCG@10 0.02290 and Recall@100 0.06577 on 324 dev queries; full-corpus BM25 scored 0.26816 and 0.20277. The paired delta was -0.24526 with 95% query-bootstrap CI [-0.27692, -0.21446]. The official test qrels were not read. This result is negative and development-only; keep BM25.

## Slide 4c ? Frozen pretrained references and failure diagnosis

Cached quantized ONNX MiniLM, run frozen on CPU, reached nDCG@10 0.3036 versus BM25 0.2682; dev-selected RRF reached 0.3099. The frozen cross-encoder reranking BM25 top 50 reached 0.2965, with Recall@100 capped at 0.1790 by candidate recall. These are exploratory development comparisons, not fine-tuning or confirmation. The scratch embeddings had mean random-pair cosine 0.9874, and 99.0% of documents exceeded the 96-token model limit; median raw document length was 358 WordPieces. Passing gradient checks make a detected backward bug less likely; high anisotropy and truncation are leading explanations, not proven causes.

![Validation development comparison](../research/manuscript/figures/scientia-ear-development.svg)

## Slide 5 — Interpretation and prior art

The model does not improve over fixed fusion in this sample. Pairwise neural ranking, hybrid retrieval, dense encoders, late interaction, and sparse expansion are established directions. This project makes no algorithmic novelty claim, no evidence-reasoning claim, and no cross-domain claim. Unjudged candidates used as proxy negatives can be false negatives; the sensitivity run illustrates that concern. Candidate generation also misses a few known relevant documents.

## Slide 6 — Decision

Keep the scratch model as a reproducible local diagnostic. Frozen MiniLM and the cross-encoder are useful references, but their local ONNX exports cannot be fine-tuned and CUDA inference remains unavailable. Pretrained fine-tuning, independent evaluation and fresh external checkpoint access remain open; the package index is disabled/unreachable, PyTorch is absent, and the installed Windows Python is outside the documented PyTorch range. BM25 remains the application default. Official NFCorpus test qrels and the prior ArguAna test were not opened in this continuation. No deployment was attempted.

## 30-minute technical defense

| Time | Topic | Evidence |
| --- | --- | --- |
| 0–2 min | Problem and research question | Scientific retrieval quality, evidence traceability, and compute cost. |
| 2–5 min | Prior art / gap | RankNet, LambdaRank/MART, DPR, E5, BGE, Contriever, SPLADE, ColBERT and adaptive retrieval already cover the core method families. |
| 5–9 min | Data and leakage | SciFact overlap audit; retrospective qrel-grouped ArguAna; NFCorpus no-test blocker; previously observed QASPER/SciFact-Open tests. |
| 9–13 min | Mathematical formulation | BM25/cosine/RRF; pairwise RankNet; residual score; nDCG and paired inference. |
| 13-17 min | GPU and training | RTX 3050, CuPy MLP and from-scratch Transformer; explain the 20 GiB cap, 540 optimizer updates and checked gradients. |
| 17-21 min | Results | SciFact failed NI; ArguAna fallback tied TF-IDF; EAR below fixed fusion; NFCorpus Transformer far below BM25. Include split and CI. |
| 21–24 min | Verify, QA, UQ and MM | Historical measurements and their label/coverage limitations; no unsupported human-review claim. |
| 24–27 min | Prototype and serving | FastAPI/React/Postgres/pgvector, model registry, CPU fallback, passing local suites, current ONNX CUDA DLL issue. |
| 27-29 min | Failure analysis and next study | Candidate recall, proxy-negative sensitivity, pretrained checkpoints, and independent labels. |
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
