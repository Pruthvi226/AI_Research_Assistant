# Scientific evidence retrieval protocol

Protocol version M1, frozen before the first pilot evaluation on 28 November
2026. Primary question: can an evidence-aware hybrid retriever improve on the
current expanded BM25 without unacceptable resource costs? M1 only measures
the unchanged lexical baseline. No comparative improvement is asserted.

Evaluation unit is a paper record, using title followed by abstract with a
newline separator. B0 calls the existing EmbeddingEngine unchanged, with
semantic embeddings disabled. Source labels are not prepended in this
document-level experiment. This differs from uploaded-PDF chunk evaluation;
those scores must never be compared as equivalent.

Primary metric: macro query nDCG@10. Supporting metrics: Recall@10/50, MRR@10,
MAP over the complete pilot ranking, warm ranking-only p50/p95 milliseconds at
concurrency one. Unjudged documents are treated as nonrelevant; missing positive
judgments invalidate a query. Report corpus/query denominators and raw per-query
rankings. No generation, network calls, or index-build work is timed as retrieval.

M1 pilot uses the first 1000 records in the published BEIR SciFact corpus
order. Choose the first 30 train qrel query IDs in numeric order whose
positive documents are all present in that corpus subset. Keep original
relevance labels; do not examine test queries. This is a convenience pilot on
the official training partition with an intentionally restricted gallery. It
is not a test-set score or an official BEIR result. Selection by positive-document
availability introduces bias; larger/full-gallery held-out evaluation is required.

Dataset terms are recorded from the publisher's BEIR SciFact card, which labels
it CC-BY-SA-4.0. For the original archive verify BEIR's published MD5; for the
pinned publisher mirror retain file SHA256, commit revisions, source URLs and
retrieval date. Keep data local and attribution intact. Before the first run,
the source was amended to the pinned Hugging Face parquet mirror because the
archive host repeatedly stalled. Mirror order is the authoritative pilot order;
equivalence with archive ordering has not been checked.
Unknown licenses and malformed/empty records are quarantined with counts.
Exact content/DOI deduplication prevents exact split leakage within a version;
near duplicates remain an explicit unperformed audit. Existing private PDFs
are excluded. No private data or credentials go to external providers.

The tiny authored fixture is synthetic and validates plumbing/metric computation
only. Fixture scores are never evidence of research quality. Future models
must use train-only positives/negatives, dev-only selection, pinned model/data
revisions and a frozen held-out test plan. Release criteria proposed by the
design are nDCG@10 at least baseline and Recall@10 decrease no greater than
0.01 absolute. The improvement hypothesis is +0.03 nDCG@10, accompanied by a
paired query bootstrap interval (2000 resamples, seed 42). No CI is populated
for a nonexistent model comparison. Secondary comparisons are exploratory
until a correction plan is frozen. Null/negative results remain publishable.

CPU/GPU runtime, code/config/dataset hashes, dependencies and all measured
limits must accompany results. Never infer 10k/100k scale, neural quality,
claim verification, citation precision or production readiness from this pilot.
