# Scientia AI 4.0 data cards

## SciFact and SciFact-Open

- **Use:** Scientific claim/evidence classification and retrieval.
- **Provenance:** Publisher datasets and frozen source hashes are described in [`research/M3_PROTOCOL.md`](../research/M3_PROTOCOL.md) and the source data cards.
- **Splits:** The continuation screens claim text and paper IDs and records an additional paper-disjoint protocol. Official benchmark scores and extra paper-screened results remain separate.
- **Label caveats:** SciFact-Open's retrieved pool is incomplete. Only explicitly judged pairs receive labels. Unjudged pairs are not neutral. The held-out evaluation contains support and contradiction classes, so true-neutral recall is unavailable.
- **Privacy:** Raw text and model checkpoints stay in private storage; public reports use IDs and metrics.

## QASPER

- **Use:** Evidence retrieval and scientific QA.
- **Protocol:** Official dev and test evaluator; the test set covers 1,451 questions from 416 papers. Training and calibration question/paper partitions are recorded in `research/corpora/qasper-level-b-paper-splits.json`.
- **Labels:** Multiple human answers and evidence passages permit reference-based Answer F1 and Evidence F1. These measures do not establish truth, entailment, or citation sufficiency.
- **Rights:** Follow the dataset's license, source citation, and access conditions. Keep downloaded source archives private.

## BEIR / SciFact retrieval pilot

- **Use:** Lexical, dense, fusion, and reranker comparisons.
- **Protocol caveat:** The earlier 30-query SciFact subset uses official training labels and a restricted gallery. It is an exploratory convenience evaluation, not a held-out benchmark result.
- **Duplicates:** Manifests and exact hashes are retained. Paper leakage in historical reports is called out rather than hidden.

## MuLMS-Img and PMC figures

- **Use:** Figure/caption association diagnostic and small multimodal pilot.
- **MuLMS limitation:** Existing annotations support positive known-target matching only. Unlisted pairs remain unjudged, and underlying figure reuse permission for independent pixel experiments remains unresolved.
- **PMC pilot:** Thirteen figure assets across five papers are recorded with source URL, license and image hashes in `research/corpora/pmc-figure-pilot/` and `pmc-figure-expansion/`. The matched gallery contains nine author-derived, caption-informed queries. It is too small for generalization claims.
- **OCR:** Tesseract ran on the rights-reviewed pilot. No compatible independent transcriptions are available for CER/WER measurement.

## Authored fixtures

Synthetic PDFs and JSONL records exercise software workflows and known-value metrics. They validate interfaces only. Never report fixture metrics as external dataset performance.
