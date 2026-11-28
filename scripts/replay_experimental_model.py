"""Run bounded offline lexical and experimental dense replay without serving changes."""

import argparse
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from research_lab.model_registry import contained, read_registry, sha256, verify_registry
from research_lab.retrieval import build_engine

SAFE_MODULES = {
    "sentence_transformers.models.Transformer", "sentence_transformers.models.Pooling",
    "sentence_transformers.models.Normalize", "sentence_transformers.base.modules.transformer.Transformer",
    "sentence_transformers.sentence_transformer.modules.pooling.Pooling",
    "sentence_transformers.sentence_transformer.modules.normalize.Normalize",
}


def load_inputs(path, maximum):
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or not 1 <= len(rows) <= maximum:
        raise ValueError("Replay input count is outside its resource limit.")
    identifiers = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "text"}:
            raise ValueError("Replay inputs must contain just id and text.")
        identifier, text = row["id"], row["text"]
        if (not isinstance(identifier, str) or not 1 <= len(identifier) <= 128 or identifier in identifiers
                or not isinstance(text, str) or not text.strip() or len(text) > 2_000):
            raise ValueError("Replay inputs need unique IDs and bounded text.")
        identifiers.add(identifier)
    return rows


def lexical_pass(documents, queries):
    by_chunk = {"\n" + item["text"]: item["id"] for item in documents}
    if len(by_chunk) != len(documents):
        raise ValueError("Replay corpus contains duplicate text.")
    engine = build_engine([{"title": "", "elements": [{"text": item["text"]}]} for item in documents])
    results = []
    for row in queries:
        started = time.perf_counter()
        ranking = [by_chunk[chunk] for chunk, _ in engine.search(row["text"], top_k=10)]
        results.append({"id": row["id"], "lexical": ranking,
                        "lexical_ms": (time.perf_counter() - started) * 1_000})
    return results


def dense_pass(path, row, documents, queries, results):
    import torch
    from sentence_transformers import SentenceTransformer

    directory = contained(path.parent.resolve(), row["directory"])
    configuration = json.loads((directory / "modules.json").read_text())
    if (not isinstance(configuration, list) or not configuration
            or any(module.get("type") not in SAFE_MODULES for module in configuration)):
        raise ValueError("Replay requires the supported built-in sentence-transformer modules.")
    for module in configuration:
        if module["path"]:
            contained(directory, module["path"])
    device = "cpu" if row["profile"] == "cpu" else "cuda"
    if device == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("GPU is unavailable.")
        torch.cuda.reset_peak_memory_stats()
    torch.set_num_threads(4)

    start = time.perf_counter()
    model = SentenceTransformer(str(directory), device=device, local_files_only=True, trust_remote_code=False,
                                model_kwargs={"use_safetensors": True})
    model.max_seq_length = min(model.max_seq_length or 128, 128)
    loaded_ms = (time.perf_counter() - start) * 1_000
    start = time.perf_counter()
    vectors = model.encode([doc["text"] for doc in documents], normalize_embeddings=True,
                           convert_to_numpy=True, batch_size=8, show_progress_bar=False)
    indexing_ms = (time.perf_counter() - start) * 1_000
    dense = []
    for query in queries:
        start = time.perf_counter()
        vector = model.encode(query["text"], normalize_embeddings=True, show_progress_bar=False)
        scores = vectors @ vector
        if any(not math.isfinite(float(score)) for score in scores):
            raise ValueError("Replay produced nonfinite scores.")
        ranking = sorted(range(len(scores)), key=lambda idx: (-scores[idx], documents[idx]["id"]))[:10]
        dense.append({"dense": [documents[idx]["id"] for idx in ranking],
                      "dense_ms": (time.perf_counter() - start) * 1_000})
    for item, candidate in zip(results, dense):
        item.update(candidate)
    return {"load_ms": loaded_ms, "indexing_ms": indexing_ms,
            "peak_gpu_bytes": int(torch.cuda.max_memory_allocated()) if device == "cuda" else None}


def replay(registry, model_id, version, docs, prompts):
    documents, queries = load_inputs(docs, 256), load_inputs(prompts, 50)
    results = lexical_pass(documents, queries)
    report = {"schema_version": 1, "mode": "offline_replay", "model": model_id, "version": version,
              "corpus_sha256": sha256(docs), "queries_sha256": sha256(prompts), "queries": results}
    try:
        registered = next(row for row in read_registry(registry) if (row["id"], row["version"]) == (model_id, version))
        verified = next(row for row in verify_registry(registry) if (row["id"], row["version"]) == (model_id, version))
        report.update(dense_pass(registry, registered, documents, queries, results))
        report.update({"experimental_state": "completed", "profile": verified["profile"],
                       "training_manifest_sha256": verified["manifest_sha256"]})
    except (OSError, ValueError, KeyError, TypeError, StopIteration, RuntimeError, ImportError):
        # A candidate failure never changes the primary lexical results.
        report["experimental_state"] = "lexical_fallback"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", type=Path)
    parser.add_argument("model")
    parser.add_argument("version")
    parser.add_argument("corpus", type=Path)
    parser.add_argument("queries", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        report = replay(args.registry, args.model, args.version, args.corpus, args.queries)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"{exc}\n")
