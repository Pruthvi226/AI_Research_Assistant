# Session handoff

Start with the [recovery report](RECOVERY_REPORT.md) and [manifest](RECOVERY_MANIFEST.json). The upgrade branch is the active line of work. Verify each major commit against the live GitHub ref after pushing it.

Nine PMC figures from three rights-reviewed papers and the annotation protocol were frozen and verified in private Kaggle dataset version 5. Next, expand the seed and collect independent judgments. The [PMC figure data card](research/data_cards/PMC_FIGURE_CORPUS.md) describes the fixture-tested freeze command and the remaining source and figure rights review. The tracked software fixture and previously reported scores serve different purposes. Keep the two evidence records distinct.

The private Kaggle dataset has verified authored-pair checkpoints. A separate Kaggle session loaded version 2 and resumed training. The automatic CLI then verified version 3. The latest version preserves the model and independent restore report. See [Kaggle checkpoint operations](docs/upgrade/KAGGLE_CHECKPOINTS.md). Continue with dataset provenance and fixture-tested code before starting a long training job.

See [external judgments](docs/upgrade/M3_EXTERNAL_JUDGMENTS.md) for the measured secondary MuLMS diagnostic and reviewer alias configuration. The primary graded relevance gate still requires compatible independent labels.

Private Kaggle version 7 was verified across 71 files. It also contains the blinded packet bundle under `corpora/pmc-review-v1` and preserves the current step-2 model.

The [final matrix](docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md) records real CPU/GPU loopback inference, Tesseract on the PMC seed and dense MuLMS caption evidence. Run model serving only under the experimental staging flags.

Private snapshot 8 was verified across 78 files. The experimental GPU evidence control passed a real Chromium test against the isolated application API.

Resume with `git fetch origin && git switch upgrade/scientia-3-foundation && git merge --ff-only origin/upgrade/scientia-3-foundation`. Recover privately with `python scripts/kaggle_checkpoints.py restore .codex-test/research/recovered`. Use [the reproducibility package](docs/upgrade/REPRODUCIBILITY.md) and the [Level A candidate notes](docs/upgrade/RELEASE_CANDIDATE.md).

Private Kaggle version 9 passed SHA-256 readback for 83 files. It contains the current step-2 checkpoint, the three startup and load controls, and the Level A release documentation.

Level A closure is documented in [FINAL_PROJECT_REPORT.md](FINAL_PROJECT_REPORT.md). No further work is scheduled. Resume only if an identified external dependency is resolved.

Verified private Kaggle version 10 contains 86 files and the current step-2 checkpoint. Restore with `python scripts/kaggle_checkpoints.py restore .codex-test/research/recovered` in a fresh destination. The [closure CI run](https://github.com/Pruthvi226/AI_Research_Assistant/actions/runs/46194345857) includes the hosted CPU Compose build and smoke.

## FastAPI continuation

Work continues on `continuation/scientia-level-b-c`. The public GitHub remote did not contain this branch or original continuation commit `c057c0f7`. The signed-off baseline `4b06a09e` is present unchanged. Version 13 authorized private checkpoint contains `continuation-neural/source.patch.txt`; its checked replay onto `d8212722` produced local Flask reference `322b2b09`. Private version 13 was restored and all 163 files matched their SHA-256 digests.

Use `gh auth login --hostname github.com --git-protocol https --web` with write access, then `gh auth setup-git`. Push through `git push -u origin continuation/scientia-level-b-c` and compare the local commit with `git ls-remote origin refs/heads/continuation/scientia-level-b-c`. Inspect the resulting CI runs before opening a pull request for the default branch. [Acceptance status](docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md) · [Render setup](RENDER_DEPLOYMENT.md)

## Database and release recovery

The release preserves PostgreSQL Alembic revisions, the SQLite importer and private file-volume profile. See [database migration](docs/upgrade/DATABASE_MIGRATION.md). To recover the candidate on another host, restore the authorized dataset with `python scripts/kaggle_checkpoints.py restore <new-private-directory>`, verify the snapshot manifest, check out `d8212722` to a new continuation branch, and apply `fastapi-postgres-release/source.patch.txt` with `git am`. The patch includes the recovered three-commit continuation and subsequent release commits. GitHub has no verified remote continuation ref.

Private dataset version 14 was independently downloaded by immutable version number. All 211 payload files passed SHA-256 and the recovered source patch matched the workspace copy byte-for-byte. It reproduces release source commit `f14c7ce4` by tree. The previous version 13 manifest remained byte-identical. The subsequent repository receipt records this readback. [Checkpoint receipt](CHECKPOINT_MANIFEST.json) · [Recovery manifest](RECOVERY_MANIFEST.json)
