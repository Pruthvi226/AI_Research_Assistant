# Scientia AI final interview preparation

**Evidence cutoff:** 15 December 2026. This guide combines the Scientia 4.0 technical guide with the verified 5.0 work, including a two-layer CuPy Transformer trained from scratch within the 20 GiB process cap. It completed 540 updates but scored far below BM25 on development and was not promoted. No pretrained fine-tuning, cross-encoder training, confirmatory test evaluation, or GitHub push was completed.

## Current 30-second summary

Scientia is a scientific-paper research workspace with retrieval, evidence-grounded QA, claim verification, and figure-search experiments. The validated default remains a simpler lexical/CPU path. Earlier work found the SciFact adaptive router reduced mean latency by 48.5% but failed its predeclared noninferiority margin, and a grouped ArguAna study fell back to TF-IDF for every held-out query. A three-seed pairwise MLP scored 0.5507 nDCG@10 vs fixed fusion 0.5665. A later two-layer from-scratch CuPy Transformer trained 540 updates on RTX 3050 within the 20 GiB process cap, but NFCorpus dev nDCG@10 was 0.0229 vs BM25 0.2682. Neither learned model was promoted.

## Current two-minute explanation

The project is an existing React/FastAPI/PostgreSQL research workspace. It preserves authenticated document workflows, BM25 and extractive fallback, optional model registry, and controlled evaluation artifacts. The scientific work compared retrieval actions on SciFact and ArguAna, documented their split limits, and preserved negative results instead of selecting a better-looking outcome after test.

For the latest model diagnostic I first computed development-only candidate recall and an unattainable oracle, then trained a three-seed pairwise MLP. The follow-up Transformer run used official NFCorpus train/dev query partitions, CuPy backward propagation, 540 Adam updates, and a 20 GiB RSS cap. Nine finite-difference probes had maximum relative error 0.00150. On 324 dev queries, its best nDCG@10 was 0.02290 vs BM25 0.26816; paired delta -0.24526, 95% CI [-0.27692, -0.21446]. The official test qrels were not read. It was from scratch, not pretrained fine-tuning, and it was not promoted.

## Current five-minute research explanation

1. **Question:** Can an adaptive or learned component improve scientific evidence retrieval under a fair cost/quality comparison?
2. **Baseline and methods:** BM25/TF-IDF, dense MiniLM, RRF, reranking, and the small EAR score correction.
3. **Protocols:** Official SciFact test was used once and later shown to have cross-partition evidence/query overlap; ArguAna grouping was retrospective; the new EAR run used train/validation only.
4. **Results:** SciFact router failed NI despite −48.5% latency; ArguAna conservative fallback exactly selected TF-IDF; EAR validation did not beat fixed fusion.
5. **Decision:** No novel method or superiority established. Keep simpler baseline; identify what independent data and CUDA training environment would be needed for a next study.

## Thirty-minute technical defense

| Time | Topic | Evidence to show |
| --- | --- | --- |
| 0–2 min | Problem, product context and primary research question | Existing local architecture and task boundaries; no broad “scientific truth” claim. |
| 2–5 min | Related work / novelty boundary | RankNet, LambdaRank/MART, DPR, Contriever, E5/BGE, SPLADE, ColBERT and adaptive-RAG overlap. State that combining them is not novelty. |
| 5–9 min | Dataset sources, leakage and held-out protocols | SciFact overlap audit; qrel-connected ArguAna retrospective groups; NFCorpus zero-test blocker; QASPER/SciFact-Open prior test use. |
| 9–13 min | Retrieval model formulation | BM25, cosine bi-encoder, RRF, RankNet pair probability, residual score; describe what is and is not stage-available. |
| 13-17 min | GPU diagnostic and resource audit | RTX 3050 6GB, CuPy MLP and from-scratch Transformer; 540 updates, 0.78 GB peak RSS, gradient check. Distinguish this from pretrained fine-tuning. |
| 17-21 min | Quantitative results and uncertainty | SciFact failed NI; ArguAna fell back to TF-IDF; EAR below fusion; NFCorpus Transformer 0.0229 vs BM25 0.2682 nDCG@10, paired dev CI [-0.2769,-0.2145]. |
| 21–24 min | Claim verification, QA, UQ and multimodal evidence | Report historical metrics with denominators and coverage; distinguish automated text metrics from independent semantic/human review. |
| 24-27 min | Prototype and systems design | FastAPI/React/Postgres/pgvector, registry, CPU fallback and tests. The CuPy checkpoint is not integrated; ORT CUDA DLL issue remains. |
| 27-29 min | Failure analysis and decision | Why BM25 remains stronger; unjudged negatives, dev-only selection, no paper-disjoint generalization or promotion. |
| 29-30 min | Next valid experiment and questions | Supported PyTorch CUDA environment for pretrained fine-tuning, frozen unused benchmark, and independent evaluation; do not reopen old test qrels. |

### Mathematical derivations to be ready to explain

- **Cosine retrieval:** `sim(q,d)=zqᵀzd/(||zq||₂||zd||₂)`; if both vectors are unit norm, this is just the dot product.
- **InfoNCE:** for positive `d+` among `B` candidates, `Lᵢ=−log exp(sim(qᵢ,dᵢ+)/τ) / Σⱼ exp(sim(qᵢ,dⱼ)/τ)`. False negatives in the denominator bias training; query grouping and known qrels matter.
- **RankNet:** `P(i>j)=σ(sᵢ−sⱼ)`; binary cross-entropy penalizes a wrong ordering. It is a training surrogate, not direct nDCG optimization.
- **Residual score:** `S(q,d)=S₀(q,d)+γfθ(x(q,d))`. Compare residual and direct learning; regularization cannot create evidence absent from candidate generation.
- **nDCG:** `DCG@k=Σᵢ≤k (2^{relᵢ}−1)/log₂(i+1)`; divide by ideal DCG. Labels/judgment coverage define what this metric means.
- **Paired bootstrap:** resample the same independent units for both methods; sample papers/groups when those create dependence. The observed interval is not a posterior probability.
- **Calibration:** Brier is mean squared probability error; ECE averages confidence/accuracy gaps in chosen bins and is sample/bin sensitive.
- **Latency:** report cold start, model/index load, preprocessing, host-device transfer and synchronized inference separately, plus total endpoint cost.

## Leadership Principles: evidence-based STAR examples

Use these examples only if they accurately describe your own role. They are framed as technical project outcomes and do not claim customers, team size or business impact.

| Principle | Situation / task | Action | Result |
| --- | --- | --- | --- |
| Customer Obsession | Research users need traceable sources and should not receive unsupported evidence. | Preserve owner-scoped documents, citation spans, abstention/fallback behavior and clear experimental labels. | Existing application keeps provenance and simpler fallback paths; scientific QA correctness still needs human review. |
| Ownership | Router evaluation looked promising on latency but had quality and split risks. | Complete the paired metric/CI and audit the source-paper/query overlap. | Reported failed noninferiority and exploratory status rather than promoting the router. |
| Invent and Simplify | A costly learned selector was considered for a fixed candidate pool. | Establish an oracle upper bound, train a small residual diagnostic, and compare with simple fusion. | Fixed fusion remained strongest; avoided complexity without measured gain. |
| Are Right, A Lot | Grouping choices can change apparent generalization. | Inspect qrel-connected groups and compare the partition to original query/paper boundaries. | Found retrospective ArguAna grouping and SciFact cross-partition overlaps; narrowed claims. |
| Learn and Be Curious | Need determine what the 6GB GPU can support. | Audit dependencies and weights, then implement a small CuPy Transformer with measured memory and checked gradients. | Trained 540 updates within budget; gradient check passed, but retrieval result was negative. |
| Insist on Highest Standards | Pairwise ranker could overstate evidence by treating unlabeled as negative. | Explicitly label proxy negatives and run rank-floor sensitivity. | Sensitivity degraded; result presented as a limitation, not a win. |
| Think Big | Project spans retrieval, verification, QA, UQ and multimodal search. | Maintain separate component and acceptance gates rather than one aggregate quality claim. | Failures and partial evaluations stay visible in the final ledger. |
| Bias for Action | A test run had unexplained quality/cost trade-off. | Run the analysis and artifact verification already authorized, then commit reproducibly. | Produced a reviewable local record; external push remains blocked by credentials/network. |
| Frugality | GPU/space/time is limited. | Use the local RTX 3050 and a compact CuPy Transformer under a 20 GiB cap; stop when the development result loses to BM25. | Completed a bounded run in 0.78 GB RSS and retained the stronger baseline after negative results. |
| Earn Trust | Users/interviewers need exact scope. | Record split, model, metric, interval, test reuse and source hashes. | Reports distinguish historical test, exploratory validation and blocked experiments. |
| Dive Deep | A cached ONNX model appeared to offer GPU inference. | Inspect ORT provider initialization and CUDA DLL dependencies. | Found missing `cublasLt64_13.dll`; current session falls back to CPU. |
| Have Backbone; Disagree and Commit | Requested final result may be expected to be superior. | Keep the baseline after learned models fail; report failed hypotheses. | No unsupported promotion or novelty claim. |
| Deliver Results | Research package needed runnable artifacts and regression evidence. | Preserve scripts, reports, checkpoints, manifest and run commands; execute backend/frontend checks. | Backend 86 pass/3 skip/16 subtests; frontend 7 tests, lint and build pass. |

## Verified resume bullets

- Evaluated a validation-selected retrieval router on 300 official SciFact test queries: reduced mean CPU latency 48.5%, but nDCG@10 changed −0.00968 (95% grouped interval [−0.02602, +0.00660]) and failed the prespecified −0.01 noninferiority gate; subsequent overlap audit limits generalization claims.
- Compared seven retrieval actions on a retrospective qrel-grouped BEIR ArguAna evaluation (140 held-out queries/groups); TF-IDF achieved 0.5360 nDCG@10 at 47.31 ms/query and the calibrated adaptive policy selected it on every query, showing no routing gain.
- Trained and gradient-checked CuPy models on the RTX 3050 within a 20 GiB process cap: the three-seed MLP remained below fixed fusion, and the two-layer Transformer completed 540 updates but scored 0.0229 dev nDCG@10 vs BM25 0.2682; kept the stronger baseline.
- Ran the existing backend/frontend validation for the local research prototype: backend 86 passed, 3 skipped and 16 subtests; frontend 7 passed with lint and build clean.

## Earlier verified project guide (historical context)

The next section preserves the earlier interview material. Treat its Scientia 4-era results and scripts as historic evidence, not experiments newly repeated in the final mission.

## Historical Scientia 4.0 interview material

This guide describes only code and measurements in the repository. The SciFact direct router reduced test latency but failed the predeclared noninferiority gate, and a separate grouped ArguAna GPU evaluation's calibration fallback selected TF-IDF for every test query, showing no adaptive gain. Both are negative retrieval-policy results; BM25 remains the product default. Production deployment and independent human review are not complete.

## Project explanations

### 30 seconds

Scientia is a scientific research workspace with source-grounded PDF QA and a retrieval lab. Its default path uses CPU BM25 and extractive answers, with optional checksum-verified neural models. I ran a SciFact experiment over 809 development queries and a frozen 300-query test; the query-only router cut mean latency by 48.5%, but failed the predeclared nDCG@10 noninferiority gate, and an overlap audit made the inference exploratory. A second grouped ArguAna study ran seven actions across 140 held-out groups with CUDA neural inference. The calibrated fallback chose TF-IDF for every query and exactly matched its baseline, so the study showed no routing gain. BM25 remains the product default.

### 2 minutes

Scientific question answering needs both retrieval quality and evidence discipline. I built on an existing research assistant instead of replacing it: the React workspace remains, while the service gained a FastAPI route layer, owner-scoped storage, corpus versioning, reproducibility manifests, optional Postgres/pgvector, and an offline training/evaluation path. The default is CPU BM25 with extractive QA. Neural retrieval and models load only through an operator-selected, checksum-verified registry entry.

For evaluation, I kept the official QASPER test split and paper-aware claim partitions. On 1,451 QASPER test questions, grounded generation scored Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage; extraction scored 0.115 and 0.194 at 97.9% coverage. On SciFact-Open judged evidence pairs, three fine-tuned DeBERTa seeds scored cited macro F1 between 0.713 and 0.741, but the held-out population contains support and contradiction labels only. A matched 13-figure study favored dense captions in MRR, but it used nine caption-informed queries and is exploratory.

I do not claim a new routing algorithm. The SciFact router's validation-selected 50% latency budget achieved 129.95 ms/query on test versus 252.29 ms for BM25, but the nDCG@10 difference was −0.00968 with a 95% within-test-group interval [−0.02602, +0.00660]. It failed the −0.01 noninferiority gate, and differences against marginal uncertainty and a matched random route were inconclusive. A post-run audit found cross-partition evidence-paper/query overlap, which makes those intervals exploratory. I kept BM25 as default. Calibration selected a zero NLI threshold and changed no QA output. Cross-domain retrieval, independent human evidence review, true-neutral test labels, and hosted deployment remain open.

### 5 minutes

Use [`SCIENTIA_4_TECHNICAL_PRESENTATION.md`](SCIENTIA_4_TECHNICAL_PRESENTATION.md) as the eight-slide outline. Lead with the problem, explain the baseline and controls, report the QASPER trade-off, then state the unsupported claims and the next experiment.

### 15-minute research defense

1. **Problem (2 min):** Find and present scientific evidence while controlling cost and unsupported statements.
2. **System (3 min):** Authenticated workspace, immutable research corpus, BM25/extractive fallback, optional model registry, and isolated training/evaluation jobs.
3. **Protocol (3 min):** Official QASPER test, paper-screened SciFact cohorts, matched figure candidates, source hashes, model revisions, and explicit unjudged-item handling.
4. **Results (3 min):** QASPER scores and coverage; three-seed NLI results; matched figure pilot. Explain denominators and limitations.
5. **Failures (2 min):** Zero-threshold QA gate, no true-neutral held-out labels, low/underpowered figure sample, inconclusive train-only router replay, failed selective-reranking pilot, and no production load evidence.
6. **Next study (2 min):** Pre-register paper-disjoint partitions; compare fixed, complexity, confidence, random matched-budget, and learned routes on independent data; measure costs; collect independent evidence judgments.

## Concept reference

| Topic | Concise explanation |
| --- | --- |
| Probability | A model's probability is a score under its learned distribution; it is not automatically a calibrated chance of truth. |
| Bayes' rule | Updates prior odds using likelihood evidence: `P(H|E)=P(E|H)P(H)/P(E)`. Priors and likelihood assumptions matter. |
| Mean and variance | The mean summarizes center; variance measures spread. Correlated papers reduce the effective sample size. |
| Confidence interval | A procedure's interval coverage under repeated sampling. A 95% bootstrap interval is not a 95% probability that a fixed parameter lies inside this particular interval. |
| Hypothesis test | Compare observed data to a null model using a prespecified statistic and error rate. Statistical significance does not imply practical importance. |
| Multiple testing | Repeated comparisons raise false-positive risk. Correct confirmatory families or label exploration clearly. |
| Linear algebra | Embeddings are vectors; cosine similarity is the normalized dot product. Matrix multiplication scores a query vector against document vectors. |
| TF-IDF | Weights terms by within-document frequency and inverse corpus frequency. It is sparse and lexical. |
| BM25 | Saturated term-frequency weighting with document-length normalization. It provides a strong low-cost lexical baseline. |
| Precision@k | Relevant retrieved items divided by `k`; focuses on the top of the ranking. |
| Recall@k | Relevant items found in the first `k` divided by all judged relevant items. It depends on complete relevance labels. |
| MRR | Mean reciprocal rank of the first known relevant item. Positive-only judgments can overstate performance. |
| nDCG | Discounted gain normalized by an ideal ranking; supports graded relevance. Its meaning depends on the judgment protocol. |
| Embedding | A learned dense representation intended to place related inputs near each other. Similarity reflects training data and objective. |
| Transformer attention | `softmax(QKᵀ/√d)V` combines values using learned query-key compatibility. Full self-attention scales quadratically with token length. |
| Contrastive loss | InfoNCE raises similarity of a query-positive pair relative to negatives. In-batch negatives can include false negatives. |
| Hard negative | A nonrelevant item that scores highly for the query. Mining helps discrimination but requires label review. |
| Cross entropy | `-Σ y_c log p_c`; penalizes probability assigned away from the gold class. Class weighting changes the effective objective. |
| Overfitting | Improvement on training data that fails to generalize. Separate validation, calibration, and test sets reduce reuse. |
| Regularization | Constrains complexity or weights to improve generalization; examples include weight decay and early stopping. |
| Calibration | Predicted probabilities match empirical frequencies across groups. Accuracy and calibration are different properties. |
| Brier score | Mean squared error of probability vectors against one-hot labels. Lower is better; class prevalence matters. |
| ECE | Bin-based average confidence/accuracy gap. It is sensitive to bin choice and sample size. |
| Temperature scaling | Divides logits by a scalar fitted on calibration data. It changes confidence but not argmax classes. |
| Selective prediction | Model answers only above a confidence threshold. Report risk against coverage, not accuracy alone. |
| Bootstrap | Resamples evaluation units to estimate uncertainty. Resample papers when papers induce within-group dependence. |
| NLI | Predicts entailment, contradiction, or neutral for a premise-hypothesis pair. It evaluates text relation, not domain truth. |
| RAG | Retrieves external passages and conditions generation on them. Retrieval quality and generation faithfulness need separate checks. |
| OCR | Converts pixels to text. Output coverage does not measure transcription accuracy; use reference text for CER/WER. |
| CLIP | Learns aligned image/text representations from contrastive pairs. It may miss specialized chart semantics or text. |
| Latency | Wall time to complete a request. Separate cold start, queue wait, model inference, and total response. |
| Throughput | Completed requests per unit time under a stated concurrency and workload. It can hide high tail latency. |
| ANN | Approximate nearest-neighbor search reduces retrieval cost with possible recall loss. Measure recall and index build/memory cost. |

## 100 project-specific questions with answers

### Statistics and experimental design

1. **What is the independent unit in QASPER?** The paper, because multiple questions from a paper share context and errors.
2. **Why cluster bootstrap by paper?** Query resampling treats within-paper questions as independent and can understate uncertainty.
3. **Why report intervals around a metric difference?** They show plausible uncertainty in a paired comparison and whether zero remains compatible with the data.
4. **What does a 95% bootstrap interval mean?** Under the bootstrap procedure and sampling assumptions, the interval method targets 95% repeated-sample coverage; it is not a posterior probability statement.
5. **Why paired rather than independent bootstrap?** Both methods answer the same queries, so resampling query/paper units jointly preserves the paired comparison.
6. **Why keep validation, calibration, and test partitions distinct?** Model selection, confidence fitting, and final performance estimation use different information.
7. **What is leakage in this project?** Shared papers or normalized claim text across fitting and evaluation can make retrieval or classification appear to generalize.
8. **What did the QASPER result show?** Grounded generation scored 0.233 Answer F1 and 0.289 Evidence F1 on 1,451 official test questions at 89.2% coverage.
9. **Was that a clean quality win?** It improves reference scores but answers fewer questions; at matched 87.5% mask it still scores 0.233/0.297 versus extraction 0.130/0.218.
10. **Why did the NLI QA gate fail to help?** Calibration selected a threshold of zero, so generated outputs and metrics did not change.
11. **What is a false discovery risk in multiple ablations?** Selecting the best from many tests inflates the chance of a chance win; preregister a small confirmatory set.
12. **Why use several training seeds?** To separate initialization/training variability from a single favorable run.
13. **Are three seeds enough for a strong claim?** They give a first variability estimate, but more seeds and independent data may be needed for precise claims.
14. **Why not call the 13-figure result statistically conclusive?** It has nine queries across five papers and is caption-informed.
15. **What is an effect size?** A magnitude of difference in a meaningful unit, interpreted with its interval and task population.

### Information retrieval

16. **Why BM25 as default?** It is a fast, keyless CPU baseline with stable source traceability.
17. **How does BM25 differ from TF-IDF?** BM25 saturates term frequency and length-normalizes; TF-IDF uses vector weighting and often cosine ranking.
18. **What does BM25 score mean?** A query-document relevance score based on term matches; values are not calibrated probabilities.
19. **Why use cosine for dense retrieval?** With L2-normalized vectors, cosine equals the dot product and ranks angular similarity.
20. **What does RRF do?** It combines ranks using reciprocal rank contributions, reducing dependence on incompatible score scales.
21. **What does cross-encoder reranking add?** It jointly scores a query and each candidate, often improving local ordering at additional per-candidate cost.
22. **Why is reranking expensive?** Each query-candidate pair runs through a joint transformer; cost grows with candidate count.
23. **What does nDCG@10 measure?** Discounted, gain-weighted relevance in the top ten, normalized by the ideal top-ten ranking.
24. **What is the caveat of the SciFact retrieval pilot?** Thirty queries from the official train partition and a restricted gallery make it exploratory, not held-out.
25. **What does the reranked result show?** nDCG@10 was 0.738 for reranked fusion versus 0.616 for BM25 in the small pilot; its interval spans zero.
26. **How do you handle unjudged pairs?** Keep them unjudged; do not silently treat missing labels as irrelevance.
27. **What is a hard negative?** A high-scoring candidate labeled nonrelevant under the benchmark protocol.
28. **How can hard negatives harm training?** A potentially relevant but unjudged passage may be mislabeled and teach the model the wrong boundary.
29. **Why use paper-disjoint splits?** They test transfer to unseen papers rather than memorization of document-specific patterns.
30. **How would you evaluate 100k papers?** Freeze a corpus and workload, measure index build, memory, recall, p50/p95/p99, throughput, and cost on a capable host.

### Neural models and optimization

31. **What is a bi-encoder?** It encodes queries and documents separately so document vectors can be cached and searched efficiently.
32. **What is a cross-encoder?** It processes query and candidate jointly for more expressive but slower relevance scoring.
33. **What is InfoNCE?** A softmax classification loss that makes the positive more similar than negatives at a temperature-scaled logit.
34. **What does temperature control?** The sharpness of the contrastive softmax; lower temperatures emphasize similarity gaps.
35. **What is in-batch negative sampling?** Other examples' positive documents serve as negatives for the current query.
36. **Why can in-batch negatives be false?** Two queries may share a relevant document even if only one pair is labeled positive.
37. **Why normalize embeddings?** It constrains vector length and makes dot-product ranking equal cosine similarity.
38. **What is gradient clipping?** Rescaling gradients above a norm threshold to reduce unstable updates.
39. **What is early stopping?** Stop when a validation measure stops improving, then restore the best checkpoint.
40. **What belongs in a recoverable checkpoint?** Model, optimizer, scheduler, RNG state, step, config, data manifest, and checksums.

### Claim verification and uncertainty

41. **What are the NLI classes?** Entailment/support, contradiction/refutation, and neutral/insufficient evidence.
42. **Does NLI prove a paper claim true?** No. It measures a model's relation judgment between text inputs.
43. **Why separate cited evidence from retrieved evidence?** Cited evidence tests classification on supplied pairs; retrieved evidence includes retrieval misses and candidate selection.
44. **What did three fine-tuned seeds score on SciFact-Open cited pairs?** Macro F1 0.713–0.741 for judged support and contradiction pairs.
45. **Why is that not three-class validation?** The held-out pool has no gold neutral class, so neutral recall is not estimable.
46. **What is temperature scaling?** Fit a single logit temperature on a calibration set to improve probability calibration without changing rankings.
47. **Why did lexical temperature scaling remain rejected?** It increased Brier score and ECE in the paper-disjoint diagnostic.
48. **What is Brier score?** Mean squared error between predicted class probabilities and one-hot labels.
49. **What is ECE's weakness?** It depends on binning and can hide subgroup miscalibration.
50. **What does a risk-coverage curve show?** Error or unsupported risk as the system answers a larger fraction of queries.
51. **Why include abstention?** It can reduce unsupported answers when evidence confidence is low, at the cost of coverage.
52. **What is calibration data for?** Fitting confidence transformations or thresholds without touching the test labels.
53. **What happens if the calibration population shifts?** The mapping between score and correctness can change, invalidating confidence estimates.
54. **What is an oracle threshold?** A threshold chosen with test labels; it is an upper-bound diagnostic and not deployable evidence.
55. **How should support confidence be presented?** As model-estimated evidence relation with method and calibration scope, never as probability that scientific truth is established.

### QA and evidence

56. **What is the difference between Answer F1 and Evidence F1?** Answer F1 compares answer tokens to references; Evidence F1 compares retrieved/cited passages to reference evidence.
57. **Why does citation correctness need a separate audit?** A matching passage identifier can still fail to support the exact answer claim.
58. **What does the QASPER test result say about coverage?** Grounded generation answered 89.2%; extraction answered 97.9%.
59. **Why keep the extractive fallback?** It is keyless and can return source text spans even when generation credentials are missing.
60. **How to separate retrieval and generation errors?** Use oracle-evidence QA and compare it with retrieved-evidence QA under the same generator.
61. **What is answerability detection?** Predicting whether the available evidence supports a response, then answering, retrieving more, or abstaining.
62. **Why is reference overlap not factual correctness?** References may omit valid paraphrases or accept text that still misstates evidence.
63. **What is multi-hop evidence aggregation?** Combining multiple passages to support a claim that no single passage fully establishes.
64. **What is a citation-constrained generator?** A generator restricted to supplied evidence IDs and validated spans; it still requires entailment review.
65. **How can prompts be injected through a paper?** Document text may contain instructions; treat it as untrusted data and never execute its directives.

### Multimodal evaluation

66. **What is the difference between caption and image retrieval?** Caption retrieval searches text descriptions; image retrieval embeds or analyzes pixels.
67. **Did the 76-query dense caption run evaluate pixels?** No, it used text captions and did not establish vision-model performance.
68. **What did the 13-figure matched gallery compare?** Caption BM25, dense captions, actual Tesseract OCR, CLIP, and equal RRF on the same nine-query/five-paper set.
69. **Why keep queries caption-informed labeled?** They can favor caption text and inflate apparent transfer to natural visual questions.
70. **Why is eight-of-nine OCR nonempty not OCR accuracy?** Output presence says nothing about character correctness, symbols, or retrieval relevance.
71. **What is CER?** Edit distance at the character level divided by reference character count.
72. **What is WER?** Word edit distance divided by reference word count.
73. **Why must figure rights be checked per item?** A paper-level license may exclude third-party figures or impose distinct conditions.
74. **How do you treat missing figure judgments?** Leave pairs unjudged and avoid labeling them irrelevant.
75. **What would support H4?** A larger rights-cleared held-out image gallery, independent visual queries, graded judgments, matched candidates, and paired paper-level intervals.

### Serving and system design

76. **Why keep training offline?** Training has resource and data controls that do not belong in an API request path.
77. **Why separate worker from API?** It bounds long jobs and isolates failures; durability still requires persisted leases and recovery.
78. **Why not claim async makes inference faster?** CPU inference remains compute-bound; async can improve I/O concurrency but not the model's compute time.
79. **What is readiness versus liveness?** Readiness says dependencies/model are usable; liveness says process is alive.
80. **Why hash model artifacts?** It detects changed or corrupted weights before loading.
81. **What is model fallback?** Return the lexical route when the neural candidate is unavailable, busy, or times out, and label the actual path.
82. **Why disable neural promotion by default?** Existing evidence is bounded and incomplete; no production model candidate passed promotion gates.
83. **What does connection pooling solve?** It reuses database connections and bounds resource use; it does not fix slow queries by itself.
84. **Why use Alembic?** It versions schema changes and supports explicit migrations and rollback planning.
85. **Why is PostgreSQL insufficient for durable PDFs?** The database stores metadata; binary files still need durable object or mounted storage and backup.
86. **What did the API benchmark measure?** Local loopback workflows on a single host, not hosted production capacity.
87. **How report p95?** Give workload, concurrency, hardware, sample size, and cold/warm definition; show errors and fallbacks too.
88. **What is backpressure?** Rejecting or queueing excess work before resources are exhausted.
89. **How protect tenant data?** Derive ownership from the authenticated session and include owner conditions in every storage query and artifact path.
90. **What does a clean CI run prove?** Only the workflow checks that ran at that commit, platform, and configuration.

### Project decisions and failure analysis

91. **What is the strongest verified project result?** A working local stack with 79 passing backend tests and QASPER official-test measurements; choose based on the interview question.
92. **What is the largest scientific gap?** The direct router failed the predeclared quality noninferiority criterion, and its 50% validation latency budget exceeded its cap on test. The study also lacks a second dataset, a full-test dense baseline, and human judgments.
93. **What did Windows testing uncover?** Long SHA-nested image paths exceeded path limits; compact hash directories and a legacy lookup fixed the issue.
94. **How preserve old figure files?** `figure_folder` checks existing full-hash paths before returning the new compact path.
95. **Why update CI for `httpx2`?** Starlette 1.10's `TestClient` explicitly requires it; installing only `httpx` did not satisfy the test runtime.
96. **What security issue was found in npm dependencies?** `npm audit` reported critical `cross-spawn` and moderate `terser` advisories; a compatible lockfile update removed the findings.
97. **Why not push the branch now?** The configured GitHub token is invalid and the authenticated account could not be verified.
98. **What are the leading Leadership Principles supported by project evidence?** Dive Deep, Insist on the Highest Standards, Frugality, and Ownership are relevant to the measured tests and explicit limits; describe these as project choices, not employer experience.
99. **What STAR story is safe to tell?** Situation: prototype had incomplete research evidence; Task: make it reproducible; Action: froze data manifests, test cohorts, and reports; Result: this branch records measured benchmarks and explicit open gates. Do not claim personal impact beyond your actual contribution.
100. **What would you do next?** Keep BM25 as default, acquire a second licensed scientific retrieval benchmark and independent evidence judgments, then preregister a fresh cost-matched evaluation. Do not retune against the completed SciFact test.

## Leadership-principle evidence prompts

Use only if the described work is genuinely yours. Do not present repository artifacts as proof of company work or measured business impact.

- **Customer Obsession:** Explain how source links and abstention help a researcher inspect answers.
- **Ownership:** Explain the end-to-end workflow and data recovery choices you personally made.
- **Dive Deep:** Explain why a zero NLI cutoff and missing neutral class change the conclusions.
- **Invent and Simplify:** Explain the offline experiment CLI and keyless BM25 fallback.
- **Learn and Be Curious:** Explain what the novelty audit changed in the framing.
- **Highest Standards:** Explain immutable manifests, paper split checks, and the decision to report inconclusive results.
- **Frugality:** Explain CPU-first retrieval and bounded reranking.
- **Deliver Results:** Cite only tests, artifacts, or features you can demonstrate.
- **Have Backbone; Disagree and Commit:** Describe how you would retain a negative result even if it weakens the headline.

## Resume bullets based on repository evidence

- Built a React and FastAPI scientific research workspace with owner-scoped documents, versioned corpora, CPU BM25 retrieval, extractive QA, and optional checksum-verified neural inference.
- Evaluated evidence-grounded QA on 1,451 official QASPER test questions, recording Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage versus 0.115/0.194 at 97.9% coverage for extraction.
- Fine-tuned three DeBERTa-v3-small seeds for claim/evidence classification; measured 0.713–0.741 cited macro F1 on a held-out support/contradiction cohort, while documenting missing true-neutral recall and independent factuality review.

## SciFact acquisition study: interview notes

- **Design:** 809 official SciFact train queries were grouped by positive evidence paper or normalized query text into train/validation/calibration partitions of 485/162/162. The official 300-query test was evaluated once after a hash-checked freeze; 247 test groups were the resampling units.
- **Primary result:** the direct utility policy reached nDCG@10 0.6349 at 129.95 ms/query; BM25 reached 0.6446 at 252.29 ms. The quality delta was −0.00968 [−0.02602, +0.00660], so noninferiority at −0.01 failed. The mean latency reduction was 48.5%, but the policy exceeded its 115.16 ms validation ceiling on test.
- **Negative controls:** marginal uncertainty was statistically inconclusive versus direct utility. A random policy matched by validation action frequency and test latency had nDCG@10 0.6290; the direct-minus-random interval crossed zero.
- **Why the original router underperformed:** only 30 training queries, LOO instead of independent validation, noisy action deltas, a fixed latency coefficient, and lexical-first execution. The old benchmark built indexes once; the measured sixfold gap came from a full-scan Python lexical path versus vectorized FAISS, not repeated index construction.
- **Implementation:** postings-based lexical scoring preserves exact rankings against a reference scorer. Frozen corpus indexes now use a four-entry owner/version/checksum LRU. The project’s full backend suite passes 83 tests, with 3 skips and 12 subtests.
- **Boundaries:** only sparse retrieval was run on the full corpus. No full-test dense or cross-encoder, independent human sufficiency labels, true-neutral cohort, or cross-dataset evaluation was available. Do not call this a novel algorithm or a production improvement.
- **STAR story:** Situation: the 30-query router looked promising by mean score but was inconclusive and expensive. Task: evaluate a budgeted policy with a pre-frozen test protocol. Action: split the official training queries, measured paired action deltas and wall time, froze the test policy, and compared against fixed and random controls. Result: latency fell, but quality noninferiority failed; a later overlap audit found shared evidence papers across partitions, downgrading inference to exploratory. The default remained BM25. This demonstrates measurement discipline, not a product win.

## Revised resume bullets for this experiment

- Built a reproducible full-corpus SciFact retrieval study over 5,183 abstracts and 809 development queries, with a pre-frozen 300-query test; a post-run audit documented evidence-paper overlap across partitions and the resulting inference limitation.
- Reduced mean held-out retrieval latency by 48.5% with a query-only action router (252.29 to 129.95 ms/query); reported the −0.0097 nDCG@10 change and its [−0.0260, +0.0066] grouped interval, which failed the predeclared −0.01 noninferiority gate.
- Replaced BM25's query-time full-corpus scan with postings-based scoring and owner-scoped cached frozen indexes; verified ranking equivalence and passed 83 backend tests (3 skipped, 12 subtests).

## ArguAna external retrieval study: interview notes

- **Protocol:** full BEIR ArguAna corpus (8,674 documents), 1,406 queries, seven retrieval actions, 10,000 grouped bootstrap resamples, and 140 held-out groups. The global component graph used qrels, so the final partition is retrospective rather than an official untouched test.
- **Hardware and costs:** NVIDIA RTX 3050 6 GB; CUDA ONNX Runtime 1.32.0 and CuPy 14.2.0 for neural inference and dense scoring. Warm cross-encoder top-100 mean latency was about 2.55 seconds/query; its cold model load and corpus/index construction were recorded separately. Sparse actions ran on CPU.
- **Result:** validation selected TF-IDF as reference (nDCG@10 0.5580). Calibration triggered the conservative fixed-reference fallback. Test TF-IDF scored 0.5360 nDCG@10 at 47.31 ms/query. Since the policy chose TF-IDF for all queries, it matched the baseline exactly and showed no quality or cost improvement. The train-adapted MiniLM projection scored 0.2887 nDCG@10.
- **Independent-benchmark blocker:** NFCorpus grouping joined 3,214 of 3,237 queries into one component, leaving zero test queries. No NFCorpus metric was calculated; ArguAna was selected under a separate frozen protocol.
- **Interpretation:** this is a completed negative external retrieval experiment, not proof that adaptive routing cannot work. ArguAna qrels informed its group construction, and the GPU timings are hardware-specific. Keep BM25 as product default; the benchmark's best measured fixed action, TF-IDF, is only an offline study reference.

### Additional evidence-backed resume bullet

- Evaluated seven sparse, dense, hybrid and reranking actions on a 140-group BEIR ArguAna partition with CUDA neural inference; reported that calibration fell back to TF-IDF (nDCG@10 0.5360) with no routing gain, and documented the qrels-based retrospective grouping limitation.


## Additional Scientia 5 project-specific questions (101–150)

### Scope and integrity

101. **What is Scientia-EAR?** A working name for a small residual ranker over a fixed candidate pool; it does not establish evidence reasoning.
102. **What does the acronym mean?** Evidence-Aware Residual ranking, but “evidence-aware” is only a label for features and not a validated capability.
103. **What did this phase set out to prove?** GPU training feasibility and a careful development diagnostic, not superiority.
104. **Which GPU was used?** An NVIDIA RTX 3050 Laptop GPU with 6 GB VRAM.
105. **Was a pretrained transformer fine-tuned?** No. A separate two-layer Transformer bi-encoder was trained from random initialization with CuPy on the RTX 3050; it completed 540 updates within the 20 GiB process cap, but its NFCorpus dev nDCG@10 (0.0229) was far below BM25 (0.2682), so it was not promoted.
106. **Why not use Kaggle?** No credentials, CLI, or authenticated session was available, and the private checkpoint was not present locally.
107. **Was deployment attempted?** No; the task was research continuation only.
108. **What branch contains the work?** `upgrade/scientia-5-gpu-scientific-research`, based on the verified Scientia 4 commit.
109. **Did you access test labels?** The new oracle, training, and evaluation scripts filter to train/validation query IDs; they do not parse held-out outcomes.
110. **Why preserve the previous test?** Reusing it for design or selection would compromise its role as an evaluation set.

### Data and labels

111. **What data was used?** The available ArguAna corpus, queries, qrels, and a three-retriever ranking archive.
112. **How large is the benchmark?** 1,406 queries and 8,674 documents.
113. **How many development queries were used?** 844 train and 211 validation in the prior grouped manifest.
114. **Was the split prospectively created for this model?** No; it is a retrospective qrel-connected grouped split.
115. **What makes validation estimates exploratory?** Validation was used for prior action selection and for early stopping here.
116. **Are unjudged documents irrelevant?** No. They are unjudged; sampling them as proxy negatives is an assumption.
117. **Why sample proxy negatives at all?** Pairwise training needs a comparison item, but incomplete qrels make that comparison noisy.
118. **What did the sensitivity test change?** It required proxy negatives to rank at least 50th rather than 20th in a retriever list.
119. **What did that sensitivity show?** Residual nDCG fell to 0.5224 with larger seed variation, reinforcing dependence on negative sampling.
120. **Did candidate generation find all positives?** No. A small number of known relevant documents were absent from the union's top 100.

### Model and training

121. **What are the inputs?** Twelve score, rank, agreement, and lexical-coverage features.
122. **What is the architecture?** Fully connected 12→32→16→1 with ReLU hidden layers.
123. **How many parameters?** 961 trainable parameters.
124. **What loss is used?** Pairwise softplus RankNet loss over positive/proxy-negative pairs.
125. **Is RankNet new?** No. Pairwise neural learning to rank is established prior art.
126. **What role does the residual serve?** It corrects a fixed fused score using the MLP output; residual scoring itself is not novel.
127. **Why three seeds?** To expose some initialization/training variability; three is not enough for precise generalization claims.
128. **What optimizer?** A manual AdamW-style CuPy update with gradient clipping and weight decay.
129. **How many training pairs?** The normal run formed 20,136 training and 4,968 validation pairs under its sampling rule.
130. **How was early stopping selected?** Validation pairwise loss, which makes validation results non-independent.

### Results and statistics

131. **What was the strongest validation baseline?** Simple base fusion at nDCG@10 0.5665 on the shared pool.
132. **How did TF-IDF perform?** nDCG@10 0.5580.
133. **How did the residual MLP perform?** Mean 0.5507 across seeds, with seed SD 0.0224.
134. **How did direct learned fusion perform?** Mean 0.5284, SD 0.0223.
135. **What was the residual-versus-base interval?** −0.0380 to +0.0062 for paired mean difference; exploratory and includes zero.
136. **Can we call base fusion superior?** No. The interval is uncertain and validation was reused.
137. **What does seed SD represent?** Spread among three training seeds, not a confidence interval over new queries or domains.
138. **Why no p-value claim?** Small retrospective validation and repeated selection do not support confirmatory inference.
139. **Was end-to-end latency measured?** No. Full request cost/Pareto trade-off was not measured for this ranker.
140. **What does the gradient check establish?** The tested analytic gradients agree closely with finite differences; it does not establish model quality.

### Prior art, limitations, and next steps

141. **What is DPR?** A dense dual-encoder retrieval approach; it is established prior art.
142. **What is ColBERT?** A late-interaction retrieval model that matches token representations at query time.
143. **What is SPLADE?** A sparse neural lexical expansion approach.
144. **What is Contriever?** An unsupervised dense retriever trained with contrastive learning.
145. **Does mixing these ranking signals make this work novel?** No. Hybrid score/rank fusion is established.
146. **What is the main failure mode?** Training labels are incomplete, so proxy negatives may include relevant documents.
147. **What is the main evaluation limitation?** No independent test result exists for this model.
148. **What is the appropriate product decision?** Do not promote; retain BM25 as default.
149. **What would a confirmatory study require?** A new frozen split, complete and audited judgments, matched baselines, more seeds, paired uncertainty, and held-out evaluation.
150. **What is the defensible contribution?** Reproducible CUDA feasibility work and a documented negative diagnostic with explicit leakage boundaries.
