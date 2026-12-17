# Scientia AI 5.0 interview preparation

This study extends the earlier MLP diagnostic with a bounded Transformer training run. A two-layer CuPy bi-encoder trained from random initialization on the RTX 3050 within a 20 GiB process cap; it completed 540 updates but scored far below BM25 on development, so it was not promoted.

## 30-second summary

I trained a three-seed, 961-parameter pairwise ranking MLP and later a two-layer Transformer bi-encoder from scratch with CuPy on an RTX 3050. The Transformer used 0.78 GB peak process RSS and completed 540 updates within a 20 GiB cap; its NFCorpus dev nDCG@10 was 0.0229 versus BM25 0.2682, so the baseline remains.

## 2-minute summary

Scientia is a scientific research workspace whose application default remains CPU BM25. I later trained a small from-scratch Transformer with CuPy; this was not pretrained fine-tuning and its development result did not justify promotion.

The experiment uses only training and validation qids from a prior qrel-connected split. It combines three retriever scores/ranks with rank agreement and lexical coverage, then trains pairwise against known positives and sampled unjudged candidates. I label those candidates proxy negatives because unjudged does not mean irrelevant. The three-seed residual model scored 0.5507 nDCG@10, below simple fusion at 0.5665. The rank-50 negative sensitivity was 0.5224. Validation was used for early stopping and prior action selection, so these are development diagnostics only. Calibration and test labels were not consumed.

Pairwise RankNet, dense and sparse retrieval, and hybrid ranking all have established prior art. I make no novelty claim. The result is useful because it closes a feasibility question and prevents an unsupported promotion. Next, a confirmatory study needs a newly frozen independent dataset, complete label protocol, and enough resources for independent model and human review.

## 7-minute defense structure

1. **Question (1 min):** Can a compact learned scorer improve a common candidate pool?
2. **Data boundary (1 min):** Train/validation only; retrospective split caveats; no calibration/test qrels consumed.
3. **Method (1.5 min):** 12-32-16-1 MLP with RankNet loss, plus a two-layer from-scratch Transformer with CuPy custom gradients and BM25 hard negatives.
4. **Results (1 min):** Base fusion 0.5665 vs residual MLP 0.5507; on NFCorpus the from-scratch Transformer scored 0.0229 dev nDCG@10 vs BM25 0.2682, with paired delta -0.2453 and CI [-0.2769, -0.2145].
5. **Limits (1 min):** Small sample, incomplete judgments, candidate recall, validation reuse, no independent test, no latency measurement.
6. **Prior art (0.5 min):** Pairwise ranking and hybrid retrieval are established; no novelty claim.
7. **Decision (1 min):** Do not promote; retain BM25 default; propose a newly frozen independent study.

## 50 project-specific questions and answers

### Scope and integrity

1. **What is Scientia-EAR?** A working name for a small residual ranker over a fixed candidate pool; it does not establish evidence reasoning.
2. **What does the acronym mean?** Evidence-Aware Residual ranking, but “evidence-aware” is only a label for features and not a validated capability.
3. **What did this phase set out to prove?** GPU training feasibility and a careful development diagnostic, not superiority.
4. **Which GPU was used?** An NVIDIA RTX 3050 Laptop GPU with 6 GB VRAM.
5. **Was a pretrained transformer fine-tuned?** No. A separate two-layer Transformer bi-encoder was trained from random initialization with CuPy on the RTX 3050; it completed 540 updates within the 20 GiB process cap, but its NFCorpus dev nDCG@10 (0.0229) was far below BM25 (0.2682), so it was not promoted.
6. **Why not use Kaggle?** No credentials, CLI, or authenticated session was available, and the private checkpoint was not present locally.
7. **Was deployment attempted?** No; the task was research continuation only.
8. **What branch contains the work?** `upgrade/scientia-5-gpu-scientific-research`, based on the verified Scientia 4 commit.
9. **Did you access test labels?** The new oracle, training, and evaluation scripts filter to train/validation query IDs; they do not parse held-out outcomes.
10. **Why preserve the previous test?** Reusing it for design or selection would compromise its role as an evaluation set.

### Data and labels

11. **What data was used?** The available ArguAna corpus, queries, qrels, and a three-retriever ranking archive.
12. **How large is the benchmark?** 1,406 queries and 8,674 documents.
13. **How many development queries were used?** 844 train and 211 validation in the prior grouped manifest.
14. **Was the split prospectively created for this model?** No; it is a retrospective qrel-connected grouped split.
15. **What makes validation estimates exploratory?** Validation was used for prior action selection and for early stopping here.
16. **Are unjudged documents irrelevant?** No. They are unjudged; sampling them as proxy negatives is an assumption.
17. **Why sample proxy negatives at all?** Pairwise training needs a comparison item, but incomplete qrels make that comparison noisy.
18. **What did the sensitivity test change?** It required proxy negatives to rank at least 50th rather than 20th in a retriever list.
19. **What did that sensitivity show?** Residual nDCG fell to 0.5224 with larger seed variation, reinforcing dependence on negative sampling.
20. **Did candidate generation find all positives?** No. A small number of known relevant documents were absent from the union's top 100.

### Model and training

21. **What are the inputs?** Twelve score, rank, agreement, and lexical-coverage features.
22. **What is the architecture?** Fully connected 12→32→16→1 with ReLU hidden layers.
23. **How many parameters?** 961 trainable parameters.
24. **What loss is used?** Pairwise softplus RankNet loss over positive/proxy-negative pairs.
25. **Is RankNet new?** No. Pairwise neural learning to rank is established prior art.
26. **What role does the residual serve?** It corrects a fixed fused score using the MLP output; residual scoring itself is not novel.
27. **Why three seeds?** To expose some initialization/training variability; three is not enough for precise generalization claims.
28. **What optimizer?** A manual AdamW-style CuPy update with gradient clipping and weight decay.
29. **How many training pairs?** The normal run formed 20,136 training and 4,968 validation pairs under its sampling rule.
30. **How was early stopping selected?** Validation pairwise loss, which makes validation results non-independent.

### Results and statistics

31. **What was the strongest validation baseline?** Simple base fusion at nDCG@10 0.5665 on the shared pool.
32. **How did TF-IDF perform?** nDCG@10 0.5580.
33. **How did the residual MLP perform?** Mean 0.5507 across seeds, with seed SD 0.0224.
34. **How did direct learned fusion perform?** Mean 0.5284, SD 0.0223.
35. **What was the residual-versus-base interval?** −0.0380 to +0.0062 for paired mean difference; exploratory and includes zero.
36. **Can we call base fusion superior?** No. The interval is uncertain and validation was reused.
37. **What does seed SD represent?** Spread among three training seeds, not a confidence interval over new queries or domains.
38. **Why no p-value claim?** Small retrospective validation and repeated selection do not support confirmatory inference.
39. **Was end-to-end latency measured?** No. Full request cost/Pareto trade-off was not measured for this ranker.
40. **What does the gradient check establish?** The tested analytic gradients agree closely with finite differences; it does not establish model quality.

### Prior art, limitations, and next steps

41. **What is DPR?** A dense dual-encoder retrieval approach; it is established prior art.
42. **What is ColBERT?** A late-interaction retrieval model that matches token representations at query time.
43. **What is SPLADE?** A sparse neural lexical expansion approach.
44. **What is Contriever?** An unsupervised dense retriever trained with contrastive learning.
45. **Does mixing these ranking signals make this work novel?** No. Hybrid score/rank fusion is established.
46. **What is the main failure mode?** Training labels are incomplete, so proxy negatives may include relevant documents.
47. **What is the main evaluation limitation?** No independent test result exists for this model.
48. **What is the appropriate product decision?** Do not promote; retain BM25 as default.
49. **What would a confirmatory study require?** A new frozen split, complete and audited judgments, matched baselines, more seeds, paired uncertainty, and held-out evaluation.
50. **What is the defensible contribution?** Reproducible CUDA feasibility work and a documented negative diagnostic with explicit leakage boundaries.

## Primary reading

- [RankNet](https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/)
- [BEIR](https://arxiv.org/abs/2104.08663)
- [DPR](https://aclanthology.org/2020.emnlp-main.550/)
- [ColBERT](https://arxiv.org/abs/2004.12832)
- [SPLADE](https://arxiv.org/abs/2107.05720)
- [Contriever](https://arxiv.org/abs/2112.09118)
