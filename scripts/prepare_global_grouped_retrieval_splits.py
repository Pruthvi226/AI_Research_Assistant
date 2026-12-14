"""Build query partitions from globally connected evidence/query groups.

The searchable corpus is retained in full for every partition. Positive qrels
are used only to define connected groups; partition metrics are computed later.
This is retrospective for any benchmark whose qrels have already been observed.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors


DOI_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", re.I)
PARTS = ("train", "validation", "calibration", "test")


class UnionFind:
    def __init__(self, values):
        self.parent = {value: value for value in values}

    def find(self, value):
        parent = self.parent[value]
        if parent != value:
            self.parent[value] = self.find(parent)
        return self.parent[value]

    def union(self, left, right):
        a, b = self.find(left), self.find(right)
        if a != b:
            lo, hi = sorted((a, b))
            self.parent[hi] = lo


def normalize_query(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_qrels(items):
    judgments, source_partition = defaultdict(dict), {}
    input_hashes = {}
    for name, path in items:
        input_hashes[name] = sha256(path)
        with path.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                qid, did = row["query-id"], row["corpus-id"]
                score = float(row["score"])
                if qid in source_partition and source_partition[qid] != name:
                    raise ValueError(f"query {qid} appears in multiple source qrels partitions")
                source_partition[qid] = name
                judgments[qid][did] = score
    if not judgments:
        raise ValueError("No qrels rows were found")
    return judgments, source_partition, input_hashes


def load_rows(path: Path):
    if path.suffix.lower() == ".parquet":
        return pq.read_table(path).to_pylist()
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def parse_qrels_arg(values):
    result = []
    for value in values:
        name, sep, path = value.partition("=")
        if not sep or not name or not path:
            raise argparse.ArgumentTypeError("qrels must be named SOURCE=PATH")
        result.append((name, Path(path)))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--qrels", action="append", required=True, metavar="SOURCE=PATH")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fractions", default="train=.60,validation=.15,calibration=.15,test=.10")
    parser.add_argument("--near-duplicate-cosine", type=float, default=.90)
    args = parser.parse_args()
    qrels_files = parse_qrels_arg(args.qrels)
    fractions = {key: float(value) for key, value in
                 (part.split("=", 1) for part in args.fractions.split(","))}
    if set(fractions) != set(PARTS) or any(value <= 0 for value in fractions.values()):
        raise ValueError(f"fractions must specify positive values for {PARTS}")
    if not np.isclose(sum(fractions.values()), 1.0):
        raise ValueError("partition fractions must sum to 1")

    corpus_rows = load_rows(args.corpus)
    query_rows = load_rows(args.queries)
    query_text = {str(row.get("_id", row.get("id"))): str(row.get("text", row.get("title", "")))
                  for row in query_rows}
    if len(query_text) != len(query_rows):
        raise ValueError("query IDs must be unique")
    doc_ids, doi_by_doc = set(), defaultdict(set)
    doc_to_doi = {}
    for row in corpus_rows:
        did = str(row.get("_id", row.get("id")))
        doc_ids.add(did)
        values = set()
        for key in ("doi", "DOI", "paper_id", "paperId", "source_paper_id", "pmid"):
            value = row.get(key)
            if value:
                values.add(str(value).casefold().strip())
        metadata = row.get("metadata") or row.get("meta") or {}
        if isinstance(metadata, dict):
            for key in ("doi", "DOI", "paper_id", "paperId", "source_paper_id", "pmid"):
                if metadata.get(key):
                    values.add(str(metadata[key]).casefold().strip())
        text = " ".join(str(row.get(key, "")) for key in ("title", "text", "abstract"))
        for doi in DOI_RE.findall(text):
            values.add(doi.rstrip(".,;:)").casefold())
        doc_to_doi[did] = values
        for value in values:
            doi_by_doc[value].add(did)

    judgments, source_partition, qrels_hashes = read_qrels(qrels_files)
    if set(judgments) - set(query_text):
        raise ValueError("qrels reference query IDs absent from the query catalog")
    missing_qrel_doc_ids = sorted({did for rows in judgments.values() for did, grade in rows.items()
                                   if grade > 0 and did not in doc_ids})

    groups = UnionFind(judgments)
    evidence_first, doi_first, exact_first = {}, {}, {}
    evidence_links = 0
    for qid, labels in judgments.items():
        for did, grade in labels.items():
            if grade <= 0:
                continue
            evidence_links += 1
            if did in evidence_first:
                groups.union(qid, evidence_first[did])
            else:
                evidence_first[did] = qid
            for doi in doc_to_doi.get(did, ()):
                if doi in doi_first:
                    groups.union(qid, doi_first[doi])
                else:
                    doi_first[doi] = qid
        normalized = normalize_query(query_text[qid])
        exact_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        if exact_hash in exact_first:
            groups.union(qid, exact_first[exact_hash])
        else:
            exact_first[exact_hash] = qid

    # Candidate near-duplicates are found with sparse character n-gram cosine;
    # sequence similarity then filters shared-topic but nonduplicate wording.
    qids = sorted(judgments)
    normalized = [normalize_query(query_text[qid]) for qid in qids]
    near_pairs = []
    if len(qids) > 1:
        matrix = TfidfVectorizer(analyzer="char", ngram_range=(3, 5), binary=True,
                                 norm="l2", min_df=1, dtype=np.float32).fit_transform(normalized)
        neighbors = NearestNeighbors(metric="cosine", algorithm="brute", n_jobs=1)
        neighbors.fit(matrix)
        distances, indices = neighbors.radius_neighbors(matrix, radius=1 - args.near_duplicate_cosine)
        seen = set()
        for i, (dists, neighbors_i) in enumerate(zip(distances, indices)):
            for distance, j in zip(dists, neighbors_i):
                if i == j:
                    continue
                left, right = sorted((i, int(j)))
                if (left, right) in seen:
                    continue
                seen.add((left, right))
                a, b = normalized[left], normalized[right]
                if min(len(a), len(b)) < 25:
                    continue
                ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
                if ratio >= .92:
                    groups.union(qids[left], qids[right])
                    near_pairs.append({"query_ids": [qids[left], qids[right]],
                                       "char_ngram_cosine": float(1 - distance),
                                       "sequence_ratio": ratio})

    components = defaultdict(list)
    for qid in qids:
        components[groups.find(qid)].append(qid)
    if len(components) < len(PARTS):
        raise ValueError(f"only {len(components)} globally connected components for {len(PARTS)} partitions")

    target = {name: fractions[name] * len(qids) for name in PARTS}
    counts = Counter()
    assigned = {name: [] for name in PARTS}
    ordered = sorted(components.values(), key=lambda members: (
        -len(members), hashlib.sha256("|".join(sorted(members)).encode()).hexdigest()))
    for members in ordered:
        destination = min(PARTS, key=lambda name: (
            (counts[name] + len(members) - target[name]) ** 2 - (counts[name] - target[name]) ** 2,
            name))
        assigned[destination].extend(members)
        counts[destination] += len(members)

    split_by_qid = {qid: name for name, members in assigned.items() for qid in members}
    violations = defaultdict(set)
    for qid, labels in judgments.items():
        part = split_by_qid[qid]
        for did, grade in labels.items():
            if grade > 0:
                violations[("evidence_id", did)].add(part)
                for doi in doc_to_doi.get(did, ()):
                    violations[("doi", doi)].add(part)
        normalized_query = normalize_query(query_text[qid])
        violations[("normalized_query_hash", hashlib.sha256(normalized_query.encode()).hexdigest())].add(part)
    broken = {f"{kind}:{value}": sorted(parts) for (kind, value), parts in violations.items() if len(parts) > 1}
    if broken:
        raise AssertionError(f"globally grouped entity crosses partitions: {list(broken)[:5]}")

    group_by_query = {qid: hashlib.sha256("|".join(sorted(members)).encode()).hexdigest()[:16]
                      for members in components.values() for qid in members}
    source_counts = {source: Counter(split_by_qid[qid] for qid in qids if source_partition[qid] == source)
                     for source, _ in qrels_files}
    result = {
        "schema_version": 1,
        "dataset": "globally grouped retrieval query partitions",
        "status": "retrospective_group_split; outcome metrics must be evaluated only after freezing policy",
        "source_qrels_sha256": qrels_hashes,
        "corpus_sha256": sha256(args.corpus),
        "queries_sha256": sha256(args.queries),
        "corpus_document_count": len(corpus_rows),
        "query_count": len(qids),
        "source_query_partition_counts": {name: len([q for q in qids if source_partition[q] == name])
                                           for name, _ in qrels_files},
        "source_to_global_partition_counts": {name: dict(counts) for name, counts in source_counts.items()},
        "positive_qrels_count": evidence_links,
        "positive_qrel_document_ids_missing_from_corpus": missing_qrel_doc_ids,
        "positive_qrel_missing_document_id_count": len(missing_qrel_doc_ids),
        "canonical_paper_id_definition": "dataset corpus _id; no separate paper metadata field was supplied",
        "doi_source": "explicit DOI/PMID metadata or DOI string in title/abstract when present",
        "doi_paper_count": len(doi_by_doc),
        "doi_document_count": sum(len(docs) for docs in doi_by_doc.values()),
        "grouping": ["positive evidence corpus IDs", "DOI/PMID identifiers where present",
                     "SHA-256 of normalized query text", "near-duplicate query text (char n-gram cosine and sequence ratio >= .92)"],
        "near_duplicate_query_pair_count": len(near_pairs),
        "near_duplicate_query_pairs": near_pairs,
        "partition_fractions_target": fractions,
        "partition_query_counts": {name: len(assigned[name]) for name in PARTS},
        "global_component_count": len(components),
        "largest_component_query_count": max(map(len, components.values())),
        "query_group_id": group_by_query,
        "splits": {name: {"query_ids": sorted(assigned[name]), "query_count": len(assigned[name])}
                   for name in PARTS},
        "global_entity_cross_partition_violations": broken,
        "corpus_policy": "Full searchable corpus remains available in each split; only query groups are partitioned.",
    }
    canonical = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    result["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "groups": len(components),
                      "largest_component": result["largest_component_query_count"],
                      "partition_query_counts": result["partition_query_counts"],
                      "source_to_global_partition_counts": result["source_to_global_partition_counts"],
                      "near_duplicate_pairs": len(near_pairs), "violations": len(broken)}, indent=2))


if __name__ == "__main__":
    main()
