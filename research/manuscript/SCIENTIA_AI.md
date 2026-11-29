# Scientia AI: Evidence-Grounded Scientific Intelligence

**Research and engineering report · 28 November 2026**

## Abstract

Scientific assistants must retrieve useful evidence, preserve its provenance, and distinguish supported answers from speculation. Scientia AI combines owner-scoped PDF and corpus workflows with versioned retrieval experiments and experimental model serving. On 76 published MuLMS-Img queries over 43 eligible test figures, caption BM25 scored 0.868 known-target Hit@5. Dense captions scored 0.934, with an exploratory paired difference of +0.066 (95% interval 0.000 to +0.145). Dense captions scored lower at rank 1 and on MRR@10. Published human transcription BM25 scored 0.526 Hit@5. Independent graded relevance and visual-model evaluation remain open. A separate engineering smoke verified real authenticated CPU and GPU retrieval and lexical fallback.

## Research questions and related work

We ask whether dense caption representations improve known associated-figure retrieval over lexical ranking, whether extraction can yield attributable evidence, and whether the same artifact can be deployed safely for experimental retrieval. We expect visual evidence to help independently authored image-content queries. That hypothesis remains untested. MuLMS-Img supplies domain-expert associations. QASPER covers information-seeking questions over research papers. SciFact-Open's pooled evaluation highlights incomplete evidence coverage and the distinction between expert citation rationales and model-produced pooled highlights. [MuLMS-Img paper](https://openaccess.thecvf.com/content/WACV2024/papers/Tarsi_SciOL_and_MuLMS-Img_Introducing_a_Large-Scale_Multimodal_Scientific_Dataset_and_Models_for_Image-Text_Tasks_in_the_Scientific_Domain_WACV_2024_paper.pdf) · [QASPER](https://aclanthology.org/2021.naacl-main.365/) · [SciFact-Open](https://aclanthology.org/2022.findings-emnlp.347/)

## Architecture and reproducibility

A React workspace calls an authenticated Flask API with owner-scoped documents, versioned corpora and immutable evaluation manifests. The default CPU path ranks lexical evidence and supplies exact source spans to extractive QA. A separately enabled runtime verifies an operator-selected checkpoint by SHA-256, warms it in the background and retains one owner-scoped document embedding matrix. A separate authenticated model-readiness endpoint reports whether verification and a fixed embedding probe have passed. [Architecture](../../docs/SYSTEM_DESIGN.md) · [Reproduction commands](../../docs/upgrade/REPRODUCIBILITY.md)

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
