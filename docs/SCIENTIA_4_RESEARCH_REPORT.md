# Scientia AI 4.0 research report

**Title:** Cost-Aware Adaptive Retrieval and Calibrated Evidence Verification for Scientific Question Answering  
**Status:** Engineering prototype with exploratory and benchmark evaluations. This report is not peer reviewed.

## Executive summary

Scientia preserves the existing React research workspace and has an authenticated FastAPI service, local SQLite and PostgreSQL profiles, versioned research corpora, frozen retrieval manifests, lexical and dense retrieval, evidence-grounded QA, claim verification experiments, model checksums, and explicit deployment profiles. CPU lexical retrieval remains the default. Experimental neural serving remains disabled unless an operator explicitly selects a checksum-verified model.

The results support useful engineering and research practice, but they do not establish the proposed adaptive router as a contribution. A cost-aware route is implemented in the research lab; the new full-corpus SciFact policy remains an offline evaluation and is not promoted. On 300 official test queries, the direct utility route reduced mean sparse-retrieval latency by 48.5%, but failed the predeclared nDCG@10 noninferiority margin. A post-run audit found positive evidence-paper and query overlap across development/test partitions, so the test intervals are exploratory rather than a paper-disjoint generalization estimate. BM25 remains the default. The 13-figure multimodal study is small and partly uses caption-informed queries. Automated reviewer pilots do not replace independent human judgments. Deployment remains out of scope.

## Research question and hypotheses

The proposed question asks whether an adaptive system can select lexical, semantic, hybrid, reranking, multimodal, and additional-retrieval actions to improve quality per unit cost in scientific QA.

| Hypothesis | Current evidence | Status |
| --- | --- | --- |
| H1. Adaptive retrieval improves quality-cost trade-offs over fixed pipelines. | Full-corpus sparse SciFact test: direct route reduced mean latency 48.5%, but nDCG@10 difference −0.00968 (95% within-test-group bootstrap interval [−0.02602, +0.00660]) failed the −0.01 noninferiority gate. Cross-partition evidence overlap means inference is exploratory. | PARTIAL / INCONCLUSIVE |
| H2. Evidence verification and calibration reduce unsupported claims. | Three DeBERTa seeds and temperature-scaling diagnostics exist. SciFact-Open held-out results cover support and contradiction evidence pairs; no held-out true-neutral population or independent QA claim audit exists. | PARTIAL |
| H3. Selective reranking preserves retrieval quality at lower cost. | A learned utility gate and matched-budget random, margin, and entropy controls are evaluated on the 30-query training pilot. The gate fails to improve all-query hybrid. | FAILED PILOT / UNRESOLVED |
| H4. Visual-text evidence fusion helps visual scientific queries. | Five methods share a frozen 13-figure, five-paper gallery. Queries are caption-informed, and independent graded relevance/OCR references are missing. | EXPLORATORY |

## System and method

The user-facing workflow is an authenticated React workspace. FastAPI/Uvicorn serves legacy application operations and research routes. Retrieval experiments use immutable corpus versions and source-scoped records. The baseline is expanded BM25. Experimental dense ranking uses normalized MiniLM embeddings and cosine similarity; candidate reranking and reciprocal rank fusion are offline evaluation actions. Claim classification compares a lexical classifier, frozen DeBERTa, and three fine-tuned DeBERTa-v3-small seeds. QA compares extraction with FLAN-T5-small generation conditioned on retrieved evidence. The online model registry verifies artifact hashes and keeps neural inference opt-in.

The exploratory cost-sensitive router uses the following objective:

`U(q,a) = Q(q,a) - lambda * C(q,a) - mu * R(q,a)`

where quality, normalized compute/latency cost, and unsupported-answer risk must be estimated using training outcomes only. Every query feature and probe must be charged to the policy. Validation data must select weights and thresholds. A test-set oracle can be reported only as an unattainable upper bound. Current reports document a learned router and action distribution, but no held-out gain or quality-cost Pareto improvement.

## Experimental protocol

The reports preserve benchmark split IDs, source hashes, frozen manifests, per-query rankings or predictions, model revisions, and limitations. In the new adaptive retrieval SciFact study, a post-run audit found shared positive evidence papers and exact normalized queries across train, validation, calibration, and test; the within-test bootstrap therefore does not remove all cross-partition dependence. The separate SciFact-Open evaluation uses judged support/contradiction evidence pairs; unjudged documents are excluded rather than labeled neutral. QASPER uses its official test archive with paper-disjoint train and calibration partitions. The figure experiment uses an identical, rights-screened gallery for each compared method. Existing caption diagnostics bootstrap queries and do not adjust for paper clustering.

## Measured results

| Evaluation | Result | Interpretation |
| --- | --- | --- |
| QASPER official test, 1,451 questions across 416 papers | Extractive Answer F1 0.115, Evidence F1 0.194, coverage 97.9%; grounded generation 0.233, 0.289, coverage 89.2%. At a shared 87.5% mask, generation scored 0.233/0.297 versus extraction 0.130/0.218. | Benchmark reference agreement improved for grounded generation. The NLI threshold selected on calibration was 0 and produced identical outputs. Human semantic support and unsupported-claim rates remain unverified. |
| SciFact dev cited-document verification | Three fine-tuned DeBERTa seeds scored macro F1 0.671–0.693 versus 0.521 frozen DeBERTa and 0.406 lexical. | Retrospective development result; its intervals and split construction are in the source report. It is not a clean final test. |
| SciFact-Open judged evidence pairs | Three seeds scored cited macro F1 0.713–0.741 and retrieved-known-evidence macro F1 0.783–0.802. | Support/contradiction only. There is no true-neutral recall estimate or full-corpus open-world score. |
| Matched 13-figure PMC gallery | Caption BM25 Hit@1/MRR 0.923/0.962; dense caption 1.000/1.000; Tesseract OCR BM25 0.308/0.417; CLIP 0.615/0.753; equal RRF 0.769/0.885. | Nine author-derived queries across five papers; exploratory and underpowered. This does not establish broad multimodal generalization. |
| Earlier MuLMS-Img diagnostic, 76 queries and 43 figures | Caption BM25 Hit@5 0.868; dense caption 0.934; paired 95% interval for difference 0.000–0.145. | Known-target positive-only diagnostic. Dense MRR@10 is lower. No pixel-image model is evaluated in this diagnostic. |
| SciFact sparse action acquisition, 300-query frozen test | Direct utility: nDCG@10 0.63488, 129.95 ms/query; BM25: 0.64456, 252.29 ms/query. The paired nDCG delta is −0.00968 and fails the −0.01 noninferiority gate. | Post-run cross-partition overlap audit downgrades inference to exploratory. The held-out action archive, per-query results, overlap audit, and full analysis are linked from [the final experiment report](../research/SCIFACT_ACQUISITION_FINAL.md). BM25 remains default. |

The full artifacts and denominators live in [`LEVEL_B_FINAL_REPORT.md`](../LEVEL_B_FINAL_REPORT.md), [`docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md`](upgrade/FINAL_ACCEPTANCE_MATRIX.md), and [`research/reports/`](../research/reports/). Older numbers without recovered source artifacts remain explicitly labeled historical.

## Related work and novelty

[Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/) selects retrieval strategies using question complexity. [FLARE](https://arxiv.org/abs/2305.06983) retrieves when generated content is low confidence, and [Self-RAG](https://openreview.net/forum?id=hSyW5go0v8) learns retrieval and critique decisions. Recent [cost-aware RAG routing](https://arxiv.org/abs/2606.02581) directly trades answer quality against latency and token cost. Scientia's utility and routing question overlap these methods; no algorithmic novelty claim is made. The adaptive endpoint is implemented, but the full-corpus policy remains offline and was not promoted after its noninferiority failure. A new globally paper-disjoint scientific-QA study with independent judgments and matched-cost baselines is needed for stronger efficacy claims.

## Limitations, ethics, and conclusion

The first adaptive-router replay is training-only and inconclusive; selective reranking failed to improve the hybrid baseline on this sample. Both hypotheses remain unresolved. Confidence calibration lacks a held-out three-class cohort containing independently judged insufficient-evidence cases. QASPER automatic scores measure agreement with published references, not factual truth. The automated review pilot uses automated raters and caption-informed queries. Figure reuse, independent human annotations, and OCR reference transcripts constrain promotion. Model scores are evidence-relative; they do not verify scientific truth. Default serving remains CPU lexical and extractive, and no research model is promoted.

The prototype uses per-user application ownership, file validation, hashed credentials, request limits, safe artifact handling, and opt-in model loading. It has not completed an independent security audit, identity-provider integration, or production recovery rehearsal. Public free hosting is ephemeral. Private research files must not be uploaded to that profile.

Scientia demonstrates a functioning research engineering workflow and several measured applied-ML comparisons. Level B scientific validation and Level C production deployment remain open. No publication, peer review, employment affiliation, or internship outcome is claimed.

## Manuscript

The expanded manuscript is [`research/manuscript/SCIENTIA_AI.md`](../research/manuscript/SCIENTIA_AI.md). Reproduction steps are in [`SCIENTIA_4_REPRODUCIBILITY.md`](SCIENTIA_4_REPRODUCIBILITY.md). Novelty positioning is in [`SCIENTIA_4_NOVELTY_AUDIT.md`](SCIENTIA_4_NOVELTY_AUDIT.md).
