# Scientia AI 4.0 phase-zero baseline

**Audit date:** 14 December 2026  
**Starting branch:** `upgrade/scientia-3-foundation`  
**Starting commit:** `d82127221f4b38fdb05d1e0d6ac2da3a92a7be7e`  
**Feature branch:** `upgrade/scientia-4-applied-science-prototype`

## Preservation and continuation recovery

The starting branch was clean and remains unchanged. I fetched and inspected `continuation/scientia-level-b-c`; it descends directly from the starting commit through eight commits. I read its Level B/C reports, migration matrix, reviewer status, deployment runbook, and checkpoint receipt before fast-forwarding the new feature branch. The fast-forward is therefore a reviewed continuation, not a divergent merge. The feature branch head before local fixes was `0cd7650c`.

The local user-level Git author is now `Pruthvi226 <panduga24100@iiitnr.edu.in>`. `gh auth status` could not verify the account because its configured token is invalid in this environment. No push was attempted.

## Existing system inventory

| Area | Existing baseline |
| --- | --- |
| Frontend | React/Vite research workspace, desktop/mobile views, paper discovery, library, chat, uploads, research lab, local exports |
| API | Flask at the starting commit; continuation migrates serving to FastAPI/Uvicorn while retaining legacy operations |
| Retrieval/QA | Expanded BM25, extractive QA, optional dense retrieval, RRF, fixed reranking, evidence IDs, optional grounded QA evaluation |
| Research | Versioned corpus storage, manifests, benchmark runners, SciFact/QASPER/MuLMS/PMC reports, training checkpoint scripts |
| Persistence | SQLite; continuation adds Alembic/PostgreSQL/pgvector profile and SQLite-copy migration |
| Security | Password/session handling, ownership checks, bounded uploads/jobs, hashed model artifact manifests, server-side secrets |
| Deployment | Docker Compose CPU/research/GPU profiles, Render Blueprint, GitHub Actions; no local Docker CLI in this environment |
| Artifacts | 42 tracked JSON reports in `research/reports`; private raw data/checkpoints are excluded from this public checkout |

The starting branch's acceptance/recovery documents and M1–M5 materials were read, including baseline, reproducibility, checkpoint, reviewer, deployment, data, model, protocol, and final matrix artifacts. Existing reports distinguish measured results from historical numbers without recovered source artifacts.

## Research and engineering blockers identified

- No learned adaptive retrieval router, matched-budget random policy, or measured quality-cost Pareto study exists. H1 remains untested.
- Fixed reranking exists, but selective reranking at equal compute has not been measured. H3 remains untested.
- Claim verifier results omit a held-out true-neutral population and full-corpus open-world test.
- QA reference metrics do not establish factual support. The calibrated NLI selector chose a zero threshold and changed no official test predictions.
- Figure tests cover a tiny caption-informed gallery. Independent human relevance labels and OCR transcripts remain missing.
- No authorized hosted load, deployment, production identity, or operational rollback rehearsal exists.
- Kaggle v14 has a recorded prior 211-file checksum readback but no fresh restore occurred in this session.

## Baseline verification in this workspace

The first baseline attempt failed because no Python packages were installed and frontend dependencies were absent. After installing project dependencies into `.venv` and `frontend/node_modules`, the original starting branch ran 74 backend tests but exposed Windows-specific failures: SHA-nested figure image paths exceeded path limits, temporary file cleanup encountered locked files, and symlink tests lacked the required Windows privilege. Frontend execution initially hit a sandboxed Vite spawn error. Running outside the restricted sandbox allowed frontend checks.

After adopting the reviewed continuation and fixing the Windows figure paths and CI test dependency, the upgraded branch passed 79 backend tests and four health/readiness/metrics API smoke checks. Three tests skipped for unavailable Tesseract or Windows symlink privilege. Frontend checks passed: 7 unit tests, lint, and production build. npm audit reported zero findings after compatible dependency lock updates.

## Measurable release criteria

| Level | Acceptance criteria |
| --- | --- |
| A: local prototype | API and frontend start; PDF upload/reopen, retrieval, extractive QA, citations, claims, and research-lab workflows pass; CPU fallback works; browser workflows and Compose are verified. |
| B: evaluated applied ML | Frozen paper-disjoint train/validation/calibration/test splits; comparable fixed and adaptive methods; at least three seeds for trained primary comparisons; paper-clustered uncertainty; measured cost; independent evidence judgments; negative results retained. |
| C: deployed prototype | Docker/CI pass; durable storage and migration/restore verified; authorized HTTPS deployment; real hosted browser/API workflows; security, monitoring, rollback, and capacity checks pass in declared scope. |

Current pass/partial/blocked assignments are in [`SCIENTIA_4_FINAL_ACCEPTANCE.md`](SCIENTIA_4_FINAL_ACCEPTANCE.md).
