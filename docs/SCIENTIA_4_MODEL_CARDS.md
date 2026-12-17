# Scientia AI 4.0 model cards

## Expanded BM25 baseline

- **Purpose:** Retrieve paper passages for local QA and research-corpus experiments.
- **Implementation:** Existing expanded BM25 in `backend/embeddings_engine.py`; lower returned distance ranks higher. No model weights or provider calls are required.
- **Inputs/outputs:** Scientific query and indexed text records produce ordered evidence snippets with source identifiers.
- **Strengths:** Fast keyless CPU fallback, simple provenance, predictable deployment.
- **Limitations:** Lexical mismatch, limited semantics, and no calibrated confidence or adaptive routing.
- **Intended use:** Default research-workspace retrieval. Returned evidence is a search result, not independent verification.

## MiniLM dense bi-encoder

- **Purpose:** Cosine ranking and fusion comparisons for retrieval.
- **Implementation:** L2-normalized embeddings with cosine similarity. Frozen and small fine-tuning runs are recorded in M2 reports. A checksum-gated optional runtime serves only an operator-selected local model.
- **Limitations:** Small corpora and convenience subsets dominate existing measurements. Fine-tuning evidence is limited, and the online experimental endpoint is intentionally bounded. It is not automatically promoted.
- **Use controls:** Pin model revision, verify the registry manifest, keep `LAB_LIVE_INFERENCE` off by default, and record fallback and latency.

## Cross-encoder reranker

- **Purpose:** Reorder a limited set of retrieval candidates offline.
- **Evidence:** A 30-query SciFact convenience pilot found reranked fusion nDCG@10 0.738 versus BM25 0.616. Paired intervals span zero and the sample is not held-out.
- **Limitations:** Selective reranking and matched-compute evaluation are absent.

## DeBERTa-v3-small claim verifier

- **Purpose:** Classify claim/evidence pairs as supported, refuted, or insufficient evidence.
- **Training:** Three seeds (13, 29, 41), 142M-parameter pretrained checkpoint, weighted loss, sentence aggregation, and paper/claim screened splits. Model weights remain in private storage.
- **Measured results:** SciFact dev cited macro F1 0.671–0.693 versus 0.521 frozen and 0.406 lexical. SciFact-Open cited evidence macro F1 0.713–0.741; retrieved judged known-evidence macro F1 0.783–0.802.
- **Important scope:** The held-out SciFact-Open pool has support and contradiction labels but no gold neutral cohort. Neutral recall and full-corpus open-world accuracy are unknown. Scores describe evidence-label agreement, not scientific truth.
- **Deployment:** No public model promotion. Keep experimental serving disabled by default.

## FLAN-T5-small grounded answer generator

- **Purpose:** Generate answers from retrieved passages in offline QASPER comparisons.
- **Measured result:** On official QASPER test, Answer F1 0.233 and Evidence F1 0.289 at 89.2% coverage, compared with extraction 0.115/0.194 at 97.9% coverage. The NLI selector chose a zero threshold and changed no outputs.
- **Limitations:** Automated reference agreement does not certify semantic correctness. Independent support and citation audits are still required. Generation is not the keyless default.

## CLIP and OCR components

CLIP and Tesseract were compared in a small matched PMC figure gallery. The current result is exploratory; figure queries are caption-informed and no compatible human OCR transcripts exist. OCR output must not be presented as verified transcription. See the [figure matched replay](../research/reports/level-b-figure-matched-replay.json).
