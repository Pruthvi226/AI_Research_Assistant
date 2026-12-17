# Model card: Scientia-EAR ArguAna development diagnostic v1

## Summary

Scientia-EAR is a small residual scoring MLP applied after a fixed union of expanded BM25, TF-IDF, and frozen MiniLM candidates. It learns pairwise ordering from ArguAna training qrels. The name expands to **Evidence-Aware Residual ranking**, but the implementation does not infer evidence semantics; its features are retrieval scores/ranks and term coverage. “Evidence-aware” is a working project label, not a validated capability claim.

## Intended use and limits

Use only to reproduce a development experiment and study candidate reranking. Do not use it for production retrieval, scientific claims, or performance claims on unseen domains. It was trained and evaluated only on ArguAna development partitions; there is no held-out test result for this model.

## Architecture and training

- Input: 12 scalar candidate/query features, including three retriever signals, rank fusion, score/rank disagreement, and lexical coverage.
- Network: fully connected 12→32→16→1 with ReLU hidden activations; 961 trainable parameters.
- Objective: pairwise softplus RankNet loss. Positives come from known relevant qrels; sampled unjudged candidates act as proxy negatives under an explicit assumption.
- Runtime: FP32 CuPy custom backpropagation on an NVIDIA RTX 3050 Laptop GPU; three random seeds (13, 29, 41). Gradient checks compared analytic and finite-difference gradients for three parameter probes.
- Early stopping: validation pairwise loss. Thus validation ranking metrics are exploratory and are not an unbiased generalization estimate.

## Data and evaluation

The grouped split contains 844 train, 211 validation, 211 calibration, and 140 test queries from 1,406 ArguAna queries. This model uses train and validation only. New scripts filter qrels and candidate records to development IDs. Calibration/test qrels are not parsed into training or evaluation outcomes. The underlying split is retrospective and qrel-informed from the prior study. Validation was previously used in action selection, and the ArguAna dataset's unjudged items are not confirmed nonrelevant.

On the validation candidate pool, residual RankNet averaged nDCG@10 0.5507 (seed SD 0.0224); direct learned fusion scored 0.5284 (SD 0.0223); fixed TF-IDF scored 0.5580 and the simple three-way base fusion scored 0.5665. A paired 10,000-resample query-group bootstrap for mean residual minus base fusion was −0.0158, 95% interval [−0.0380, +0.0062]. The interval is exploratory and includes zero. With proxy negatives restricted to rank ≥50, residual nDCG@10 fell to 0.5224 (SD 0.0508). These results do not show a learned-model gain.

## Known risks

Unjudged documents can be relevant, candidate generation caps recall, training and validation are small, qrel-informed grouping limits independence, early stopping reuses validation, the three seeds provide weak uncertainty estimates, and no independent human labels were collected. The MLP is not a transformer and has no entity, citation, or scientific reasoning module. GPU use establishes execution feasibility only.

## Artifacts

Training/evaluation code is in `scripts/train_scientia_ear_cupy.py` and `scripts/evaluate_scientia_ear_development.py`. Reports and checkpoints are linked from `research/ARTIFACT_MANIFEST.json`. Checkpoint files are local research artifacts and are not a deployable model release.
