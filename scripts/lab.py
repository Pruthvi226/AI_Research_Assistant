"""Offline Scientia lab CLI. Requires explicit config/output; never loads .env."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def read_config(path):
    # JSON is a supported YAML subset and keeps the CPU runtime dependency-light.
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Config must be a JSON object.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    worker = sub.add_parser("worker", help="Poll leased SQLite lab jobs in a separate process.")
    worker.add_argument("--database", type=Path)
    worker.add_argument("--once", action="store_true")
    worker.add_argument("--drain", action="store_true")
    for command in ("data", "index"):
        nested = sub.add_parser(command).add_subparsers(dest="action", required=True)
        nested.add_parser("prepare" if command == "data" else "build").add_argument("--config", type=Path, required=True)
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("--config", type=Path, required=True)
    training = sub.add_parser("train", help="Optional offline shared-encoder contrastive training.")
    training.add_argument("--config", type=Path, required=True)
    training.add_argument("--kaggle", action="store_true", help="Resume from and publish to the private Kaggle checkpoint dataset.")
    args = parser.parse_args()
    if args.command == "doctor":
        print(json.dumps({"python": sys.version.split()[0], "cpu_baseline": True,
                          "optional_modules": {name: importlib.util.find_spec(name) is not None for name in ("torch", "sentence_transformers", "faiss")},
                          "training": "optional_offline_cpu", "external_provider_calls": False}, indent=2))
        return 0
    from research_lab.storage import LabStore
    from research_lab.worker import Worker, validate_queries
    from research_lab.schemas import canonical_json
    if args.command == "worker":
        if args.database:
            database = args.database.resolve()
        else:
            from config import FlaskConfig
            database = Path(FlaskConfig.DATABASE_URI)
        if not database.is_file():
            raise ValueError("Database must exist. Use the same storage configuration as the API.")
        worker = Worker(LabStore(database))
        while True:
            worked = worker.once()
            if args.once or (args.drain and not worked):
                break
            if not worked:
                time.sleep(1)
        return 0
    config = read_config(args.config)
    if args.command == "evaluate" and config.get("task") == "claims":
        from research_lab.claims import benchmark
        output = Path(config["output"]).resolve()
        if output.exists():
            raise ValueError("Output exists; choose a fresh run.")
        result = benchmark(config)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(canonical_json(result) + "\n", encoding="utf-8")
        print(f"Claim evaluation complete: {output}")
        return 0
    if args.command == "evaluate" and config.get("task") == "qasper":
        from research_lab.qa_benchmark import evaluate_qasper
        output = Path(config["output"]).resolve()
        if output.exists():
            raise ValueError("Output exists; choose a fresh research run path.")
        result = evaluate_qasper(config)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(canonical_json(result) + "\n", encoding="utf-8")
        print(f"QASPER evaluation complete: {output}")
        return 0
    if args.command == "train" or (args.command == "evaluate" and config.get("variants")):
        from research_lab.neural import train, compare
        if args.command == "train" and args.kaggle:
            from kaggle_checkpoints import train_and_publish
            manifest = train_and_publish(config, train, canonical_json)
            print(f"Kaggle checkpoint verified: {manifest['training_checkpoint']}")
            return 0
        result = train(config) if args.command == "train" else compare(config)
        output = Path(config["output"]).resolve()
        if output.exists():
            raise ValueError("Research result output exists; choose a fresh run path.")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(canonical_json(result) + "\n", encoding="utf-8")
        print(f"{args.command} complete: {output}")
        return 0
    database = Path(config["database"]).resolve()
    output_name = config.get("outputs", {}).get(args.command, config.get("output"))
    if not output_name:
        raise ValueError("Config requires an explicit output path for this command.")
    output = Path(output_name).resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    store = LabStore(database)
    owner = config["owner"]
    if not isinstance(owner, str) or not owner:
        raise ValueError("An explicit local owner is required.")
    if args.command == "data":
        records = []
        with Path(config["records"]).open(encoding="utf-8") as stream:
            for line in stream:
                if len(line.encode()) > 200000:
                    raise ValueError("Input line exceeds 200000 bytes.")
                if line.strip():
                    records.append(json.loads(line))
                if len(records) > 1000:
                    raise ValueError("M1 pilot supports at most 1000 records; no truncation is silent.")
        # Reuse the same corpus/version when replaying an identical offline config.
        corpora = store.list_corpora(owner, 50)
        corpus = next((c for c in corpora if c["name"] == config["name"]), None) or store.create_corpus(owner, config["name"])
        job = store.enqueue_import(owner, corpus["id"], records, config["source"], config["idempotency_key"])
        while Worker(store).once():
            pass
        job = store.job(owner, job["id"])
        if job["status"] != "succeeded":
            raise ValueError("Import did not succeed.")
        result = {"corpus_id": corpus["id"], "dataset_version_id": job["version_id"], "manifest": store.freeze(owner, job["version_id"])}
    else:
        version = json.loads(Path(config["dataset_manifest"]).read_text(encoding="utf-8"))["dataset_version_id"]
        if args.command == "index":
            job = store.enqueue(owner, version, "index", {}, "index:" + version)
        else:
            queries = json.loads(Path(config["queries"]).read_text(encoding="utf-8"))
            payload = {"queries": validate_queries(queries), "split": config["split"], "kind": config["kind"], "hypothesis": config["hypothesis"]}
            if payload["split"] not in {"train", "dev", "test"} or payload["kind"] not in {"fixture", "pilot"}:
                raise ValueError("Invalid split or experiment kind.")
            job = store.enqueue(owner, version, "evaluate", payload, config["idempotency_key"])
        while Worker(store).once():
            pass
        job = store.job(owner, job["id"])
        if job["status"] != "succeeded":
            raise ValueError("Job did not succeed.")
        result = job["result"]
    output.parent.mkdir(parents=True, exist_ok=True)
    encoded = canonical_json(result) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") != encoded:
        raise ValueError("Output exists with different content; choose a fresh output path.")
    output.write_text(encoded, encoding="utf-8")
    print(f"{args.command} complete: {output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        print(f"Lab failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
