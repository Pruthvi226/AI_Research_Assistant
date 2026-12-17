# Scientia AI 4.0 final acceptance matrix

> **Scientific status update (14 December 2026):** the new 300-query held-out SciFact run, final scientific acceptance matrix, and reviewer assessment are in [the final experiment report](../research/SCIFACT_ACQUISITION_FINAL.md). The direct router fails the predefined nDCG@10 noninferiority gate; BM25 remains default. This update does not change deployment status, which remains out of scope for this mission.

**Branch:** `upgrade/scientia-4-applied-science-prototype`  
**Implementation base:** `d9a959ab`; this acceptance matrix covers the router implementation and evaluation package added on the current branch.

| Gate | Status | Evidence / remaining work |
| --- | --- | --- |
| Preserve starting branch | PASS | `upgrade/scientia-3-foundation` remains at `d8212722`. The feature branch fast-forwarded through the reviewed continuation. |
| Repository, history, docs and artifacts audit | PASS | Inspected backend, frontend, research, scripts, configs, workflow, manifests, recovery reports, and remote continuation refs. |
| Existing backend regression | PASS WITH ENVIRONMENT SKIPS | Current source: 84 passed, 3 skipped; health, readiness, and metrics smoke endpoints returned 200. PostgreSQL/pgvector checks require the dedicated disposable database. |
| Frontend unit, lint and build | PASS | 7 tests; ESLint clean; Vite build successful after dependency installation. |
| Frontend dependency audit | PASS | `npm audit` reports zero vulnerabilities after compatible lockfile repair. |
| Production browser workflows | PASS (HOSTED) | CI run [49266479513](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/49266479513) passed the connected production browser and accessibility suite after installing Tesseract, including the adaptive Research Lab path. |
| Windows figure asset paths | PASS | Shortened owner/document directory hashes keep nested PNG paths below legacy MAX_PATH; legacy full-hash asset directories remain discoverable. Figure workflow tests pass. |
| Test-client dependency in CI | PASS | Added pinned Starlette `httpx2` test dependency and updated backend CI install command. |
| Keyless CPU retrieval and extractive QA | PASS (existing scope) | Existing API workflow tests and lexical implementation. |
| Retrieval baselines | PARTIAL | BM25, dense, RRF, and fixed reranking reports exist on small or convenience populations. Multi-seed retrieval comparisons and broad official held-out evidence are absent. |
| Adaptive learned retrieval router | PARTIAL IMPLEMENTATION / DEVELOPMENT EVIDENCE | Cost-aware ridge utility router is integrated into the authenticated endpoint and UI. LOO on 30 SciFact training-pilot queries chose BM25 5, dense 18, hybrid 4, and rerank 3 times; nDCG@10 0.692 versus BM25 0.616, paired 95% query-bootstrap CI for delta [-0.044, 0.192]. This is training-only development analysis, statistically inconclusive, and slower than dense on mean latency. No independent held-out evidence; H1 is unresolved. |
| Selective reranking | PARTIAL IMPLEMENTATION / FAILED PILOT | Learned utility gate and matched query-budget controls are implemented. At requested budgets 10/25/50/75/100%, it made 3/8/10/10/10 reranker calls and achieved nDCG@10 0.650/0.636/0.637/0.637/0.637 against all-query hybrid 0.675. It did not improve the baseline in this train-only replay; H3 is unresolved. |
| Claim verification | PARTIAL | Three fine-tuned seeds and SciFact-Open results exist. Held-out true-neutral and full-corpus performance are missing. |
| Calibration and selective QA | PARTIAL | Calibration and risk/coverage diagnostics exist. QA NLI gate selected threshold zero on calibration and did not change outputs. Independent unsupported-claim audit is missing. |
| Multimodal retrieval | PARTIAL | Matched small PMC gallery results exist. Caption-informed queries, limited papers, unresolved MuLMS image rights, and missing independent OCR/relevance labels limit claims. |
| Research protocols and data provenance | PARTIAL | Frozen source/split manifests and licenses are recorded. Independent review, broader paper-disjoint modality data, and full-corpus claim evaluation remain open. |
| FastAPI and persistence | PARTIAL | FastAPI migration and local PostgreSQL/pgvector tests are recorded. Docker/hosted migration checks and durable binary storage are not verified here. |
| Security | PARTIAL | Authentication, ownership, input bounds, and checksums have software tests. Independent security review and hosted operational checks remain open. |
| Docker and CI | PASS (HOSTED) | GitHub Actions run [49255194846](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/49255194846) passed backend, PostgreSQL, frontend/browser, CPU Compose, research container, and GPU profile configuration jobs. Docker CLI remains unavailable locally. |
| Live HTTPS deployment | BLOCKED_EXTERNAL | No authorized staging target, Render account session, or deployment approval available. |
| Kaggle checkpoint fresh restore in this session | BLOCKED_EXTERNAL | Prior private version 14 readback is recorded, but current Kaggle access and a fresh restore were unavailable. |
| Research manuscript / report / novelty / cards / runbook | PARTIAL (DRAFT PACKAGE) | Package now describes the implemented router and its inconclusive 30-query development replay. It explicitly makes no novelty claim; held-out validation and independent review remain open. |
| Research report PDF | PASS | `output/pdf/SCIENTIA_4_RESEARCH_REPORT.pdf`, generated from the tracked Markdown report and visually inspected across all three pages. |
| Technical presentation | PASS (PDF SLIDES) | Eight-slide 16:9 technical presentation PDF and Markdown source created and visually inspected. It is a PDF presentation, not an editable PowerPoint file. |
| GitHub push and hosted CI | PASS | Commit `214c44c9` was pushed to `upgrade/scientia-4-applied-science-prototype`; run [49266479513](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/49266479513) passed all five jobs: backend, PostgreSQL, frontend/browser, CPU Compose, and research container. |

## Release levels

- **Level A, local prototype:** Pass with local environment gaps. Backend, frontend, connected API, workspace and accessibility checks pass in hosted CI. The local Windows OCR figure flow needs Tesseract; Docker verification is hosted because Docker is unavailable locally. Adaptive routing is available as a research mode and falls back to BM25 when optional components are unavailable.
- **Level B, scientific validation:** Open. Several benchmark evaluations are recorded. The small router replay is inconclusive and training-only; selective reranking failed to improve hybrid. Independent scientific judgment gates remain incomplete.
- **Level C, deployed prototype:** Blocked externally. Deployment credentials, Docker-capable CI, authorized HTTPS target, durable storage, and operations approval are missing.

## Next external actions

1. Restore private Kaggle version 14 in a fresh destination and rerun the explicitly required GPU checks only if the authorized remote session remains available.
2. Obtain two independent scientific reviewers and a separate adjudicator. Freeze their labels before evaluation.
3. Secure approved scientific figure/query rights and enough paper-disjoint samples for human-reviewed relevance and OCR transcriptions.
4. Provision an authorized staging environment with durable storage, identity, monitoring, backup, and rollback.
