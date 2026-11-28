# Experiment log

## 28 November 2026 — M3 caption workflow

This increment used an authored PDF with two known embedded regions and native captions. Existing measured research results remain in [research/reports](research/reports). No new dataset-level or GPU measurements were collected.

Verification passed with 70 backend tests, four smoke endpoints, seven frontend unit tests, frontend lint and production build, and nine browser tests. The opt-in live Crossref test was skipped.

## 28 November 2026 — M3.1 corpus validation

An authored three-image corpus passed a paper-disjoint freeze. Invalid rights, paper overlap, path traversal, checksum mismatch, and duplicate captions or images were rejected. A repeat freeze preserved the existing manifest. These are software checks.

## 28 November 2026 — Kaggle checkpoint and caption baseline verification

The private dataset preserved an actual CPU model and optimizer checkpoint trained on authored pairs. A separate session restored and advanced the optimizer from step 1 to 2. The automatic training command also resumed and verified version 3. The [restore report](research/reports/kaggle-restore-smoke.json) contains the independent result. The M3 caption runner verified provenance and scored an authored held-out split with separate query origin groups.

## 28 November 2026 — rights-reviewed PMC acquisition

Nine figures across three papers were frozen and copied to private Kaggle dataset version 5. All 54 snapshot files passed readback. Reviewer agreement and adjudication were tested on authored inputs. No independent labels or held-out rankings were obtained.

## 28 November 2026 — external MuLMS-Img annotation diagnostic

The positive-only test subset contained 43 eligible figures and 76 queries. Caption BM25 achieved known-target Hit@5 0.8684 versus 0.5263 for published human transcriptions. See [external evidence](docs/upgrade/M3_EXTERNAL_JUDGMENTS.md).

## 28 November 2026 — OCR, dense captions and live staging inference

Tesseract produced text on eight of nine PMC images. Dense CUDA caption Hit@5 was 0.934 on the frozen MuLMS secondary association benchmark, versus 0.868 caption BM25. Real Flask loopback verified CPU/GPU loading and tenant checks. See the [manuscript](research/manuscript/SCIENTIA_AI.md).

## 28 November 2026 — live warm-up, caching and load

The 80-record loopback evaluation measured startup and 300 authenticated calls over three concurrency levels. Warm-up returned lexical results while the GPU initialized. Document embedding caching reduced dedicated warm GPU latency. Mixed responses made high concurrency an inconclusive capacity result. [Measured load](research/reports/m4-startup-warmup-load.json).
