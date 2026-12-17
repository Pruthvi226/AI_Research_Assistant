"""Prepare test-only paper clusters after the development protocol is frozen."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--test-qrels", type=Path, required=True)
    parser.add_argument("--freeze-manifest", type=Path, default=Path("research/protocols/adaptive-evidence-acquisition-freeze-v1.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    freeze = json.loads(args.freeze_manifest.read_text(encoding="utf-8"))
    if freeze.get("status") != "FROZEN_BEFORE_TEST_QRELS_ACCESS":
        raise SystemExit("Refusing to read test qrels: a valid development freeze is required.")
    for label, path in freeze["frozen_files"].items():
        if sha256(Path(path)) != freeze["sha256"][label]:
            raise SystemExit(f"Frozen file changed before test evaluation: {path}")

    corpus_rows = pq.read_table(args.corpus, columns=["_id"]).to_pylist()
    query_rows = pq.read_table(args.queries).to_pylist()
    document_ids = {str(row["_id"]) for row in corpus_rows}
    query_map = {str(row.get("_id", row.get("id"))): str(row.get("text", row.get("title", ""))) for row in query_rows}
    labels = defaultdict(dict)
    with args.test_qrels.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            query_id, document_id = row["query-id"], row["corpus-id"]
            if query_id not in query_map or document_id not in document_ids:
                raise ValueError("Official test qrels include an unknown query or document ID.")
            labels[query_id][document_id] = int(row["score"])
    if not labels:
        raise ValueError("No test judgments found.")

    parent = {query_id: query_id for query_id in labels}
    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item
    def union(left, right):
        a, b = find(left), find(right)
        if a != b:
            parent[max(a, b)] = min(a, b)

    first_document, first_text = {}, {}
    for query_id, judgments in labels.items():
        for document_id, relevance in judgments.items():
            if relevance > 0:
                if document_id in first_document:
                    union(query_id, first_document[document_id])
                else:
                    first_document[document_id] = query_id
        normalized = " ".join(re.findall(r"[a-z0-9]+", query_map[query_id].casefold()))
        if normalized in first_text:
            union(query_id, first_text[normalized])
        else:
            first_text[normalized] = query_id
    groups = defaultdict(list)
    for query_id in labels:
        groups[find(query_id)].append(query_id)
    group_by_query = {query_id: hashlib.sha256("|".join(sorted(members)).encode()).hexdigest()[:16]
                      for members in groups.values() for query_id in members}
    manifest = {
        "schema_version": 1, "dataset": "BEIR SciFact official test",
        "scope": "held-out test; constructed only after frozen development protocol",
        "frozen_development_manifest_sha256": sha256(args.freeze_manifest),
        "test_qrels_sha256": sha256(args.test_qrels), "test_query_count": len(labels),
        "qrels_row_count": sum(map(len, labels.values())), "independent_group_count": len(groups),
        "grouping": "union queries sharing a positive evidence document ID or identical normalized query text",
        "splits": {"test": {"query_ids": sorted(labels, key=lambda value: (int(value) if value.isdigit() else 10**30, value)),
                             "query_count": len(labels)}},
        "query_group_id": group_by_query,
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    manifest["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "queries": len(labels), "groups": len(groups),
                      "test_qrels_sha256": manifest["test_qrels_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
