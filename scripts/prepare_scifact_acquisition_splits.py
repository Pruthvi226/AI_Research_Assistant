"""Freeze a paper-grouped development/calibration split from BEIR SciFact train qrels.

This program intentionally accepts only qrels/train.tsv. It never reads the
official BEIR test qrels, so development choices cannot inspect final labels.
The split is deterministic and groups queries that share relevant corpus papers
or have identical normalized text.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class UnionFind:
    def __init__(self, values):
        self.parent = {value: value for value in values}

    def find(self, value):
        while self.parent[value] != value:
            self.parent[value] = self.parent[self.parent[value]]
            value = self.parent[value]
        return value

    def union(self, left, right):
        left, right = self.find(left), self.find(right)
        if left != right:
            low, high = sorted((left, right))
            self.parent[high] = low


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--train-qrels", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    corpus = pq.read_table(args.corpus).to_pylist()
    query_rows = pq.read_table(args.queries).to_pylist()
    query_map = {str(row.get("_id", row.get("id"))): row.get("text", row.get("title", "")) for row in query_rows}
    if not query_map or len(query_map) != len(query_rows):
        raise ValueError("Queries must have unique IDs and text.")
    document_ids = {str(row.get("_id", row.get("id"))) for row in corpus}
    judgments = defaultdict(dict)
    with args.train_qrels.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            query_id, document_id = row["query-id"], row["corpus-id"]
            if query_id not in query_map or document_id not in document_ids:
                raise ValueError("qrels refer to a missing query or corpus document.")
            judgments[query_id][document_id] = int(row["score"])
    query_ids = sorted(judgments, key=lambda value: (int(value) if value.isdigit() else 10**30, value))
    if len(query_ids) < 20:
        raise ValueError("Refusing to freeze a development split with fewer than 20 judged queries.")

    groups = UnionFind(query_ids)
    first_by_paper = {}
    first_by_claim = {}
    for query_id in query_ids:
        positives = sorted(document_id for document_id, score in judgments[query_id].items() if score > 0)
        for document_id in positives:
            if document_id in first_by_paper:
                groups.union(query_id, first_by_paper[document_id])
            else:
                first_by_paper[document_id] = query_id
        normalized = " ".join(re.findall(r"[a-z0-9]+", query_map[query_id].casefold()))
        if normalized in first_by_claim:
            groups.union(query_id, first_by_claim[normalized])
        else:
            first_by_claim[normalized] = query_id
    components = defaultdict(list)
    for query_id in query_ids:
        components[groups.find(query_id)].append(query_id)

    fractions = {"train": 0.60, "validation": 0.20, "calibration": 0.20}
    targets = {name: fractions[name] * len(query_ids) for name in fractions}
    counts = Counter()
    assigned = {name: [] for name in fractions}
    ordered_groups = sorted(components.values(), key=lambda rows: (-len(rows), hashlib.sha256("|".join(rows).encode()).hexdigest()))
    for rows in ordered_groups:
        destination = min(fractions, key=lambda name: ((counts[name] + len(rows) - targets[name]) ** 2 - (counts[name] - targets[name]) ** 2, name))
        assigned[destination].extend(rows)
        counts[destination] += len(rows)
    if any(not assigned[name] for name in fractions):
        raise ValueError("Paper-group structure did not allow all three partitions.")

    split_by_id = {query_id: name for name, values in assigned.items() for query_id in values}
    group_by_id = {}
    for rows in components.values():
        group_id = hashlib.sha256("|".join(sorted(rows)).encode()).hexdigest()[:16]
        group_by_id.update({query_id: group_id for query_id in rows})
    query_counts = Counter(split_by_id.values())
    positive_pair_counts = Counter()
    relevant_documents = defaultdict(set)
    for query_id, labels in judgments.items():
        split = split_by_id[query_id]
        for document_id, grade in labels.items():
            if grade > 0:
                positive_pair_counts[split] += 1
                relevant_documents[split].add(document_id)
    manifest = {
        "schema_version": 1,
        "dataset": "BEIR SciFact",
        "source": "BEIR/scifact parquet mirror and BeIR/scifact-qrels train.tsv",
        "scope": "development only; official test qrels are deliberately not read",
        "license": {"corpus_queries": "CC BY-NC 4.0 (BEIR mirror metadata)", "qrels": "CC BY-SA 4.0 (BeIR/scifact-qrels metadata)"},
        "corpus_file_sha256": sha256(args.corpus),
        "queries_file_sha256": sha256(args.queries),
        "train_qrels_file_sha256": sha256(args.train_qrels),
        "corpus_size": len(corpus),
        "query_catalog_size": len(query_rows),
        "eligible_train_query_count": len(query_ids),
        "train_qrels_row_count": sum(map(len, judgments.values())),
        "positive_judgments_only_count": sum(positive_pair_counts.values()),
        "missing qrels are unjudged": True,
        "grouping": "union queries sharing any positive evidence document ID or identical normalized query text",
        "split_fractions_target": fractions,
        "splits": {name: {
            "query_ids": sorted(values, key=lambda value: (int(value) if value.isdigit() else 10**30, value)),
            "query_count": len(values),
            "positive_judgments": positive_pair_counts[name],
            "distinct_positive_evidence_documents": len(relevant_documents[name]),
        } for name, values in assigned.items()},
        "query_group_id": group_by_id,
        "group_count": len(components),
        "largest_group_queries": max(map(len, components.values())),
        "split_seed": "deterministic hash tie-break; no RNG",
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    manifest["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "queries": len(query_ids), "groups": len(components), "split_counts": dict(query_counts), "manifest_sha256": manifest["manifest_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
