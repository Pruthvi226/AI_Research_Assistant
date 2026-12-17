# Scientia AI: Empirical Studies of Scientific Retrieval and Evidence-Grounded Question Answering

**Research and engineering report · updated 15 December 2026**

> **Scientia 5 continuation update (15 December 2026):** A development-only GPU feasibility experiment trained a small pairwise residual ranker on ArguAna. It did not improve on simple fixed fusion, has no held-out score, and supports no scientific novelty claim. See the [Scientia-EAR model card](../model_cards/SCIENTIA_EAR_ARGUANA_DEV_V1.md), [development evaluation](../reports/scientia-ear-arguana-development-eval-v1.json), and [acceptance matrix](../SCIENTIA_5_ACCEPTANCE_MATRIX.md).

> **Final environment update (15 December 2026):** The initial audit found no PyTorch/Transformers or trainable checkpoint and an unavailable package proxy. After a follow-up request, a compact two-layer Transformer was trained from scratch with CuPy on the RTX 3050 within the 20 GiB process cap. Its NFCorpus development result was substantially below BM25, so it was not promoted. This is not pretrained fine-tuning. The ONNX CUDA provider still fails to load `cublasLt64_13.dll` and cuDNN dependencies; environment and training evidence are in [GPU environment findings](../GPU_ENVIRONMENT_AUDIT_2026-12-15.md) and the [Transformer model card](../model_cards/SCIENTIA_NFCORPUS_TRANSFORMER_CUPY_V1.md).

## Abstract

Scientific assistants must retrieve useful evidence, preserve provenance, and recognize when evidence is insufficient. Scientia AI combines owner-scoped research workflows, evidence-grounded QA, and retrieval experiments. In the official QASPER test, grounded generation scored Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage; extraction scored 0.115/0.194 at 97.9%. On an official SciFact query-partition test (300 queries, 247 within-test groups), a validation-selected direct utility router reduced mean CPU latency by 48.5% versus BM25, but its nDCG@10 difference was −0.0097 (95% within-test-group interval −0.0260 to +0.0066), failing the predeclared −0.01 noninferiority bound. A post-run audit found positive evidence-paper overlap across development/test partitions, so independent paper-level generalization is not established. A later grouped ArguAna evaluation selected TF-IDF as its fixed reference; the conservative calibration fallback used TF-IDF on every held-out query and showed no improvement over that baseline. We retain BM25 as the product default and make no superiority, cross-domain scientific validity, or algorithmic novelty claim.

## Research questions and related work

We ask whether dense caption representations improve known associated-figure retrieval over lexical ranking, whether extraction can yield attributable evidence, and whether the same artifact can be deployed safely for experimental retrieval. We expect visual evidence to help independently authored image-content queries. That hypothesis remains untested. MuLMS-Img supplies domain-expert associations. QASPER covers information-seeking questions over research papers. SciFact-Open's pooled evaluation highlights incomplete evidence coverage and the distinction between expert citation rationales and model-produced pooled highlights. [MuLMS-Img paper](https://openaccess.thecvf.com/content/WACV2024/papers/Tarsi_SciOL_and_MuLMS-Img_Introducing_a_Large-Scale_Multimodal_Scientific_Dataset_and_Models_for_Image-Text_Tasks_in_the_Scientific_Domain_WACV_2024_paper.pdf) · [QASPER](https://aclanthology.org/2021.naacl-main.365/) · [SciFact-Open](https://aclanthology.org/2022.findings-emnlp.347/)

## Architecture and reproducibility

A React workspace calls an authenticated FastAPI/Uvicorn service with owner-scoped documents, versioned corpora and immutable evaluation manifests. A compatibility adapter preserves legacy operations. The default CPU path ranks lexical evidence and supplies source spans to extractive QA. A separately enabled runtime verifies an operator-selected checkpoint by SHA-256, warms it in the background and retains one bounded corpus embedding matrix. A separate authenticated readiness endpoint reports whether verification and a fixed embedding probe have passed. [Architecture](../../docs/SCIENTIA_4_SYSTEM_DESIGN.md) · [Reproduction commands](../../docs/SCIENTIA_4_REPRODUCIBILITY.md)

## Data, ethics, and method

The MuLMS diagnostic preserves the publisher's test partition and freezes an annotation-only population with both caption and transcription fields. Known-target metrics record whether any published association appears within a cutoff. Unlisted pairs remain unjudged. The exploratory paired bootstrap resamples queries 2,000 times and does not account for within-paper dependence. It is separate from the preregistered graded-relevance gate. The dense comparison uses the pinned MiniLM encoder, L2-normalized embeddings and cosine ranking, with no tuning. The PMC seed includes nine individually rights-reviewed figures with article attribution, file hashes and paper-disjoint partitions. Source images and blinded review packets are stored privately. [External data audit](../../docs/upgrade/M3_EXTERNAL_JUDGMENTS.md) · [Evaluation protocol](../M3_FIGURE_EVALUATION_PROTOCOL.md) · [PMC data card](../corpora/pmc-figure-pilot/README.md)

## Results and negative findings

| MuLMS method | Hit@1 | Hit@5 | Hit@10 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| Caption BM25 | 0.553 | 0.868 | 0.934 | 0.706 |
| Dense caption | 0.539 | 0.934 | 0.934 | 0.685 |
| Human transcription BM25 | 0.289 | 0.526 | 0.605 | 0.387 |

[Publication figure PDF](mulms-retrieval.pdf) · [Dense report and rankings](../reports/m3-mulms-dense-caption.json)

The dense model's wider cutoff retrieved more known targets, with slightly fewer at rank one and lower reciprocal rank. Its Hit@5 interval touches zero. The data do not establish visual-model underperformance because neither the dense run nor the transcription track processed image pixels. A separate Tesseract run processed all nine PMC figures and returned nonempty text on eight. Some figures yielded very little text. OCR text yield is not evidence of recognition accuracy or retrieval quality. [OCR artifact](../reports/m3-pmc-ocr-smoke.json)

A 30-query SciFact retrieval pilot measured nDCG@10 of 0.616 for expanded BM25, 0.705 for dense, 0.675 for reciprocal rank fusion and 0.738 for reranked fusion. The tracked pilot's intervals do not establish a gain. A separate cited-document classifier measured macro F1 0.430 versus majority 0.192 and multiclass Brier 0.661. Its official partitions shared 181 paper IDs and two exact claim texts. The full QASPER dev run covered 1,005 questions and measured Answer F1 0.113, Evidence F1 0.179 and coverage 0.970. High answer coverage alongside weak evidence accuracy motivates stricter abstention and multi-evidence evaluation. [Retrieval pilot](../reports/m2-retrieval-comparison.json) · [Claim baseline](../reports/m3-scifact-claims.json) · [QA benchmark](../reports/m2-qasper-full-dev.json)

## Historical results awaiting original artifacts

Earlier project handoffs reported paper-disjoint SciFact nDCG@10 of 0.806 for BM25 and 0.833 for frozen RRF, with a paired interval spanning zero. They reported claim macro F1 of 0.471 for frozen NLI, 0.655 for fine-tuned cited-evidence DeBERTa and 0.578 for retrieved-evidence DeBERTa. They also reported QASPER Answer F1 0.166, Evidence F1 0.291 and coverage 60.2%, plus a million-record indexing run. The recovery audit did not locate the original artifacts for those results. They are kept as historical provenance alongside the distinct tracked, reproducible results above. [Recovery audit](../../RECOVERY_REPORT.md)

## Computational efficiency and transfer

For 43 captions, the CUDA dense run recorded about 0.41 seconds for index encoding and 136 MB peak allocated GPU memory. In an authenticated two-record loopback smoke, the first CPU HTTP call took 13.0 seconds and the first GPU call 3.0 seconds. Five warm calls per profile had medians of 364 and 24 milliseconds. The CPU and GPU tests ran sequentially, so the first CPU call also paid process initialization costs. Concurrent requests exercised lexical fallback. These are smoke measurements; capacity, representative tail latency and remotely hosted performance remain unmeasured. The current staging feature is operator-selected, checksum-gated and disabled by default. [Live HTTP report](../reports/m4-live-inference-smoke.json) · [Inference operations](../../docs/upgrade/LIVE_INFERENCE.md)

## Limitations and next experiments

Complete independent relevance, figure bounds, caption corrections, factual preservation and negative-page judgments before confirmatory evaluation. Compare actual image OCR, CLIP, SigLIP, native late interaction and fusion on the same rights-reviewed candidates. Use venue and paper lineage checks for a held-out population and paired paper-cluster analysis for promotion. Test calibrated retrieved-evidence verification and unsupported claims under comparable QA coverage. Keep caption BM25 as the default. The recovered checkpoints do not verify the previously reported million-record workload or later DeBERTa results. This report makes no production release or independent-review completion claim. [Recovery report](../../RECOVERY_REPORT.md) · [Final acceptance matrix](../../docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md)

To regenerate the figure from the tracked reports, run `python scripts/plot_research_results.py`.


## Conclusion

The frozen annotation diagnostic supports lexical ranking as the default and motivates a confirmatory figure study. The evidence shows that an experimental model can be checked, loaded and used through the application with fallback and tenant isolation. In the 80-record loopback benchmark, background warm-up moved the 11.72-second on-demand response off the initial request path. The first request returned lexical evidence in 19.5 milliseconds, with model readiness observed after 12.42 seconds. Corpus caching reduced the dedicated warm GPU median from 151 to 21 milliseconds. Under concurrency four and eight, the server returned lexical fallback on 78% and 91% of calls. High fallback rates and unresolved scientific and production gates limit this release to the engineering and portfolio level. [Load and startup results](../../docs/upgrade/LIVE_INFERENCE.md)

## Level B continuation results

A paper-disjoint SciFact reanalysis on previously evaluated official development claims returned lexical macro F1 0.406 (95% cluster bootstrap interval 0.351–0.460). The training partition excluded claims overlapping development by normalized claim text or paper ID. Fitting a temperature on 59 separate calibration pairs worsened expected calibration error from 0.048 to 0.083 and Brier score from 0.644 to 0.666. This is a cited-document analysis. Neural candidate models and retrieved-evidence performance remain unmeasured under this protocol. [SciFact results](../reports/level-b-scifact-lexical.json)

The QASPER extractive rerun reproduced development Answer F1 0.113 and Evidence F1 0.179. It attempted 95% of the 60 unanimously unanswerable questions and achieved Answer F1 0.050 on them. The 75 mixed-reference questions were summarized separately. [QASPER results](../reports/level-b-qasper-dev.json)

The existing MuLMS caption runs showed a rank trade-off. Dense captions gained 12 known targets at rank 1 and lost 13, then gained six at rank 5 and lost one. Unlisted pairs stayed unjudged. The rights-screened PMC pilot rerun extracted text from eight of nine figures. Its figure rights records and hashes support reproducible acquisition and processing. OCR accuracy, visual retrieval and fusion require a suitable matched evaluation. BM25 remains the default. [Continuation results, licensing and reproduction commands](../../LEVEL_B_FINAL_REPORT.md)

## Neural claim verification and matched retrieval

The continuation fine-tuned DeBERTa-v3-small for three seeds with class weighting and evidence-sentence aggregation. Cited-document macro F1 on previously scored SciFact dev reached 0.671–0.693 against 0.521 for the frozen NLI encoder and 0.406 for the earlier lexical reference. In a new overlap-screened SciFact-Open cohort, the same three checkpoints scored 0.713–0.741 for cited evidence and 0.783–0.802 for known evidence recovered by TF-IDF retrieval from the restricted candidate gallery. Only support and contradiction contribute to the held-out macro average. Neutral predictions are misses on judged evidence pairs. This contained evaluation has no estimate for true-neutral recall or full-corpus open-world accuracy. Neural temperature scaling improved retrospective calibration for each seed, while the prior lexical calibration degraded. [Claim results and limitations](../../LEVEL_B_FINAL_REPORT.md)

The expanded five-paper, 13-figure PMC replay produced MRR of 0.962 for caption BM25, 1.000 for dense captions, 0.417 for OCR BM25, 0.753 for CLIP and 0.885 for equal-weight fusion. Caption-informed experimental queries and the small gallery limit generalization. The gallery records figure-level rights with per-asset provenance and hashes. [Expanded replay](../reports/level-b-figure-expanded-replay.json)

On QASPER development questions, grounded generation reached Answer F1 0.181 and Evidence F1 0.273 at a shared 87.4% evaluation mask, compared with 0.128 and 0.196 for extraction. The confidence diagnostic used reference token overlap, while semantic correctness and claim support require independent review. [Grounded development results](../reports/level-b-qasper-grounded-dev.json)

On the official paper-disjoint QASPER test, extraction scored 0.115 Answer F1 and 0.194 Evidence F1 at 97.9% coverage. Grounded generation scored 0.233 and 0.289 at 89.2% coverage. Its improvements persisted at the identical 87.5% question mask. The NLI selector chose a zero cutoff on the separate calibration questions and retained identical test outputs. This provides no measured QA improvement from NLI gating. [Official test results](../reports/level-b-qasper-grounded-test.json)

## Exploratory automated figure judgments

Two automated reviewer sessions evaluated 16 graded relevance pairs and 12 caption-related items across four rights-reviewed figures from one paper. They agreed on 13 of 16 relevance labels, with unweighted Cohen's κ of 0.739. A third isolated automated session evaluated four disputes using the same sources. The automated pilot has caption-informed queries, unknown evaluator model versions, and no compatible independent transcription references. Its agreement statistics measure consistency between automated judges. Independent human relevance and factual judgments and semantic QA review remain open. [Evaluation protocol and results](../evaluation/automated_review/README.md)

A pinned rerun reproduced the official QASPER metrics and per-question entailment diagnostics over 1,451 test questions. Two isolated automated reviewers then assessed 12 candidates from six pre-frozen test questions and agreed on 10 answer-correctness ratings. After separate adjudication, the candidate ratings were three partial and nine incorrect. This semantic pilot assesses source-based judgments on an excerpted sample. It provides exploratory error evidence alongside the official published-reference benchmark. [Official replay](../reports/level-b-qasper-official-replay.json) · [Semantic pilot](../evaluation/automated_review/qa-semantic-pilot-v1.json)

## Introduction

Scientific QA combines evidence search with a high cost for unsupported answers. A system may retrieve a plausible passage yet miss a paper's caveat or generate a claim that the evidence does not entail. The engineering objective is to preserve source provenance and expose uncertainty alongside answer quality and compute cost.

This work develops a research workspace and retrieval, claim-verification, QA, and figure-search evaluations. It asks whether an adaptive scientific retrieval policy can select among lexical, dense, hybrid, and reranked pathways while balancing evidence quality and latency. Existing work already studies adaptive retrieval and cost-aware routing. The question is empirical and domain-specific, not an algorithmic novelty claim. A first learned cost-sensitive linear utility router and selective reranking gate are implemented. Their first evaluation is confined to a small training-partition pilot; no held-out performance claim is made.

## Problem formulation and implemented objective

Let `q` be a query, `a` a retrieval action, `E(q,a)` the returned evidence, and `y(q,a)` an answer. The policy uses only stage-available query and retrieval features, with no held-out labels or unavailable gold evidence. Its measured development utility is

`U(q,a) = Q(q,a) - lambda * C(q,a)`,

where `Q` is measured nDCG@10, `C` is per-query latency in milliseconds, and `lambda=0.0001` is fixed for this exploratory replay rather than selected on independent validation data. Unsupported-answer risk is not included because independent risk labels are unavailable. The policy is compared with fixed retrieval, lexical margin/entropy heuristics, and random routing at matched query and action budgets. An oracle using evaluation outcomes is an unattainable upper bound and was not evaluated.

Fixed retrieval uses standard ranking metrics. BM25 supplies a lexical score. Dense ranking uses L2-normalized vectors, so the dot product is cosine similarity. Reciprocal rank fusion combines rankings as `RRF(d)=sum_m 1/(k0+rank_m(d))`. A cross-encoder scores query-candidate pairs jointly. The router fits ridge regressions over lexical-stage features to predict each action's `Q-lambda*C`; it selects among BM25, dense, RRF, and RRF plus cross-encoder. The selective reranking gate uses its predicted incremental utility over RRF and reranks only when the estimate is positive and the request budget permits. These are standard techniques applied to a small scientific retrieval pilot, not a claimed novel algorithm.

The later grouped ArguAna policy study also evaluated a constrained form. For a validation-selected fixed reference action `a_ref`, define per-query loss `L(q,a)=Q(q,a_ref)-Q(q,a)`, and choose the least costly eligible route with mean validation loss at most `epsilon=0.01`. A calibration residual check could trigger the frozen-reference fallback. This empirical residual adjustment is not a formal population guarantee. The implemented evaluation compares fixed cheapest/strongest choices, query complexity, direct utility, marginal-gain and loss-aware routes, with the entire selected action latency charged. It does not include a measured unsupported-answer risk term because no independent risk labels are available.

## Experimental protocol and data

QASPER evaluation follows the official evaluator and retains paper-disjoint fitting/calibration/test IDs. SciFact results are separated by protocol: the original development diagnostics, a paper-screened retrospective cohort, and SciFact-Open judged evidence pairs. The latter measures support and contradiction on judged evidence; it does not provide a held-out true-neutral population. The matched PMC gallery includes per-figure rights and hashes, and all tested figure methods share the same candidate gallery. MuLMS-Img results use published positive associations; unlisted pairs remain unjudged.

Raw data and model weights remain in authorized private storage. Public artifacts retain manifests, hashes, aggregate metrics, and controlled IDs. Dataset and model cards describe the source and label limitations. Human review and automated review are kept distinct. The small automated pilot cannot substitute for independent human judgments.

## Training, calibration, and statistics

Three DeBERTa-v3-small seeds fine-tune a claim/evidence classifier with class weighting and sentence aggregation. The training protocol uses 488 cited-document pairs, 42 validation pairs, and 59 separate calibration pairs, with hard negatives drawn from eligible cited candidates. The reports preserve split IDs and model hashes. The available checkpoints are private and this session did not perform a fresh Kaggle restore.

For classification, standard cross entropy is `L=-Σ_i Σ_c y_{ic} log p_{ic}`; class weights alter the contribution of each label. Calibration uses the separate calibration partition. Temperature scaling transforms logits `z` to `z/T` and does not change the argmax. Scores include macro F1, per-class precision and recall, Brier score, ECE, and risk-coverage diagnostics where the labels allow them.

Comparisons are paired on common queries. Uncertainty should be resampled at the paper level when multiple questions or claims share a paper. Existing query-level MuLMS bootstrap intervals do not account for paper dependence and must be treated as exploratory. The repository's reports expose this caveat rather than using missing or unjudged labels as negatives.

## Results and ablations

On official QASPER test, evidence-grounded generation reached Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage; extraction reached 0.115 and 0.194 at 97.9% coverage. At a shared 87.5% mask, generation scored 0.233/0.297 and extraction 0.130/0.218. The calibration-selected NLI threshold was zero, so the gate did not change test predictions. Automatic agreement with the official references is not a factuality audit.

A separate uncertainty audit on the already observed QASPER development outputs used reference Answer F1 >= 0.5 as its positive confidence target. It measured Brier 0.126, ECE 0.027, and risk-coverage area 0.779. At threshold 0.10, coverage was 0.675 and selective accuracy 0.170; at threshold 0.25, coverage fell to 0.089 and accuracy was 0.202. This target is a token-overlap proxy, and the audit reuses observed development data rather than an independent calibration/test split. It does not establish human-judged factuality or a useful abstention rule. [QASPER audit](../reports/qasper-uncertainty-audit-v1.json)

Across three fine-tuned DeBERTa seeds, SciFact development cited macro F1 was 0.671-0.693 versus 0.521 for frozen DeBERTa and 0.406 for the lexical reference. In SciFact-Open, cited support/contradiction macro F1 was 0.713-0.741 and retrieved known-evidence macro F1 was 0.783-0.802. The results do not measure true-neutral recall or full-corpus open-world performance.

On the same nine-query, 13-figure gallery, caption BM25 and dense captions scored MRR 0.962 and 1.000, OCR BM25 0.417, CLIP 0.753, and equal reciprocal-rank fusion 0.885. Caption-informed queries and small paper count constrain interpretation. An earlier MuLMS diagnostic found dense caption Hit@5 0.934 versus 0.868 for BM25 with an exploratory paired 95% interval of 0.000-0.145; dense MRR@10 was lower. It evaluated caption text, not image pixels.

The first router was trained on 30 selected SciFact training-pilot queries from paired BM25, dense, RRF, and cross-encoder outcomes. Static nDCG@10/mean latency were BM25 0.616/121 ms, dense 0.705/19 ms, RRF 0.675/141 ms, and RRF plus cross-encoder 0.738/1,671 ms. The LOO learned router scored nDCG@10 0.692 at 223 ms; paired delta versus BM25 was +0.076, 95% query-bootstrap CI [-0.044, 0.192]. The interval includes zero and the method does not beat dense on mean quality or latency. It is an inconclusive development result, not held-out evidence.

### Grouped ArguAna external retrieval

The ArguAna protocol compared seven fixed and learned actions over the full 8,674-document corpus, masking each query's matching document as directed by the benchmark. A global graph built from qrels and query/document links yielded 1,297 groups; the split contained 844 train, 211 validation, 211 calibration, and 140 test queries, with 140 separate test groups. Because qrels informed this grouping, the result is a retrospective grouped partition, not the official test protocol. GPU inference used CUDA ONNX Runtime and CuPy on an RTX 3050; sparse ranking remained CPU-based.

| Held-out action | nDCG@10 | Recall@10 | Mean ms/query | 95% grouped CI for nDCG delta vs TF-IDF |
| --- | ---: | ---: | ---: | ---: |
| TF-IDF and selected fallback | 0.5360 | 0.8429 | 47.31 | reference |
| BM25 + MiniLM RRF | 0.5191 | 0.8429 | 78.22 | [-0.0594, 0.0259] |
| Frozen MiniLM | 0.5017 | 0.8071 | 2.08 | [-0.1019, 0.0324] |
| MS MARCO cross-encoder | 0.4718 | 0.7714 | 2,545.08 | [-0.1227, -0.0056] |
| Train-adapted MiniLM | 0.2887 | 0.4571 | 1.98 | [-0.3269, -0.1678] |

The validation reference was TF-IDF (nDCG@10 0.5580). A predeclared empirical calibration check triggered fallback; the selected test route called TF-IDF for every query and matched the fixed TF-IDF result and cost exactly. It showed no quality or cost improvement over a matched random route with the same action mix. This evaluation does not support the adaptive-routing hypothesis. The frozen NFCorpus attempt separately failed its independence gate because 3,214 of 3,237 queries formed one connected evidence group; no NFCorpus metrics were computed. Full results and limitations are in the [ArguAna study card](../data_cards/ARGUANA_EXTERNAL_RETRIEVAL_V1.md) and [NFCorpus blocker report](../reports/nfcorpus-grouping-blocker.md).

At 10%, 25%, 50%, 75%, and 100% query-upgrade caps, the LOO router selected 3, 8, 15, 22, and 25 positive-predicted upgrades. A random control matched the selected action mix and query count; neither route was consistently better. The learned selective reranking gate made 3, 8, then at most 10 calls as the cap rose, with nDCG@10 0.650, 0.636, and 0.637 at those realized call counts. This remained below the all-query RRF value of 0.675. Margin, entropy, random controls, raw outcomes, and 95% intervals are in [the adaptive routing results](../../docs/SCIENTIA_4_ADAPTIVE_ROUTING_RESULTS.md). The source report excludes model/index load time and all estimates come from a selected training population.

The other negative findings remain material. Tiny retrieval fine-tuning reduced nDCG relative to frozen RRF in its convenience pilot, with intervals spanning zero. Lexical temperature scaling worsened Brier score and ECE. The QA NLI gate selected zero. Full results and the generated actual-measurement figures are retained with checksums.

## Computational efficiency

The tracked runtime experiments concern small corpora and loopback traffic. The earlier 80-record test measured 300 local requests with zero HTTP errors/timeouts, but lexical fallback occurred in 78% and 91% of calls at concurrency four and eight. The 13-figure retrieval timings include small galleries, and some batch timings include model initialization or OCR work. No 100k-record or hosted-capacity claim is made. The application uses a CPU lexical fallback and bounds optional neural work.

## Limitations and future work

The original adaptive prototype has only 30 selected training queries and no independent router validation, calibration, or held-out estimate. Later SciFact and ArguAna grouped experiments also failed to show an adaptive benefit; the ArguAna calibration fallback was the fixed TF-IDF baseline. Its test groups were constructed using qrels, and its GPU timings are device-specific. Neither result supports promotion or a novelty claim. Cost results from GPU ArguAna and CPU SciFact are not directly comparable.

The QASPER outputs need independent semantic correctness, citation sufficiency, and unsupported-claim review. The SciFact-Open held-out population lacks neutral examples. Figure experiments need more rights-cleared papers, independent visual queries, graded judgments, independent OCR transcripts, and paper-clustered intervals. Public HTTPS deployment, hosted restart recovery, and independent security review remain open. The implementation and reproducibility commands are described in [the router evaluation package](../../docs/SCIENTIA_4_ADAPTIVE_ROUTING_RESULTS.md).

The next confirmatory study should freeze paper-disjoint validation, calibration, and test partitions before evaluation; measure all actions in one controlled session with cold and warm timings; compare several model families and matched-budget controls; and use independent relevance and factuality labels. Keep BM25 as the default until an adequately powered held-out study shows a reliable benefit.

## Ethical considerations

Scientific sources can be wrong, incomplete, or superseded. A model's support label means textual relation under its task labels, not scientific truth. Retrieval and generated prose can overstate evidence. The interface should display source metadata, quoted spans, method, and uncertainty and allow abstention. Dataset licenses and figure rights must be checked item by item. User files require ownership isolation and durable deletion/recovery controls. No sensitive datasets or restricted raw assets belong in public artifacts.

## References

1. Thakur et al. “BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models.” NeurIPS Datasets and Benchmarks, 2021. https://arxiv.org/abs/2104.08663
2. Wadden et al. “Fact or Fiction: Verifying Scientific Claims.” EMNLP, 2020. https://aclanthology.org/2020.emnlp-main.609/
3. Dasigi et al. “A Dataset of Information-Seeking Questions and Answers Anchored in Research Papers.” NAACL, 2021. https://aclanthology.org/2021.naacl-main.365/
4. Jeong et al. “Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity.” NAACL, 2024. https://aclanthology.org/2024.naacl-long.389/
5. Jiang et al. “Active Retrieval Augmented Generation.” 2023. https://arxiv.org/abs/2305.06983
6. Asai et al. “Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection.” ICLR, 2024. https://openreview.net/forum?id=hSyW5go0v8
7. Tarsi et al. “SciOL and MuLMS-Img: Introducing a Large-Scale Multimodal Scientific Dataset and Models for Image-Text Tasks in the Scientific Domain.” WACV, 2024. https://openaccess.thecvf.com/content/WACV2024/html/Tarsi_SciOL_and_MuLMS-Img_Introducing_a_Large-Scale_Multimodal_Scientific_Dataset_and_WACV_2024_paper.html
8. “Cost-Aware Query Routing in RAG: Empirical Analysis of Retrieval Depth Tradeoffs.” 2026. https://arxiv.org/abs/2606.02581
9. “When is LLM-based reasoning retrieval worth the cost? Lightweight cost-aware query routing for retrieval-augmented generation.” Information Processing & Management, 2026. https://www.sciencedirect.com/science/article/pii/S0306457326006771

10. Burges et al. “Learning to Rank using Gradient Descent.” ICML, 2005. https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/
11. Karpukhin et al. “Dense Passage Retrieval for Open-Domain Question Answering.” EMNLP, 2020. https://aclanthology.org/2020.emnlp-main.550/
12. Khattab and Zaharia. “ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT.” SIGIR, 2020. https://arxiv.org/abs/2004.12832
13. Formal et al. “SPLADE: Sparse Lexical and Expansion Model for First Stage Ranking.” SIGIR, 2021. https://arxiv.org/abs/2107.05720
14. Izacard et al. “Unsupervised Dense Information Retrieval with Contrastive Learning.” TMLR, 2022. https://arxiv.org/abs/2112.09118

### Scientia 5 GPU development diagnostic

To test whether a small learnable scorer could use the observed ranking headroom, we trained a 12→32→16→1 FP32 MLP with pairwise RankNet loss. The feature vector combines BM25, TF-IDF and MiniLM scores/ranks with rank agreement and query-term coverage. CUDA execution used CuPy custom backpropagation on an RTX 3050; the model has 961 trainable parameters and was run with three seeds. A finite-difference check of three parameter gradients passed with relative errors below 0.05%. This is a GPU training feasibility result, not a large-model or transformer result.

The analysis restricted ranking outcomes and qrels to train and validation IDs. The validation candidate pool contained 211 query groups. Fixed TF-IDF scored nDCG@10 0.5580; simple base fusion scored 0.5665; residual RankNet averaged 0.5507 (seed SD 0.0224); direct learned fusion scored 0.5284 (SD 0.0223). The paired interval for mean residual minus base fusion was −0.0380 to +0.0062. The rank-50 proxy-negative sensitivity run scored 0.5224 (SD 0.0508). These validation numbers are exploratory because validation was used for early stopping and had prior action-selection use. The 140-query ArguAna test and all calibration/test qrels were excluded from this continuation.

The training objective treats unjudged candidates as proxy negatives only for sampling; they are not asserted to be confirmed irrelevant. The sensitivity result reinforces that the model's outcome depends on this incomplete-judgment assumption. The candidate pool also misses some known positives, and no model score can recover those missing documents. No end-to-end latency/Pareto claim is made because candidate generation cost and full request timing were not measured for this ranker.

Prior art includes pairwise neural learning to rank, dense dual encoders, late interaction, sparse expansion, and unsupervised dense retrieval. Therefore, combining standard lexical/dense retrieval signals in a small pairwise scorer is an engineering diagnostic, not a novel method. The project name “Scientia-EAR” does not imply scientifically validated evidence reasoning. No model promotion or deployment follows from this study.

### Bounded NFCorpus Transformer training follow-up

After the initial environment audit, a user-requested bounded training run used a custom two-layer, 128-dimensional Transformer bi-encoder implemented with CuPy and trained from random initialization on the RTX 3050 Laptop GPU. The locally cached MiniLM WordPiece tokenizer was reused, but no pretrained encoder parameters were available or loaded. The model trained for five epochs (540 Adam updates) on 2,590 official NFCorpus train queries and selected epoch 4 using 324 query-disjoint official development queries over the shared 3,633-document corpus. The official test qrels were not read. Nine finite-difference gradient probes across attention, feed-forward, LayerNorm and token embeddings had maximum relative error 0.00150.

The development result was poor: Transformer nDCG@10 was 0.02290 and Recall@100 was 0.06577, compared with full-corpus BM25 at 0.26816 and 0.20277. The paired query-bootstrap nDCG@10 difference was −0.24526 (95% percentile interval [−0.27692, −0.21446], 5,000 resamples). Peak process RSS was 0.78 GB and CuPy allocator reservation was 0.42 GB. This is evidence that actual CUDA Transformer training fits well within a 20 GB process budget, while the learned model does not replace BM25. The run is from-scratch and development-only; it does not establish pretrained fine-tuning, paper-disjoint transfer, or confirmatory superiority. Details and hashes are in the [model card](../model_cards/SCIENTIA_NFCORPUS_TRANSFORMER_CUPY_V1.md) and [training report](../reports/nfcorpus-transformer-cupy-v1.json).

### Frozen pretrained references and scratch-model diagnosis

Cached quantized ONNX exports enabled CPU-only, frozen-model comparisons on the same 324-query NFCorpus development split. Full-corpus all-MiniLM-L6-v2 scored nDCG@10 0.3036 and Recall@100 0.3030, versus BM25 at 0.2682 and 0.2028. BM25 plus the frozen dense ranking achieved nDCG@10 0.3099 and Recall@100 0.2871 at RRF constant 10, selected from four values on this same dev set. The MS MARCO MiniLM cross-encoder reranked BM25's top 50 and scored nDCG@10 0.2965; its Recall@100 remained 0.1790, the candidate pool's recall ceiling. These exploratory development results favor the frozen dense reference, but are not confirmatory and the RRF setting is dev-selected. Both local artifacts were inference-only exports; no pretrained fine-tuning or cross-encoder training occurred.

The scratch run's loss fell through epoch 4 and rose slightly at epoch 5, while nine finite-difference probes passed. Review found no identified backward-propagation or attention-mask defect. Its random distinct-document embedding cosine averaged 0.9874, indicating a highly anisotropic embedding space. Raw tokenizer measurements showed that 99.0% of corpus documents exceed the model's 96-token limit (median 358 tokens, 95th percentile 559); queries were shorter (median 6 tokens), with none exceeding the limit. Severe document truncation and weak representation learning from random initialization are leading explanations for the negative retrieval result. The training draw used 12,950 positive query-document slots per epoch out of 110,575 available positive judgments. These observations do not isolate one causal failure. A positive-only qrel set also leaves the false-negative rate among unjudged hard negatives unknown. Full timing, inputs, hashes, and per-model metrics are in the [diagnostic report](../reports/nfcorpus-transformer-diagnostics-v1.json) and [frozen-baseline model card](../model_cards/SCIENTIA_NFCORPUS_FROZEN_BASELINES_V1.md).

Pretrained fine-tuning remained unavailable after disk space recovered: PyTorch and Transformers were absent, only CPython 3.13 was registered (outside the current documented Windows PyTorch Python range), `PIP_NO_INDEX=1`, and the configured local HTTP(S) proxy was unreachable. No trainable pretrained checkpoint was cached. The local model files could therefore be used for frozen inference only.

## Release status

This manuscript describes a working engineering prototype and bounded research evidence. It is not a peer-reviewed paper. The final acceptance matrix and novelty audit document open scientific and deployment gates.

## Supplemental study: budgeted sparse evidence acquisition

### Research questions and contribution boundary

This study tests whether query-only direct utility routing and post-BM25 marginal-gain prediction can make paper retrieval cheaper without materially reducing ranking quality. It also tests whether conservative uncertainty scores add value over direct utility and a random policy matched by action frequency and measured latency. It does not test generated-answer sufficiency, cross-domain transfer, or dense/cross-encoder actions on a full held-out corpus. The contribution is a controlled SciFact empirical study of standard prediction and routing techniques; the utility objective and uncertainty penalty are not claimed as novel. A focused audit of 25 directly related works is in [the prior-art review](../novelty_audit_adaptive_acquisition_v2.md).

### Data and frozen protocol

The corpus contains 5,183 scientific abstracts. The 809 official SciFact train queries were grouped by shared positive evidence paper or identical normalized query, then split into 485 train, 162 validation, and 162 calibration queries. The official 300-query test partition was held until the protocol, operating points, model, and analysis were frozen. The test set contains 247 evidence-connected groups within test. A post-run audit found paper/query components shared across development and test, so these are not globally independent paper groups. Source hashes and the before-test freeze hash are recorded in the [split manifest](../data_cards/scifact-acquisition-splits-v1.json) and [freeze manifest](../protocols/adaptive-evidence-acquisition-freeze-v1.json); overlap counts are in the [audit report](../reports/scifact-acquisition-split-overlap-audit.json). The test qrels SHA-256 is `0864bb985e0ca2367ba217977e72004d549054b2b06666ed9d4825ac7c21284c`.

Judgments absent for a query-document pair are unjudged, not verified negatives. Standard retrieval metrics count only judged positives as relevant and report the resulting limited label coverage. This cannot estimate unknown relevant documents outside SciFact's qrels.

### Method

For query `q`, action `a`, and state `s`, let `Q(q,s)` be binary-relevance nDCG@10 and `C(a|s)` the measured incremental wall time. Marginal target values are paired offline outcomes:

`ΔQ(q,s,a) = Q(q,s after a) − Q(q,s)`.

The post-BM25 model predicts this target from query and post-BM25 lexical features, then can stop, fuse a TF-IDF ranking with BM25, or rerank the BM25 top 100 by TF-IDF. Ridge, Huber, gradient-boosted Huber, median quantile boosting, and logistic improvement classification were compared. Validation selected the gradient-boosted Huber model by marginal-gain MSE. Group-calibrated 90th-percentile absolute residuals provide an empirical conservative penalty; they are not called formal prediction coverage without exchangeability assumptions.

The initial-action comparator predicts each action's absolute nDCG@10 from query-only features. It selects

`a*(q) = argmax_a [Q̂(q,a) − λ · c̄_train(a) / c̄_train]`,

where action costs `c̄_train(a)` are training-partition mean timings. The policy does not execute all actions to obtain query-specific costs. Validation selected `λ=0.01` under a mean latency ceiling equal to 50% of always-BM25 validation latency; 25%, 75%, and 100% ceilings were sensitivity points. This is an aggregate budget target, not a per-query latency guarantee. The marginal policy uses `μ̂ − βr90 − λC`, with validation-selected `β=0.5` and `λ=0`. The uncertainty term is a heuristic risk adjustment; no conformal risk guarantee is claimed.

The action set is expanded BM25, normalized TF-IDF cosine, RRF (constant 60, top-50), and BM25 followed by top-100 TF-IDF reranking. All actions use the same in-memory corpus, CPU, and document representation. Costs include stage-zero feature extraction and the selected action path; index-build times are separately reported (BM25 1.43 s; TF-IDF 0.99 s). These are environment-specific warm wall-clock measurements. No usable GPU, encoder checkpoint, or authorized VS Code remote GPU session was available for a matched neural full-corpus run.

### Test results

| Policy | nDCG@10 | Recall@10 | MRR@10 | Mean ms/query |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0.6446 | 0.7678 | 0.6102 | 252.29 |
| TF-IDF | 0.6189 | 0.7735 | 0.5767 | 6.71 |
| RRF | 0.6356 | 0.7752 | 0.5967 | 258.84 |
| BM25 + TF-IDF rerank@100 | 0.6191 | 0.7735 | 0.5769 | 253.92 |
| Direct utility, 50% validation budget | 0.6349 | — | — | 129.95 |
| Marginal gain + uncertainty | 0.6445 | — | — | 252.30 |
| Random, action-frequency and latency matched | 0.6290 | — | — | 129.92 |

The direct utility policy reduced mean test latency by 122.35 ms (48.5%) relative to BM25, but its paired nDCG@10 difference was −0.00968, with a 95% bootstrap interval over within-test evidence-connected groups of [−0.02602, +0.00660]. The interval crosses the predeclared −0.01 noninferiority margin, so the policy **fails the noninferiority criterion**. Its realized mean latency (129.95 ms) also exceeded the validation ceiling (115.16 ms), showing the selected aggregate budget did not transfer as a hard cap.

The direct policy's difference from the matched random policy was +0.00592 nDCG@10 (95% within-test-group interval [−0.00305, +0.01487]); the interval includes zero. Marginal uncertainty versus the direct policy was +0.00958 [−0.00665, +0.02581], also inconclusive, and it used almost the same latency as BM25. The primary paired group randomization p-values were 0.245 (direct versus BM25), 0.251 (marginal versus direct), and 0.193 (direct versus randomized assignment); Holm-adjusted values were 0.578. The 247 test groups were clustered within test, but a post-run split audit found 91 positive evidence documents shared across train/test, 46 validation/test, 44 calibration/test, two exact normalized queries across train/test, and 196 test queries in cross-partition connected components. Thus the intervals do not account for all dependence between fitted development outcomes and test outcomes; inference is exploratory. No post-test policy changes were made.

These results do not establish a quality-preserving cost reduction, routing superiority, or an uncertainty benefit. The routing policy is not promoted or integrated into the default; BM25 remains the default. See the [test report](../reports/scifact-acquisition-test-v1.json), [development report](../reports/scifact-acquisition-development-v1.json), and [figures](figures/scifact-acquisition-test-v1-quality-cost.svg).

### Prior pilot failure and latency diagnosis

The earlier 30-query training-only router had a +0.076 nDCG@10 mean delta from BM25 but a paired interval [−0.044, +0.192], and it was slower than both BM25 and dense in that pilot. Its leave-one-out score was not independent validation. Small sample size, correlated query features, noisy outcome deltas, unselected utility cost coefficient, and forced lexical-first execution made its routing choices unstable.

The historical 6× dense speed advantage was not caused by rebuilding the lexical index in the comparison: both indexes were constructed outside the query-timing loop. It did compare a Python lexical path that scanned each document and fully ranked the corpus with FAISS vector search, so it confounded algorithm family and implementation efficiency. A postings-based lexical scorer now preserves the legacy score/rank exactly in regression cases. The API also had a separate per-request index rebuild, which was not part of the historical benchmark; frozen indexes are now cached by owner, version, and checksums with a bounded four-entry LRU. Even after the scorer change, the full-corpus BM25 path measured 252 ms/test query, while TF-IDF took 6.7 ms. Candidate-document text normalization is still repeated in the query path, so the BM25 timing remains an implementation-specific limitation rather than evidence that lexical ranking is inherently slow.

### Reproduction

Use CPython 3.13.7 with the versions pinned in [`requirements-adaptive.txt`](../requirements-adaptive.txt). The development action archive has SHA-256 `1a81c216e5e126f56650e458500b1186d6657f47aa1161893008450598d40acf`; the one-pass test ranking archive has SHA-256 `fb23f07445e77d738ffd21b451e29a1e4651999642aedb21d88d35790eb6f3ea`. The archives are local ignored research artifacts under `.codex-test/research/scifact/`; their paths and hashes are recorded in the reports. Commands for rebuilding the local development data and running the frozen held-out pipeline are in [the final experiment report](../SCIFACT_ACQUISITION_FINAL.md).

The frozen SciFact runner wrote and closed all 300 held-out query records, then returned a summary-only `KeyError` because the original test split manifest lacked `manifest_sha256`. We verified the gzip CRC and 300-row count, evaluated those saved outcomes once, and applied a metadata compatibility fix afterward. No SciFact retrieval was rerun and the policy/model/thresholds were not changed. Separately, the ArguAna GPU pipeline completed its full 1,406-query run and the grouped 140-query test evaluation; its distinct artifacts and pinned CUDA environment are in the [ArguAna study](../data_cards/ARGUANA_EXTERNAL_RETRIEVAL_V1.md).

### Limitations and answer to the research questions

For this SciFact acquisition experiment, RQ1 remains inconclusive: the test does not show marginal prediction outperforming direct utility at a strictly matched realized budget. RQ2 remains unresolved: the conservative policy and direct route are not statistically separable, and a clean expected-gain-only test comparator was not separately frozen as a distinct confirmatory endpoint. Dense and cross-encoder methods were not tested on its full corpus. A separate ArguAna run now covers full-corpus frozen dense, RRF, cross-encoder, and one train-only diagonal adapter, but the calibration fallback showed no adaptive gain. RQ4 (evidence-sufficiency calibration and unsupported scientific answers) was not part of the SciFact retrieval experiment. Training set size, calibration set size, and action depth were fixed rather than powered in a learning-curve study. Independent human evaluation, full-dataset claim verification with true neutral labels, QASPER selective-risk analysis, and broad multimodal evaluation remain separate open tasks.
