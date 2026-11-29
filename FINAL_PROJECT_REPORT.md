# Scientia AI 3.0 — Applied Science Research and Engineering Portfolio Release Candidate

**Closure date:** 28 November 2026. **Highest verified release level:** Level A, Engineering and Research Portfolio. The project is closed at this level. Level B and Level C remain externally blocked. The reviewable candidate is on `upgrade/scientia-3-foundation`. The code-bearing revision `4c8f9e805b27e92d3fb8e2e9ee0a5aa789447956` passed hosted CI. The later closure records document the evidence and artifact snapshot. [GitHub candidate](https://github.com/Pruthvi226/AI_Research_Assistant/tree/upgrade/scientia-3-foundation) · [Hosted CI](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/46194345857)

## Engineering verification

| Check | Evidence |
| --- | --- |
| Backend and security regressions | 74 unit/integration tests and four smoke endpoints. Coverage includes authenticated and anonymous requests, ownership, cross-tenant denials, validation, staged timeouts and private figure cleanup. |
| Frontend | Seven unit tests, lint, production build, nine connected Playwright tests from the standard suite and one opt-in live Crossref test skipped. The separate opt-in real GPU Chromium scenario passed. |
| CPU Docker Compose | Both images built and the stack passed readiness on an isolated hosted runner. The Nginx reverse proxy served the frontend and correctly denied anonymous document access, accepted authenticated access, and confirmed experimental retrieval disabled by default. The runner used disposable storage. |
| Model integration and rollback | Authenticated CPU/GPU inference, model version re-selection, lexical fallback and readiness verified locally. Stage-only config rollback was exercised through version re-selection. No production rollback rehearsal. |
| Reproducibility | Restored private Kaggle version 9, verified all 83 file digests and the 11 serving artifacts through the runtime registry. An earlier independent session restored and resumed the same training run. |
| Dependencies | The hosted frontend dependency audit passed at the high-severity threshold. The local final frontend audit reported zero known vulnerabilities. The optional FAISS module was absent in this Kaggle interpreter. |
| Scope of deployment checks | GitHub-hosted disposable CI and local loopback tests cover the engineering candidate. No production host, public tag or GitHub Release was created. |

[CI pipeline](.github/workflows/ci.yml) · [Final acceptance matrix](docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md) · [Recovery evidence](RECOVERY_MANIFEST.json)

## Verified research results and limitations

| Experiment | Verified result |
| --- | --- |
| Frozen MuLMS-Img, 76 published queries and 43 eligible figures | Known-target Hit@5 was 93.4% dense captions, 86.8% caption BM25 and 52.6% published human transcriptions. Dense minus caption BM25 was +6.6 percentage points, with exploratory 95% interval 0.0 to 14.5 points. Dense Hit@1 fell from 55.3% to 53.9% and MRR@10 from 0.706 to 0.685. Caption BM25 remains the default. Unlisted pairs are unjudged. |
| Rights-reviewed PMC OCR | Tesseract produced nonempty output on 8 of 9 figures. Text yield establishes execution. Recognition accuracy and matched OCR or visual retrieval remain unmeasured. |
| Tracked SciFact claim pilot | Cited-document macro F1 0.430 versus majority 0.192. Original partitions overlap by paper and claim text. This evidence does not establish retrieved-evidence performance or calibrated confidence. |
| Tracked QASPER official development split | Answer F1 0.113, Evidence F1 0.179 and coverage 97.0% over 1,005 questions. High coverage and weak evidence quality are an observed failure mode. |
| Authenticated loopback startup and load | First on-demand GPU response 11.72 s. Background warm-up returned lexical results at 19.5 ms and observed readiness at 12.42 s. The dedicated warm GPU median was 21 ms cached versus 151 ms uncached. Across 300 calls at concurrency 1, 4 and 8, p95 was 22, 184 and 456 ms, with zero HTTP errors or timeouts. Lexical fallback occurred on 0%, 78% and 91% of calls. This workload does not establish hosted capacity. |

[Tracked artifacts](research/reports/) · [Research manuscript](research/manuscript/SCIENTIA_AI.md) · [Publication figure](research/manuscript/mulms-retrieval.pdf)

## Historical results, unreproduced

Earlier records reported paper-disjoint SciFact nDCG@10 of 0.806 for BM25 and 0.833 for frozen RRF, with interval −0.006 to +0.060. Claim macro F1 was reported as 0.471 for frozen NLI, 0.655 for cited-evidence DeBERTa and 0.578 for retrieved-evidence DeBERTa. The separate calibrated QA result was reported as 0.166 Answer F1, 0.291 Evidence F1 and 60.2% coverage. The million-record DBpedia run was reported at about seven minutes, with 2.47 s authenticated search p95 at concurrency four.

The original weights, exact configurations, split and calibration manifests, and large-index run artifacts were absent from reachable Git history, accessible workspace and cache storage, and the per-version file inventories from private Kaggle versions 1–9. The verified MiniLM checkpoint and tracked experiments are separate artifacts. A faithful bounded rerun of the historical claims would require the original protocols and data identities, so new training was not started. [Recovery audit](RECOVERY_REPORT.md)

## Demonstration and portfolio materials

1. Install the [keyless CPU preview](docs/upgrade/M5_PREVIEW.md), then start the isolated API with `python scripts/upgrade_baseline.py serve` and the frontend with the [reproducibility settings](docs/upgrade/REPRODUCIBILITY.md).
2. Create a test account. Upload the PDF from `python scripts/make_test_pdf.py`, ask a question and inspect its evidence.
3. Import the authored corpus, freeze and index it, and run the lexical evaluator in Research Lab. Use the optional staging GPU profile to demonstrate readiness, model evidence and lexical fallback.
4. Show the [portfolio case study](docs/INTERNSHIP_REVIEW.md), including three resume bullets, a two-minute explanation, a five-minute presentation and 20 technical interview questions with answers.

[Application screenshots](docs/screenshots/) · [Architecture](docs/SYSTEM_DESIGN.md) · [API](docs/API_CONTRACT.md) · [Model cards](research/model_cards/) · [Dataset cards](research/data_cards/) · [Deployment guide](PRODUCTION.md) · [Recovery guide](docs/upgrade/KAGGLE_CHECKPOINTS.md)

## External dependencies

| Gate | Exact external input or action | Release effect |
| --- | --- | --- |
| Image rights and matched visual evaluation | Provide documented figure-level reuse rights for the MuLMS candidates, or an approved alternative matched gallery with article, figure and third-party rights evidence. | Level B blocked. |
| Independent figure and answer evidence | Assign two independent reviewers and a separate adjudicator to the existing private packets, then supply locked relevance, extraction and factual correctness judgments. Compatible published human labels may replace an exact gate when rights, coverage and provenance are verified. | Level B blocked. |
| Historical artifacts and calibrated research | Provide the original DeBERTa weights and configs, exact retrieval and QA partitions, and million-record workload artifacts if they still exist. Otherwise Level B requires a separate approved, nonoverlapping fitting, validation, calibration and test suite with independent scientific judgments. | Level B and model promotion blocked. |
| Production environment | Authorize a named staging target and approve deployment and data access. Supply representative hosted workloads, configured identity and retention policies, monitoring access, security sign-off, and an operator-approved rollback rehearsal. | Level C blocked. |

Private Kaggle version 10 retains the authorized step-2 checkpoint, closure report, portfolio guide and recovery audit. All 86 files matched their SHA-256 digests after download. [Private checkpoint dataset](https://www.kaggle.com/datasets/pandugapruthviraj/scientia-ai-checkpoints) See the [current checkpoint version](RECOVERY_MANIFEST.json). Unapproved models remain off by default. Future work requires the external inputs above. The Level A candidate is the project closure deliverable.

## FastAPI continuation release

The version 13 checkpoint recovered the continuation source, research evidence and three DeBERTa checkpoints. The FastAPI service preserves the existing API paths, SQLite records, opaque bearer sessions, research and frontend workflows. The independent Flask reference remains suitable for rollback. Release checks reproduced the API inventory, copied-database authentication and tenancy, connected browser scenarios, and keyless BM25 workflow comparisons. The Render Blueprint passed published schema validation. Docker execution and hosted GitHub CI require a Docker-capable runner with authenticated repository access. Live production requires separate approval and operational evidence.

[Migration and release evidence](docs/upgrade/FASTAPI_MIGRATION.md) · [Research findings](LEVEL_B_FINAL_REPORT.md) · [Hosting status](LEVEL_C_FINAL_REPORT.md) · [Render setup](RENDER_DEPLOYMENT.md)
