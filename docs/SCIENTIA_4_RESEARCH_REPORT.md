# Scientia AI 4.0 research report

**Title:** Cost-Aware Adaptive Retrieval and Calibrated Evidence Verification for Scientific Question Answering  
**Status:** Engineering prototype with exploratory and benchmark evaluations. This report is not peer reviewed.

## Executive summary

Scientia preserves the existing React research workspace and has an authenticated FastAPI service, local SQLite and PostgreSQL profiles, versioned research corpora, frozen retrieval manifests, lexical and dense retrieval, evidence-grounded QA, claim verification experiments, model checksums, and explicit deployment profiles. CPU lexical retrieval remains the default. Experimental neural serving remains disabled unless an operator explicitly selects a checksum-verified model.

The results support useful engineering and research practice, but they do not establish the proposed adaptive router as a contribution. The implemented evaluation compares fixed retrieval pathways and measures selected QA and claim-verification tasks. No learned, cost-sensitive retrieval router is implemented or evaluated. The 13-figure multimodal study is small and partly uses caption-informed queries. Automated reviewer pilots do not replace independent human judgments. The final research and production gates remain open.

## Research question and hypotheses

The proposed question asks whether an adaptive system can select lexical, semantic, hybrid, reranking, multimodal, and additional-retrieval actions to improve quality per unit cost in scientific QA.

| Hypothesis | Current evidence | Status |
| --- | --- | --- |
| H1. Adaptive retrieval improves quality-cost trade-offs over fixed pipelines. | Fixed BM25, dense, fusion, and reranking comparisons exist. A trained adaptive policy, cost-matched randomized policy, and held-out routing evaluation do not. | NOT TESTED |
| H2. Evidence verification and calibration reduce unsupported claims. | Three DeBERTa seeds and temperature-scaling diagnostics exist. SciFact-Open held-out results cover support and contradiction evidence pairs; no held-out true-neutral population or independent QA claim audit exists. | PARTIAL |
| H3. Selective reranking preserves retrieval quality at lower cost. | Reranked fusion is measured on a 30-query SciFact convenience subset. No selective-reranking policy has been evaluated at matched budgets. | NOT TESTED |
| H4. Visual-text evidence fusion helps visual scientific queries. | Five methods share a frozen 13-figure, five-paper gallery. Queries are caption-informed, and independent graded relevance/OCR references are missing. | EXPLORATORY |

## System and method

The user-facing workflow is an authenticated React workspace. FastAPI/Uvicorn serves legacy application operations and research routes. Retrieval experiments use immutable corpus versions and source-scoped records. The baseline is expanded BM25. Experimental dense ranking uses normalized MiniLM embeddings and cosine similarity; candidate reranking and reciprocal rank fusion are offline evaluation actions. Claim classification compares a lexical classifier, frozen DeBERTa, and three fine-tuned DeBERTa-v3-small seeds. QA compares extraction with FLAN-T5-small generation conditioned on retrieved evidence. The online model registry verifies artifact hashes and keeps neural inference opt-in.

The proposed cost-sensitive router objective is a future method, not a delivered implementation:

`U(q,a) = Q(q,a) - lambda * C(q,a) - mu * R(q,a)`

where quality, normalized compute/latency cost, and unsupported-answer risk must be estimated using training outcomes only. Every query feature and probe must be charged to the policy. Validation data must select weights and thresholds. A test-set oracle can be reported only as an unattainable upper bound. Current reports do not establish a learned router, an action-distribution result, or a quality-cost Pareto frontier.

## Experimental protocol

The reports preserve benchmark split IDs, source hashes, frozen manifests, per-query rankings or predictions, model revisions, and limitations. The SciFact continuation split screens claim text and paper overlap across fitting, validation, calibration, and retrospective evaluation. The SciFact-Open evaluation uses judged support/contradiction evidence pairs; unjudged documents are excluded rather than labeled neutral. QASPER uses its official test archive with paper-disjoint train and calibration partitions. The figure experiment uses an identical, rights-screened gallery for each compared method. Primary estimates should use paired bootstrap intervals over the independent unit, clustered by paper when the dataset has within-paper dependence. Existing caption diagnostics bootstrap queries and do not adjust for paper clustering.

## Measured results

| Evaluation | Result | Interpretation |
| --- | --- | --- |
| QASPER official test, 1,451 questions across 416 papers | Extractive Answer F1 0.115, Evidence F1 0.194, coverage 97.9%; grounded generation 0.233, 0.289, coverage 89.2%. At a shared 87.5% mask, generation scored 0.233/0.297 versus extraction 0.130/0.218. | Benchmark reference agreement improved for grounded generation. The NLI threshold selected on calibration was 0 and produced identical outputs. Human semantic support and unsupported-claim rates remain unverified. |
| SciFact dev cited-document verification | Three fine-tuned DeBERTa seeds scored macro F1 0.671–0.693 versus 0.521 frozen DeBERTa and 0.406 lexical. | Retrospective development result; its intervals and split construction are in the source report. It is not a clean final test. |
| SciFact-Open judged evidence pairs | Three seeds scored cited macro F1 0.713–0.741 and retrieved-known-evidence macro F1 0.783–0.802. | Support/contradiction only. There is no true-neutral recall estimate or full-corpus open-world score. |
| Matched 13-figure PMC gallery | Caption BM25 Hit@1/MRR 0.923/0.962; dense caption 1.000/1.000; Tesseract OCR BM25 0.308/0.417; CLIP 0.615/0.753; equal RRF 0.769/0.885. | Nine author-derived queries across five papers; exploratory and underpowered. This does not establish broad multimodal generalization. |
| Earlier MuLMS-Img diagnostic, 76 queries and 43 figures | Caption BM25 Hit@5 0.868; dense caption 0.934; paired 95% interval for difference 0.000–0.145. | Known-target positive-only diagnostic. Dense MRR@10 is lower. No pixel-image model is evaluated in this diagnostic. |

The full artifacts and denominators live in [`LEVEL_B_FINAL_REPORT.md`](../LEVEL_B_FINAL_REPORT.md), [`docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md`](upgrade/FINAL_ACCEPTANCE_MATRIX.md), and [`research/reports/`](../research/reports/). Older numbers without recovered source artifacts remain explicitly labeled historical.

## Related work and novelty

[Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/) selects retrieval strategies using question complexity. [FLARE](https://arxiv.org/abs/2305.06983) retrieves when generated content is low confidence, and [Self-RAG](https://openreview.net/forum?id=hSyW5go0v8) learns retrieval and critique decisions. Recent [cost-aware RAG routing](https://arxiv.org/abs/2606.02581) directly trades answer quality against latency and token cost. The proposed Scientia utility and routing question overlap these ideas. The current repository does not implement an adaptive policy. Its empirical value would require a paper-disjoint scientific-QA study with independent judgments and matched-cost baselines. The novelty audit records this boundary and the minimum next experiment.

## Limitations, ethics, and conclusion

The adaptive router and selective reranking hypotheses remain untested. Confidence calibration lacks a held-out three-class cohort containing independently judged insufficient-evidence cases. QASPER automatic scores measure agreement with published references, not factual truth. The automated review pilot uses automated raters and caption-informed queries. Figure reuse, independent human annotations, and OCR reference transcripts constrain promotion. Model scores are evidence-relative; they do not verify scientific truth. Default serving remains CPU lexical and extractive, and no research model is promoted.

The prototype uses per-user application ownership, file validation, hashed credentials, request limits, safe artifact handling, and opt-in model loading. It has not completed an independent security audit, identity-provider integration, or production recovery rehearsal. Public free hosting is ephemeral. Private research files must not be uploaded to that profile.

Scientia demonstrates a functioning research engineering workflow and several measured applied-ML comparisons. Level B scientific validation and Level C production deployment remain open. No publication, peer review, employment affiliation, or internship outcome is claimed.

## Manuscript

The expanded manuscript is [`research/manuscript/SCIENTIA_AI.md`](../research/manuscript/SCIENTIA_AI.md). Reproduction steps are in [`SCIENTIA_4_REPRODUCIBILITY.md`](SCIENTIA_4_REPRODUCIBILITY.md). Novelty positioning is in [`SCIENTIA_4_NOVELTY_AUDIT.md`](SCIENTIA_4_NOVELTY_AUDIT.md).
