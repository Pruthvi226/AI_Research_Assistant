"""Seal the development artifacts before reading held-out qrels."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


FROZEN = [
    "backend/embeddings_engine.py",
    "research/data_cards/scifact-acquisition-splits-v1.json",
    "research/protocols/adaptive-evidence-acquisition-v2.md",
    "research/requirements-adaptive.txt",
    "scripts/run_scifact_sparse_actions.py",
    "scripts/evaluate_scifact_acquisition_policy.py",
    "scripts/prepare_scifact_test_splits.py",
    "scripts/evaluate_scifact_acquisition_test.py",
    "scripts/freeze_scifact_acquisition.py",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--raw-summary", type=Path, required=True)
    parser.add_argument("--development-report", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("research/protocols/adaptive-evidence-acquisition-freeze-v1.json"))
    args = parser.parse_args()
    summary = json.loads(args.raw_summary.read_text(encoding="utf-8"))
    development = json.loads(args.development_report.read_text(encoding="utf-8"))
    raw_sha = sha256(args.raw)
    if raw_sha != summary.get("raw_sha256") or raw_sha != development.get("input_sha256"):
        raise SystemExit("Raw development file hashes do not agree.")
    model_sha = sha256(args.model)
    if model_sha != development.get("model_sha256"):
        raise SystemExit("Trained model hash does not agree with the development report.")
    manifest = json.loads(Path(FROZEN[1]).read_text(encoding="utf-8"))
    if development.get("partition_counts") != {name: manifest["splits"][name]["query_count"]
                                                 for name in ("train", "validation", "calibration")}:
        raise SystemExit("Development report partitions do not match the frozen split manifest.")
    split_manifest_sha = manifest["manifest_sha256"]
    if summary.get("split_manifest_sha256") != split_manifest_sha:
        raise SystemExit("Raw outcomes were not produced from the frozen split manifest.")
    frozen_files = {name: name for name in FROZEN}
    hashes = {name: sha256(Path(path)) for name, path in frozen_files.items()}
    hashes["development_report"] = sha256(args.development_report)
    hashes["trained_model"] = model_sha
    result = {
        "schema_version": 1,
        "status": "FROZEN_BEFORE_TEST_QRELS_ACCESS",
        "freeze_date": "2026-12-14",
        "test_qrels_accessed": False,
        "development_raw_path": str(args.raw),
        "development_raw_sha256": raw_sha,
        "split_manifest_sha256": split_manifest_sha,
        "training_query_count": development["partition_counts"]["train"],
        "validation_query_count": development["partition_counts"]["validation"],
        "calibration_query_count": development["partition_counts"]["calibration"],
        "selected_marginal_model": development["selected_model"],
        "selected_marginal_beta_lambda": development["selected_conservative_parameters"],
        "primary_initial_policy": "direct utility ridge, 50% of always-BM25 validation mean latency budget",
        "primary_direct_lambda": development["validation_policy_results"]["direct_utility_ridge"]["validation_budget_results"]["50%"]["direct_utility"]["lambda"],
        "primary_cost_action_counts": development["validation_policy_results"]["direct_utility_ridge"]["validation_budget_results"]["50%"]["direct_utility"]["action_counts"],
        "frozen_files": frozen_files,
        "sha256": hashes,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "status": result["status"], "raw_sha256": raw_sha,
                      "selected_policy": result["primary_initial_policy"],
                      "lambda": result["primary_direct_lambda"], "model_sha256": model_sha}, indent=2))


if __name__ == "__main__":
    main()
