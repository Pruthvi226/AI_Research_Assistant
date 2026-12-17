# Private Kaggle checkpoints

The approved dataset is `pandugapruthviraj/scientia-ai-checkpoints`. Version 1 contains 20 reports, split metadata and handoff artifacts. The upload was downloaded again and all 20 SHA-256 digests matched.

## Start a new session

Clone or update the GitHub upgrade branch. Install the existing CPU research dependencies and prepare the same pinned training pairs and encoder described in [M2](M2.md). Use fresh paths for `checkpoint_output` and `output` in each run configuration. Use `--kaggle` to download the latest snapshot at command startup and pass its checkpoint to the existing trainer. With a bootstrap snapshot that has no model, the trainer starts from its pinned encoder. An unavailable or invalid remote snapshot stops the command.

```sh
python scripts/lab.py train --kaggle --config path/to/run-config.json
python scripts/kaggle_checkpoints.py restore .codex-test/research/recovered
```

For a read-only restoration check, attach the private dataset to a separate Kaggle notebook and use `restore ... --mounted /kaggle/input/scientia-ai-checkpoints`. A credential is unnecessary for the mounted restore itself.

Use an already configured Kaggle CLI or its secure `KAGGLE_API_TOKEN` environment variable. In a notebook, setting `SCIENTIA_KAGGLE_USE_SECRET=1` allows the command to read the enabled Kaggle Secret `SCIENTIA_KAGGLE_API_TOKEN` for the Kaggle subprocess. Keep secrets out of artifact staging.

## Snapshot contents

Use one publisher at a time. Each successful Kaggle training invocation publishes a new dataset version and verifies the same manifest and per-file SHA-256 checksums on download. A complete checkpoint directory includes safe tensor weights, optimizer tensors and metadata, CPU Torch RNG state, and the trainer manifest. The existing CPU trainer uses fixed learning rate and full precision, so it has no scheduler or scaler state. Future trainers should stage their scheduler and scaler state alongside their checkpoints when applicable.

For manual publication, build a staging directory with only reviewed checkpoint files, results, splits, evaluation artifacts and handoff records. Use a complete snapshot because a new Kaggle version represents the supplied files. Keep the checkpoint directory if the latest version should remain automatically resumable.

```sh
python scripts/kaggle_checkpoints.py publish path/to/stage \
  --checkpoint training/checkpoint-name --notes "Describe the verified milestone"
```

Publishing preserves old Kaggle versions. The manifest captures the source Git commit, logical checkpoint path, and per-file hashes. Kaggle expands uploaded tar bundles and the restore checks the expanded files individually. Automatic training publication occurs after each successful configured run. Long trainers still need their own periodic checkpoint cadence and equivalent continuation checks.

The separate-session smoke check requires successful inference and optimizer continuation.

## Verified recovery run

Version 2 held the first trained CPU smoke checkpoint. The [separate private Kaggle run](https://www.kaggle.com/code/pandugapruthviraj/scientia-checkpoint-restore-smoke) verified 34 files, loaded the model, produced two finite normalized 384-dimensional vectors, and advanced from step 1 to 2 with a reload maximum absolute error of 0.0. The [verification report](../../research/reports/kaggle-restore-smoke.json) records the snapshot hash and run environment.

The automatic CLI also resumed from step 1, published step 2 in version 3, and verified its downloaded files before returning success. It selects the newest compatible checkpoint using the effective training configuration and training data. Matching checkpoints superseded in a current snapshot remain in prior versions. Training metrics are retained in the latest snapshot. The smoke used authored examples and CPU compute.

Version 4 carries the same step-2 checkpoint, the independent restore result and updated recovery documents. All 38 files matched on readback and Kaggle reported the dataset as private.
