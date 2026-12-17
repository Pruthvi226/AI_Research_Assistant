"""Regenerate stage-one SciFact router features from the pinned BEIR parquet."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from research_lab.adaptive import lexical_features
from research_lab.retrieval import build_engine, ranked_hits
from research_lab.schemas import canonical_json, checksum


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(report_path, baseline_path, corpus_path, queries_path, output):
    import pyarrow.parquet as parquet
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    baseline = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    documents = {str(row["_id"]): row for row in parquet.read_table(corpus_path).to_pylist()}
    queries = {str(row["_id"]): row for row in parquet.read_table(queries_path).to_pylist()}
    document_ids = baseline["index"]["document_ids"]
    if any(str(identifier) not in documents for identifier in document_ids):
        raise ValueError("Pinned BEIR corpus does not contain the measured pilot document IDs.")
    records = [{"record_id": str(identifier), "title": documents[str(identifier)]["title"],
                "source_uri": "BEIR/scifact", "source_type": "abstract", "license": "CC-BY-SA-4.0",
                "elements": [{"element_id": str(identifier), "page": None,
                              "text": documents[str(identifier)]["text"]}]}
               for identifier in document_ids]
    engine = build_engine(records)
    variant_map = {"legacy_bm25": "bm25", "dense": "dense", "rrf": "hybrid", "rrf_rerank": "hybrid_rerank"}
    if set(report["variants"]) != set(variant_map):
        raise ValueError("Expected the same four measured action variants.")
    by_action = {action: {str(row["query_id"]): row for row in report["variants"][variant]["per_query"]}
                 for variant, action in variant_map.items()}
    query_ids = sorted(by_action["bm25"])
    rows = []
    for query_id in query_ids:
        if any(query_id not in action for action in by_action.values()):
            raise ValueError("Action comparison is not paired on identical queries.")
        query = queries.get(query_id)
        if query is None:
            raise ValueError(f"Query text is missing for train query {query_id}.")
        if query_id not in set(baseline.get("train_query_ids", [])) and report["split"] != "train":
            raise ValueError("Training rows must originate from a train partition.")
        hits = ranked_hits(engine, records, query["text"], 10)
        features = lexical_features(query["text"], hits, records)
        outcomes = {}
        for action in variant_map.values():
            measured = by_action[action][query_id]
            outcomes[action] = {"quality": measured["metrics"]["ndcg@10"], "cost": measured["latency_ms"],
                                "metrics": measured["metrics"]}
        rows.append({"split": "train", "query_id": query_id, "features": features,
                     "outcomes": outcomes})
    payload = {"schema_version": 1, "dataset": "SciFact / BEIR train retrieval pilot",
               "source_report_checksum": checksum(report), "baseline_checksum": checksum(baseline),
               "corpus_file_sha256": file_hash(corpus_path), "queries_file_sha256": file_hash(queries_path),
               "corpus_subset_count": len(records), "query_count": len(rows), "rows": rows}
    payload["checksum"] = checksum(payload)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(canonical_json(payload) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "queries": len(rows), "records": len(records),
                      "checksum": payload["checksum"]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.report, args.baseline, args.corpus, args.queries, args.output)
