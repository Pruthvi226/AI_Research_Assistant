# Scientia AI: technical interview presentation

**Suggested length:** 5 minutes. Use verified project measurements and state the limits plainly.

## Slide 1 — The problem

Scientific QA needs useful evidence, source traceability, and a way to abstain when support is weak. A retrieval system also needs to control compute cost. The research question asks whether the system should choose a retrieval path per query.

## Slide 2 — The application

React research workspace; authenticated FastAPI API; owner-scoped documents and corpora; SQLite and PostgreSQL profiles; keyless BM25 plus extractive QA; optional local neural model registry with checksum verification and fallback.

## Slide 3 — Evaluation design

Use official QASPER splits, paper-screened SciFact cohorts, and a rights-reviewed PMC figure gallery. Preserve source hashes and model revisions. Compare fixed methods on shared populations. Bootstrap at the paper level when papers are the independent unit. Keep unjudged evidence unlabeled.

## Slide 4 — Results that matter

- QASPER official test: grounded generation reached Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage. Extraction scored 0.115/0.194 at 97.9% coverage.
- Three DeBERTa seeds reached SciFact-Open cited macro F1 0.713–0.741 on support/contradiction pairs.
- On a nine-query, thirteen-figure pilot, caption BM25 MRR was 0.962 and dense caption MRR was 1.000. This is exploratory.

## Slide 5 — What did not work or is not established

QASPER's calibration-selected NLI gate chose zero and changed no outputs. The SciFact-Open cohort has no true-neutral examples. The figure sample is small and queries are caption-informed. A four-action ridge router replayed with leave-one-query-out fitting on 30 SciFact training queries reached nDCG@10 0.692 (95% paired query-bootstrap delta vs BM25: +0.076, interval [-0.044, 0.192]). This is inconclusive development evidence, and mean latency was 223 ms versus 19 ms for dense retrieval. Selective reranking made 3–10 calls at the measured budgets but did not improve all-query hybrid in this development analysis. No quality-cost Pareto improvement is established.

## Slide 6 — Transfer to an application

Versioned corpora, saved manifests, source IDs, owner checks, bounded inference, CPU fallback, separate training jobs, and opt-in model promotion make experiments inspectable. Local PostgreSQL migration and backup tests exist. Hosted capacity and production recovery remain unverified.

## Slide 7 — Next experiment

Pre-register paper-disjoint fitting, validation, calibration, and test cohorts. Log action-specific quality and measured cost. Compare fixed baselines, confidence thresholds, complexity routing, a learned policy, and random routing at matched budgets. Charge probes to the selected policy. Use independent human evidence judgments and paper-clustered intervals before considering router promotion.

## Slide 8 — Close

Scientia is a working research engineering prototype with real retrieval, NLI, QA, and small multimodal evaluations. Level B scientific validation and Level C deployment remain open. No publication or production claim is made.
