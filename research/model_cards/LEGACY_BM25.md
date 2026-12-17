# Expanded BM25 baseline card

Existing `EmbeddingEngine` lexical mode, reused without changing the scoring
formula, tokenization, expansion vocabulary or lower-is-better distance output.
No learned weights or training dataset. Intended use: research evidence ranking
and a reproducible baseline for later neural comparison. Lab evaluation joins
title and abstract; uploaded-PDF retrieval uses its existing source chunks.

Measured pilot results and runtime are in `research/reports/m1-scifact-pilot.json`
and `docs/upgrade/M1.md`. Synthetic fixture results validate software only.
No held-out model comparison, training, citation entailment validation or claim
verification has been completed. Retrieval relevance does not establish truth.
Lexical mismatch, limited synonym coverage, OCR errors and domain shift can
cause failures. No protected-trait inference or automated consequential decisions
are supported. CPU-only operation requires no cloud key, GPU or model download.
No model promotion or replacement of the existing deployed baseline occurred.
