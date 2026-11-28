# Experiment log

## 28 November 2026 — M3 caption workflow

This increment used an authored PDF with two known embedded regions and native captions. Existing measured research results remain in [research/reports](research/reports). No new dataset-level or GPU measurements were collected.

Verification passed with 70 backend tests, four smoke endpoints, seven frontend unit tests, frontend lint and production build, and nine browser tests. The opt-in live Crossref test was skipped.

## 28 November 2026 — M3.1 corpus validation

An authored three-image corpus passed a paper-disjoint freeze. Invalid rights, paper overlap, path traversal, checksum mismatch, and duplicate captions or images were rejected. A repeat freeze preserved the existing manifest. These are software checks.
