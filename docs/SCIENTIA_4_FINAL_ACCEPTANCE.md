# Scientia AI 4.0 final acceptance matrix

**Branch:** `upgrade/scientia-4-applied-science-prototype`  
**Local head at audit:** `0cd7650c` plus the uncommitted fixes and deliverables listed below.

| Gate | Status | Evidence / remaining work |
| --- | --- | --- |
| Preserve starting branch | PASS | `upgrade/scientia-3-foundation` remains at `d8212722`. The feature branch fast-forwarded through the reviewed continuation. |
| Repository, history, docs and artifacts audit | PASS | Inspected backend, frontend, research, scripts, configs, workflow, manifests, recovery reports, and remote continuation refs. |
| Existing backend regression | PASS WITH ENVIRONMENT SKIPS | Upgraded branch: 79 passed, 3 skipped, four API smoke endpoints returned 200. Tesseract and Windows symlink privilege were unavailable. |
| Frontend unit, lint and build | PASS | 7 tests; ESLint clean; Vite build successful after dependency installation. |
| Frontend dependency audit | PASS | `npm audit` reports zero vulnerabilities after compatible lockfile repair. |
| Production browser workflows | PASS WITH ONE ENVIRONMENT FAILURE | CI-style connected run: 8 passed, 1 failed, 1 skipped. Authenticated upload and retrieval, corpus import/index/retrieval, all six workspace flows, and accessibility checks passed. Figure OCR test could not find its OCR-derived fixture captions because Tesseract is unavailable; live Crossref was skipped. |
| Windows figure asset paths | PASS | Shortened owner/document directory hashes keep nested PNG paths below legacy MAX_PATH; legacy full-hash asset directories remain discoverable. Figure workflow tests pass. |
| Test-client dependency in CI | PASS | Added pinned Starlette `httpx2` test dependency and updated backend CI install command. |
| Keyless CPU retrieval and extractive QA | PASS (existing scope) | Existing API workflow tests and lexical implementation. |
| Retrieval baselines | PARTIAL | BM25, dense, RRF, and fixed reranking reports exist on small or convenience populations. Multi-seed retrieval comparisons and broad official held-out evidence are absent. |
| Adaptive learned retrieval router | FAIL / NOT IMPLEMENTED | No router implementation, action-cost data, matched-budget random control, or Pareto result. H1 remains untested. |
| Selective reranking | FAIL / NOT IMPLEMENTED | Fixed reranking comparison exists; no policy or equal-budget evaluation. H3 remains untested. |
| Claim verification | PARTIAL | Three fine-tuned seeds and SciFact-Open results exist. Held-out true-neutral and full-corpus performance are missing. |
| Calibration and selective QA | PARTIAL | Calibration and risk/coverage diagnostics exist. QA NLI gate selected threshold zero on calibration and did not change outputs. Independent unsupported-claim audit is missing. |
| Multimodal retrieval | PARTIAL | Matched small PMC gallery results exist. Caption-informed queries, limited papers, unresolved MuLMS image rights, and missing independent OCR/relevance labels limit claims. |
| Research protocols and data provenance | PARTIAL | Frozen source/split manifests and licenses are recorded. Independent review, broader paper-disjoint modality data, and full-corpus claim evaluation remain open. |
| FastAPI and persistence | PARTIAL | FastAPI migration and local PostgreSQL/pgvector tests are recorded. Docker/hosted migration checks and durable binary storage are not verified here. |
| Security | PARTIAL | Authentication, ownership, input bounds, and checksums have software tests. Independent security review and hosted operational checks remain open. |
| Docker and CI | PASS (HOSTED) | GitHub Actions run [49255194846](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/49255194846) passed backend, PostgreSQL, frontend/browser, CPU Compose, research container, and GPU profile configuration jobs. Docker CLI remains unavailable locally. |
| Live HTTPS deployment | BLOCKED_EXTERNAL | No authorized staging target, Render account session, or deployment approval available. |
| Kaggle checkpoint fresh restore in this session | BLOCKED_EXTERNAL | Prior private version 14 readback is recorded, but current Kaggle access and a fresh restore were unavailable. |
| Research manuscript / report / novelty / cards / runbook | PASS (DRAFT PACKAGE) | Package exists with explicit evidence limits, references, methods, and open gates. Scientific release remains open. |
| Research report PDF | PASS | `output/pdf/SCIENTIA_4_RESEARCH_REPORT.pdf`, generated from the tracked Markdown report and visually inspected across all three pages. |
| Technical presentation | PASS (PDF SLIDES) | Eight-slide 16:9 technical presentation PDF and Markdown source created and visually inspected. It is a PDF presentation, not an editable PowerPoint file. |
| GitHub push and hosted CI | PASS | Branch pushed as `upgrade/scientia-4-applied-science-prototype`; account `Pruthvi226` verified; hosted CI run 49255194846 passed. |

## Release levels

- **Level A, local prototype:** Partial pass. Backend, frontend, connected API, workspace and accessibility checks pass. The OCR figure browser flow needs Tesseract; Docker verification remains unavailable locally.
- **Level B, scientific validation:** Open. Several real benchmark evaluations are recorded. The central adaptive-router hypotheses and independent scientific judgment gates remain incomplete.
- **Level C, deployed prototype:** Blocked externally. Deployment credentials, Docker-capable CI, authorized HTTPS target, durable storage, and operations approval are missing.

## Next external actions

1. Restore private Kaggle version 14 in a fresh destination and rerun the explicitly required GPU checks only if the authorized remote session remains available.
2. Obtain two independent scientific reviewers and a separate adjudicator. Freeze their labels before evaluation.
3. Secure approved scientific figure/query rights and enough paper-disjoint samples for human-reviewed relevance and OCR transcriptions.
4. Provision an authorized staging environment with durable storage, identity, monitoring, backup, and rollback.
