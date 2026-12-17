# M4 experimental registry preview

The authenticated Lab capabilities endpoint adds a read-only experimental inventory. Experiment Studio displays model ID, version and CPU/GPU profile. The default installation serves the existing lexical baseline. No registry entry changes inference behavior.

To create a local registry, set `LAB_MODEL_REGISTRY` to the path of a JSON object with `schema_version: 1` and a `models` array. Each entry has `id`, `version`, `profile` (`cpu` or `gpu`), `directory` (relative to the registry file) and `manifest_sha256` (expected training manifest digest). Place the artifact directory alongside the registry. The verifier compares every file, rejects extra files and symlinks, and requires safe tensor model weights.

```sh
python scripts/verify_model_registry.py /path/to/local/registry.json
python scripts/upgrade_baseline.py verify
```

The API reports declared metadata. Use the offline verification command before trial inference. The registry does not activate models. Live shadow serving, runtime monitoring, resource enforcement, promotion and rollback are still open.


## Offline shadow replay

```sh
python scripts/replay_experimental_model.py registry.json model-id model-version \
  research/fixtures/m4-replay-documents.json research/fixtures/m4-replay-queries.json replay.json
```

The runner loads an integrity-verified local sentence-transformer artifact for the selected CPU or GPU profile, bounds input counts and text length, and releases the process after replay. Lexical rankings are computed first and preserved if the candidate fails. The report contains timing, peak GPU allocation, input hashes and IDs. Use approved offline data. The [smoke report](../../research/reports/m4-experimental-replay-smoke.json) records real CPU and GPU execution on three authored texts and two queries. It establishes software behavior only.
