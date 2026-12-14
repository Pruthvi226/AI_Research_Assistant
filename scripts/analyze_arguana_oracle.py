"""Development-only candidate recall and ranking-oracle analysis for ArguAna.

This script deliberately accepts only the train and validation partitions. It
does not read calibration/test judgments or score the previously observed
grouped test. BEIR's source file is named qrels/test.tsv, but this custom global
partition assigns source qids to train/validation/calibration/test groups.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any


ACTIONS = (
    "scientia_expanded_bm25",
    "okapi_bm25",
    "tfidf_cosine",
    "frozen_minilm",
    "bm25_minilm_rrf",
    "msmarco_crossencoder_top100",
    "train_adapted_minilm",
)
GENERATOR_ACTIONS = ("scientia_expanded_bm25", "tfidf_cosine", "frozen_minilm")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_dev_qrels(path: Path, allowed_qids: set[str]) -> dict[str, set[str]]:
    """Return labels only for train/validation qids; ignore all others."""
    relevant: dict[str, set[str]] = defaultdict(set)
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            parts = line.split()
            if len(parts) < 3 or parts[0] not in allowed_qids:
                continue
            if int(parts[2]) > 0:
                relevant[parts[0]].add(parts[1])
    return dict(relevant)


def dcg(ranked: list[str], relevant: set[str], cutoff: int = 10) -> float:
    return sum(
        (2.0**1 - 1.0) / math.log2(index + 2.0)
        for index, document_id in enumerate(ranked[:cutoff])
        if document_id in relevant
    )


def ndcg(ranked: list[str], relevant: set[str], cutoff: int = 10) -> float:
    ideal = dcg(list(relevant), relevant, cutoff)
    return dcg(ranked, relevant, cutoff) / ideal if ideal else 0.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--qrels", type=Path, required=True)
    parser.add_argument("--splits", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = json.loads(args.splits.read_text(encoding="utf-8"))
    partitions: dict[str, set[str]] = {}
    for name in ("train", "validation"):
        partitions[name] = set(manifest["splits"][name]["query_ids"])
    allowed = set.union(*partitions.values())
    if allowed & set(manifest["splits"]["calibration"]["query_ids"]):
        raise ValueError("development query partitions overlap calibration")
    if allowed & set(manifest["splits"]["test"]["query_ids"]):
        raise ValueError("development query partitions overlap test")

    rankings: dict[str, dict[str, list[str]]] = {}
    group_ids: dict[str, str] = {}
    with gzip.open(args.runs, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            query_id = row["query_id"]
            if query_id not in allowed:
                continue
            expected = "train" if query_id in partitions["train"] else "validation"
            if row["partition"] != expected:
                raise ValueError(f"rank archive partition mismatch for {query_id}")
            rankings[query_id] = row["rankings"]
            group_ids[query_id] = row["group_id"]

    if set(rankings) != allowed:
        raise ValueError(f"missing development rankings: {len(allowed - set(rankings))}")
    qrels = read_dev_qrels(args.qrels, allowed)

    output: dict[str, Any] = {
        "status": "development_only_oracle_analysis",
        "test_partition_labels_read": False,
        "partitions_scored": {name: len(ids) for name, ids in partitions.items()},
        "query_count_with_positive_judgments": {},
        "judged_positive_document_count": {},
        "positive_documents_missing_from_index_or_top100": {},
        "candidate_recall_at_k": {},
        "unique_positive_candidate_recovery": {},
        "per_action_oracle_nDCG_at_10": {},
        "fixed_action_nDCG_at_10": {},
        "oracle_gain_over_best_fixed_action": {},
        "source_sha256": {
            "runs": sha256(args.runs),
            "qrels": sha256(args.qrels),
            "split_manifest": sha256(args.splits),
        },
    }

    for partition, query_ids in partitions.items():
        valid_ids = [qid for qid in sorted(query_ids) if qrels.get(qid)]
        output["query_count_with_positive_judgments"][partition] = len(valid_ids)
        output["judged_positive_document_count"][partition] = sum(
            len(qrels[qid]) for qid in valid_ids
        )
        missing_top100 = 0
        candidate_stats: dict[str, dict[str, float | int]] = {}
        for cutoff in (10, 50, 100):
            for action in ACTIONS:
                hits = 0
                judged = 0
                for qid in valid_ids:
                    relevant = qrels[qid]
                    docs = set(rankings[qid][action][:cutoff])
                    judged += len(relevant)
                    hits += len(docs & relevant)
                candidate_stats[f"{action}@{cutoff}"] = {
                    "recall": hits / judged if judged else 0.0,
                    "relevant_documents_recovered": hits,
                    "relevant_documents": judged,
                }
            hits = judged = 0
            for qid in valid_ids:
                relevant = qrels[qid]
                docs = set().union(*(set(rankings[qid][action][:cutoff]) for action in ACTIONS))
                hits += len(docs & relevant)
                judged += len(relevant)
            candidate_stats[f"union_all_actions@{cutoff}"] = {
                "recall": hits / judged if judged else 0.0,
                "relevant_documents_recovered": hits,
                "relevant_documents": judged,
            }
            hits = judged = 0
            for qid in valid_ids:
                relevant = qrels[qid]
                docs = set().union(*(set(rankings[qid][action][:cutoff]) for action in GENERATOR_ACTIONS))
                hits += len(docs & relevant)
                judged += len(relevant)
            candidate_stats[f"union_bm25_tfidf_minilm@{cutoff}"] = {
                "recall": hits / judged if judged else 0.0,
                "relevant_documents_recovered": hits,
                "relevant_documents": judged,
            }
        for qid in valid_ids:
            union = set().union(*(set(rankings[qid][action][:100]) for action in ACTIONS))
            missing_top100 += int(not (union & qrels[qid]))
        output["candidate_recall_at_k"][partition] = candidate_stats
        output["positive_documents_missing_from_index_or_top100"][partition] = missing_top100

        unique = {action: 0 for action in ACTIONS}
        per_query: dict[str, dict[str, float]] = {}
        fixed = {action: [] for action in ACTIONS}
        oracle = []
        for qid in valid_ids:
            relevant = qrels[qid]
            per_action = {
                action: ndcg(rankings[qid][action], relevant)
                for action in ACTIONS
            }
            per_query[qid] = per_action
            for action in ACTIONS:
                fixed[action].append(per_action[action])
            oracle.append(max(per_action.values()))
            recovered_by = {
                action
                for action in ACTIONS
                if set(rankings[qid][action][:100]) & relevant
            }
            if len(recovered_by) == 1:
                unique[next(iter(recovered_by))] += 1
        fixed_means = {
            action: sum(values) / len(values) if values else 0.0
            for action, values in fixed.items()
        }
        best = max(fixed_means.values(), default=0.0)
        oracle_mean = sum(oracle) / len(oracle) if oracle else 0.0
        output["per_action_oracle_nDCG_at_10"][partition] = oracle_mean
        output["fixed_action_nDCG_at_10"][partition] = fixed_means
        output["oracle_gain_over_best_fixed_action"][partition] = {
            "best_fixed_action": max(fixed_means, key=fixed_means.get) if fixed_means else None,
            "best_fixed_nDCG10": best,
            "querywise_action_oracle_nDCG10": oracle_mean,
            "oracle_headroom": oracle_mean - best,
        }
        output["unique_positive_candidate_recovery"][partition] = unique

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "test_partition_labels_read": False,
        "recall@100": {
            part: output["candidate_recall_at_k"][part]["union_bm25_tfidf_minilm@100"]["recall"]
            for part in partitions
        },
        "oracle_headroom": {
            part: output["oracle_gain_over_best_fixed_action"][part]["oracle_headroom"]
            for part in partitions
        },
    }, indent=2))


if __name__ == "__main__":
    main()
