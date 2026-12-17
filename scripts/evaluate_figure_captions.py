"""Evaluate the existing lexical ranker on a frozen figure corpus split."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time

from freeze_figure_corpus import file_checksum

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

ORIGINS = {"caption_derived", "independent_visual"}


def evaluate(index, manifest_path, queries_path, queries_sha256, split):
    from research_lab.evaluation import query_metrics
    from research_lab.retrieval import build_engine

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source = index.read_bytes()
    if manifest["schema_version"] != 1 or hashlib.sha256(source).hexdigest() != manifest["source_index_sha256"]:
        raise ValueError("Caption index does not match the frozen corpus.")
    query_bytes = queries_path.read_bytes()
    if hashlib.sha256(query_bytes).hexdigest() != queries_sha256:
        raise ValueError("Judgments do not match their declared freeze checksum.")
    captions = {}
    for line in source.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["split"] == split:
            captions[f'{row["paper_id"]}/{row["figure_id"]}'] = row["caption"]
    frozen_ids = {f'{row["paper_id"]}/{row["figure_id"]}' for row in manifest["figures"] if row["split"] == split}
    if not captions or captions.keys() != frozen_ids or len(captions) != manifest["figure_counts"][split]:
        raise ValueError("Caption index and frozen split have different figure IDs.")
    queries = json.loads(query_bytes)
    if not isinstance(queries, list) or not queries:
        raise ValueError("At least one judged query is required.")
    query_ids = set()
    for query in queries:
        if not isinstance(query, dict):
            raise ValueError("Invalid query record.")
        identifier, text, origin, relevant = (query[key] for key in ("id", "text", "origin", "relevant"))
        if not isinstance(identifier, str) or not identifier.strip() or identifier in query_ids:
            raise ValueError("Queries need unique nonempty IDs.")
        if not isinstance(text, str) or not text.strip() or origin not in ORIGINS:
            raise ValueError("Queries need nonempty text and a supported origin.")
        if not isinstance(relevant, dict) or not relevant or any(
            key not in captions or type(grade) is not int or not 1 <= grade <= 3
            for key, grade in relevant.items()
        ):
            raise ValueError("Each judgment needs a figure in the selected split and a relevance grade from 1 to 3.")
        query_ids.add(identifier)

    by_chunk = {"\n" + caption: figure for figure, caption in sorted(captions.items())}
    engine = build_engine([{"title": "", "elements": [{"text": chunk[1:]}]} for chunk in by_chunk])
    results = []
    for query in queries:
        start = time.perf_counter()
        ranked = [by_chunk[chunk] for chunk, _ in engine.search(query["text"], top_k=10)]
        elapsed_ms = (time.perf_counter() - start) * 1000
        relevant = query["relevant"]
        legacy = query_metrics(ranked, relevant)
        metrics = {metric: legacy[metric] for metric in ("ndcg@10", "mrr@10", "recall@10")}
        for cutoff in (1, 5):
            metrics[f"recall@{cutoff}"] = len(set(ranked[:cutoff]) & relevant.keys()) / len(relevant)
        results.append({"query_id": query["id"], "origin": query["origin"], "ranking": ranked,
                        "judgments": relevant, "metrics": metrics, "latency_ms": elapsed_ms})

    groups = {}
    for origin in sorted(ORIGINS):
        subset = [row for row in results if row["origin"] == origin]
        if subset:
            groups[origin] = {"query_count": len(subset), "means": {
                metric: statistics.mean(row["metrics"][metric] for row in subset)
                for metric in subset[0]["metrics"]
            }}
    return {"schema_version": 1, "variant": "legacy_bm25_caption",
            "corpus_manifest_sha256": file_checksum(manifest_path), "query_sha256": queries_sha256,
            "split": split, "candidate_count": len(captions), "query_count": len(results),
            "groups": groups, "per_query": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("queries", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--queries-sha256", required=True)
    parser.add_argument("--split", choices=("validation", "test"), required=True)
    args = parser.parse_args()
    try:
        report = evaluate(args.index, args.manifest, args.queries, args.queries_sha256, args.split)
        with args.output.open("x", encoding="utf-8") as output:
            output.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
