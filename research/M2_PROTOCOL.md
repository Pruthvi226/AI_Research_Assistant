# M2 exploratory research protocol

Use the M1 corpus/gallery and 30 train-partition pilot queries without modifying
their labels or tuning on their results. Compare frozen MiniLM dense exact
normalized inner-product ranking, RRF of independent lexical/dense top-50 lists
(constant 60), and top-20 MiniLM cross-encoder reranking. Both models are pinned
to reviewed Apache-2.0 revisions. Primary comparison is query nDCG@10 difference
with 2000-resample paired bootstrap at seed 42. Secondary comparisons are
exploratory. Do not promote a model from this convenience training-partition
pilot. MAP from the fused top-50 union is truncated and cannot be compared as
equivalent to full-ranking MAP. Cold-start/index build timings are separate.

For fine-tuning select 16 official-train query/positive pairs whose positive
paper IDs and query IDs are disjoint from the M1 evaluation subset. Use the
first numeric eligible IDs. Freeze four optimization steps, batch size four,
learning rate 2e-5, temperature .05, maximum training length 128 and seed 42
before fitting. Initial adaptation uses in-batch negatives; near-duplicate and
false-negative risks remain. This is a tiny exploratory CPU training pilot,
not converged research training or independent held-out validation. A separate
authored synthetic single-step smoke checks changed weights and safe checkpoint
reload equivalence at absolute tolerance 1e-5. No optimizer pickle is loaded.

QASPER pilot: first 20 questions in numeric paper-ID order from official dev,
including unanswerable/boolean questions without cherry-picking. Each question
retrieves only paragraphs from its given paper. Retain the pre-existing lexical
distance threshold .78 and overlap rule .2 without tuning. Extract one exact
source sentence or abstain; abstention maps to the official 'Unanswerable' answer.
Use the reviewed official evaluator's token Answer F1 and paragraph Evidence F1,
with text-only evidence. Report denominators, coverage, per-query failures and
the evaluator/source SHA256. A checked source ID or exact quote establishes
provenance, not entailment or independent scientific truth. No human citation
precision is claimed. No private data goes to a provider.
