# Scientia AI 3.0 engineering and portfolio release candidate

The clean upgrade-branch commit is the Level A candidate. The existing Flask and React application, keyless CPU baseline, authenticated research workflows, evidence rendering and experimental GPU profile are available for engineering review. [Application](../../README.md) · [Reproducibility and demo](REPRODUCIBILITY.md)

## Changelog

- Research Lab adds owned corpora, immutable evaluation manifests, exploratory retrieval and QA evidence.
- Scientific figure work adds rights-screened PMC ingestion, evidence exploration, private tagged review packets, MuLMS known-association baselines and repeatable OCR execution.
- Experimental serving adds registry checksum checks, real authenticated CPU and GPU retrieval, startup readiness, bounded inference and lexical fallback.
- Persistent recovery preserves model, optimizer, reports and private review inputs in an approved Kaggle dataset. A separate session verified restoration and continuation.
- Connected CI exercises API, upload, ownership, frontend behavior and accessibility. The acceptance matrix records the validated checks and outstanding operational work.

## Release disposition

- **Level A · engineering and portfolio.** Prepare from the clean GitHub upgrade branch using the [preview runbook](M5_PREVIEW.md). The default CPU application uses lexical retrieval. Optional GPU inference remains experimental.
- **Level B · scientifically validated research.** Blocked on matched rights-reviewed figure assets, independent relevance and factual annotations, and independently verified claim/QA calibration. Recovering the original DeBERTa artifacts and frozen fitting/calibration/test study or executing a reproducible replacement is still required.
- **Level C · production.** Blocked on authorized staging and deployment, representative service benchmarks, monitoring and complete retention and identity checks, security approval and production rollback verification.

The Git commit is the reviewable candidate. No tagged release or hosted production deployment is included. [Final acceptance matrix](FINAL_ACCEPTANCE_MATRIX.md)

The [closure report](../../FINAL_PROJECT_REPORT.md) records the final test scope and external requirements. The separate [portfolio reviewer guide](../INTERNSHIP_REVIEW.md) contains the case study, resume bullets, presentations, interview questions and demo. The [CPU Compose CI job](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/46194345857) built and verified both images in a disposable runner.
