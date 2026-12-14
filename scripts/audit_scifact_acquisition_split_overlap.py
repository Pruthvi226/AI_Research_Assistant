"""Post-hoc audit of positive-document/query overlap across all SciFact splits."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq


def read_qrels(path):
    labels = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            labels[row["query-id"]][row["corpus-id"]] = int(row["score"])
    return labels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-qrels", type=Path, required=True)
    parser.add_argument("--test-qrels", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--development-manifest", type=Path, required=True)
    parser.add_argument("--test-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    train_labels, test_labels = read_qrels(args.train_qrels), read_qrels(args.test_qrels)
    rows = pq.read_table(args.queries).to_pylist()
    text = {str(r.get("_id", r.get("id"))): " ".join(re.findall(r"[a-z0-9]+", str(r.get("text", r.get("title", ""))).casefold())) for r in rows}
    dev = json.loads(args.development_manifest.read_text(encoding="utf-8"))
    test = json.loads(args.test_manifest.read_text(encoding="utf-8"))
    split = {qid: name for name, values in dev["splits"].items() for qid in values["query_ids"]}
    split.update({qid: "test" for qid in test["splits"]["test"]["query_ids"]})
    labels = train_labels | test_labels
    if set(labels) != set(split):
        raise ValueError("Qrels and frozen split query IDs do not match exactly.")

    positive_splits_by_doc = defaultdict(set)
    queries_by_split = defaultdict(set)
    positive_docs_by_split = defaultdict(set)
    normalized_queries_by_split = defaultdict(set)
    parent = {qid: qid for qid in labels}
    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item
    def union(left, right):
        a, b = find(left), find(right)
        if a != b:
            parent[max(a, b)] = min(a, b)

    first_by_doc, first_by_text = {}, {}
    for qid, judgments in labels.items():
        name = split[qid]
        queries_by_split[name].add(qid)
        normalized_queries_by_split[name].add(text[qid])
        for document_id, grade in judgments.items():
            if grade <= 0:
                continue
            positive_splits_by_doc[document_id].add(name)
            positive_docs_by_split[name].add(document_id)
            if document_id in first_by_doc:
                union(qid, first_by_doc[document_id])
            else:
                first_by_doc[document_id] = qid
        if text[qid] in first_by_text:
            union(qid, first_by_text[text[qid]])
        else:
            first_by_text[text[qid]] = qid

    shared_doc_counts = defaultdict(int)
    for doc_id, names in positive_splits_by_doc.items():
        ordered = sorted(names)
        for i, left in enumerate(ordered):
            for right in ordered[i+1:]:
                shared_doc_counts[f"{left}__{right}"] += 1
    exact_query_counts = defaultdict(int)
    text_splits = defaultdict(set)
    for qid, normalized in text.items():
        if qid in split:
            text_splits[normalized].add(split[qid])
    for names in text_splits.values():
        ordered = sorted(names)
        for i, left in enumerate(ordered):
            for right in ordered[i+1:]:
                exact_query_counts[f"{left}__{right}"] += 1
    components = defaultdict(set)
    component_sizes = defaultdict(int)
    for qid in labels:
        root = find(qid)
        components[root].add(split[qid])
        component_sizes[root] += 1
    mixed_components = [root for root, names in components.items() if len(names) > 1]
    mixed_test_queries = sum(1 for qid in test_labels if find(qid) in mixed_components)
    output = {
        "schema_version": 1,
        "status": "posthoc_leakage_audit_no_policy_changes",
        "query_counts": {name: len(values) for name, values in queries_by_split.items()},
        "positive_document_counts": {name: len(values) for name, values in positive_docs_by_split.items()},
        "shared_positive_document_ids_between_splits": dict(shared_doc_counts),
        "exact_normalized_query_texts_shared_between_splits": dict(exact_query_counts),
        "combined_document_or_text_group_count": len(components),
        "cross_split_connected_component_count": len(mixed_components),
        "test_queries_in_cross_split_components": mixed_test_queries,
        "test_component_count_after_global_union": len({find(qid) for qid in test_labels}),
        "dev_manifest_sha256": hashlib.sha256(args.development_manifest.read_bytes()).hexdigest(),
        "test_manifest_sha256": hashlib.sha256(args.test_manifest.read_bytes()).hexdigest(),
        "interpretation": "A positive-document or exact-query overlap across partitions means the reported within-test paper-group bootstrap does not account for all cross-partition dependence; do not interpret the held-out interval as fully paper-disjoint unless all overlap counts are zero.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
