# M4 experimental registry preview

The authenticated Lab capabilities endpoint adds a read-only experimental inventory. Experiment Studio displays model ID, version and CPU/GPU profile. The default installation serves the existing lexical baseline. No registry entry changes inference behavior.

To create a local registry, set `LAB_MODEL_REGISTRY` to the path of a JSON object with `schema_version: 1` and a `models` array. Each entry has `id`, `version`, `profile` (`cpu` or `gpu`), `directory` (relative to the registry file) and `manifest_sha256` (expected training manifest digest). Place the artifact directory alongside the registry. The verifier compares every file, rejects extra files and symlinks, and requires safe tensor model weights.

```sh
python scripts/verify_model_registry.py /path/to/local/registry.json
python scripts/upgrade_baseline.py verify
```

The API reports declared metadata. Use the offline verification command before trial inference. The registry does not activate models. Inference loaders, shadow serving, runtime monitoring, resource enforcement, promotion and rollback are still open.
