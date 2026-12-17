# Cost-aware adaptive retrieval router v1

## Intended use

Research-only experimental routing in the Scientia Research Lab. The route
chooses among BM25, a configured dense retriever, RRF hybrid, and RRF with a
local cross-encoder. It is not promoted for default use and is not a factuality
verifier. The current BM25 default remains available.

## Model and training

- Method: four independent ridge utility regressors, one per action.
- Target: measured `nDCG@10 - 0.0001 * latency_ms`.
- Training observations: 30 paired SciFact official training-partition pilot
  queries and a frozen 1,000-record corpus subset.
- Features: query token count, distinct-token specificity, scientific-term
  count, top BM25 score, BM25 top-score margin, normalized score entropy,
  lexical coverage, candidate diversity, and fixed cost prior.
- Inference stage: all model inputs exist after lexical retrieval and before
  any dense/cross-encoder calls. The fitted schema excludes post-dense features.
- Artifact file SHA-256: `0b8fe0f47e230756c312e3ffeffd2e4ac6e9c800cff48115d309ba28a92f60f7` (embedded model checksum `88a57440166e346755c3fcf8fb63f0e6dbe55a75b45e2f1e1232f0e01b15a928`).
- Exact paired outcomes, query features, source report hashes, and dataset file
  hashes: [`adaptive-router-train-rows.json`](../reports/adaptive-router-train-rows.json).

## Evaluation

Leave-one-query-out refitting on the 30 training-pilot queries chose BM25 5
times, dense 18 times, hybrid 4 times, and hybrid reranking 3 times. Mean
nDCG@10 was 0.692 at 223 ms; the paired query-bootstrap difference from BM25
was +0.076 with 95% interval [-0.044, 0.192]. This is statistically
inconclusive and weaker in mean nDCG and latency than the fixed dense baseline
on this sample. The selective reranking utility gate did not improve hybrid in
this development analysis.

## Limits and cautions

Thirty selected training queries do not establish generalization. There is no
independent validation/calibration/test estimate for this router. The old
per-action timing excluded model/index loading and was collected in a separate
warm CPU run. Query-level bootstrap does not measure paper-clustered
uncertainty. Labels are retrieval relevance, not answer correctness. No
unsupported-answer risk target is learned. Dense/rerank actions fall back to
BM25 when local models are missing, busy, or unavailable, and the response
records that fallback. The research endpoint displays sufficiency as
unvalidated rather than manufacturing a confidence score.

## Reproduction

See [adaptive routing results](../../docs/SCIENTIA_4_ADAPTIVE_ROUTING_RESULTS.md)
for dataset provenance, full metrics, figures, and the exact commands. Rerun
`scripts/train_adaptive_router.py` from the retained numerical training rows to
recreate the checksummed application artifact.
