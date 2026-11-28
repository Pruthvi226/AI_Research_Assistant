# Scientia AI 3.0 project progress

Work resumed from GitHub branch `upgrade/scientia-3-foundation` at `e5bea35f` on 28 November 2026. The milestone table and evidence links are in [upgrade status](docs/upgrade/STATUS.md).

- M0–M2 have recorded acceptance within their documented scope.
- M3 now supports case-insensitive caption filtering and reopening saved figure regions for the selected owned PDF. The browser uses the existing authenticated manifest and image endpoints.
- The current Kaggle session exposes two Tesla T4 GPUs. No GPU runs were required for this increment. The Kaggle input directory was empty and no local model or dataset checkpoint was recovered. Tracked experiment reports remain available.
- See [next steps](NEXT_STEPS.md), the [experiment log](EXPERIMENT_LOG.md), and the [checkpoint manifest](CHECKPOINT_MANIFEST.json).

- The recovery audit and previously reported metrics are recorded in [RECOVERY_REPORT.md](RECOVERY_REPORT.md).

- M3.1 has a fixture-tested figure corpus freeze command. Public figure curation, independent judgments, and measured baselines are pending.

- Checkpoint persistence now uses the approved private Kaggle dataset. The separate Kaggle session verified model inference and continuation. M3 caption benchmarking is implemented and fixture-tested.

- M3 acquired nine figures from three PMC papers and added a blinded annotation workflow. The private Kaggle snapshot was verified. M4 has an experimental registry. M5 connected CI and derived figure deletion checks passed. See [acceptance evidence](docs/upgrade/ACCEPTANCE.md).

- M4 verified offline model replay on a restored checkpoint using CPU and GPU. An unavailable candidate preserved the baseline rankings. Production serving remains gated.

- Verified authenticated loopback CPU/GPU retrieval and lexical fallback. Recorded real PMC OCR and exploratory MuLMS dense caption results in the [final acceptance matrix](docs/upgrade/FINAL_ACCEPTANCE_MATRIX.md).

- The Level A candidate adds experimental readiness, startup warm-up, owner-scoped embedding caching and the measured local load harness. [Release disposition](docs/upgrade/RELEASE_CANDIDATE.md).
