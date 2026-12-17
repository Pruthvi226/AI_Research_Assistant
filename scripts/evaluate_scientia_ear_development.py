"""Evaluate frozen EAR development checkpoints and the fixed base fusion.

This evaluator reads only validation qrels and never opens calibration/test
labels. Validation was previously used for selection, so results are
development diagnostics rather than confirmatory evidence.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from scripts import train_scientia_ear_cupy as ear


def per_query_ndcg(scored, qids, qrels):
    values = {}
    for qid in qids:
        relevant = qrels.get(qid, set())
        if not relevant:
            continue
        ranked = [docid for docid, _ in scored[qid]]
        dcg = sum(1.0 / np.log2(i + 2.0) for i, docid in enumerate(ranked[:10]) if docid in relevant)
        ideal = sum(1.0 / np.log2(i + 2.0) for i in range(min(len(relevant), 10)))
        values[qid] = float(dcg / ideal) if ideal else 0.0
    return values


def paired_group_bootstrap(left, right, qids, group_map, seed=42, samples=10_000):
    groups = sorted({group_map[qid] for qid in qids if qid in left and qid in right})
    members = [[qid for qid in qids if group_map[qid] == group and qid in left and qid in right]
               for group in groups]
    group_deltas = np.asarray([
        np.mean([left[q] - right[q] for q in group_members])
        for group_members in members
    ], dtype=np.float64)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(groups), size=(samples, len(groups)))
    estimates = group_deltas[picks].mean(axis=1)
    return {"groups": len(groups), "delta_mean": float(group_deltas.mean()),
            "group_bootstrap_ci95": [float(x) for x in np.quantile(estimates, [0.025, 0.975])],
            "replicates": samples, "seed": seed}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--qrels", type=Path, required=True)
    p.add_argument("--splits", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--queries", type=Path, required=True)
    p.add_argument("--checkpoint-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    import cupy as cp

    manifest = json.loads(args.splits.read_text(encoding="utf-8"))
    val_qids = sorted(set(manifest["splits"]["validation"]["query_ids"]))
    val_set = set(val_qids)
    rankings = ear.load_rankings(args.runs, val_set, {qid: "validation" for qid in val_qids})
    qrels = ear.load_qrels_development(args.qrels, val_set)
    queries = ear.load_jsonl_text(args.queries, val_set)
    corpus = ear.load_jsonl_text(args.corpus)
    idf = ear.make_idf(corpus)
    doc_features = {}
    for docid, item in corpus.items():
        title = str(item.get("title", ""))
        body = str(item.get("text", item.get("contents", "")))
        doc_features[docid] = (
            set(ear.tokens(f"{title} {body}")),
            set(ear.tokens(title)),
            set(ear.NUMERIC_RE.findall(f"{title} {body}")),
        )
    features = {}
    for qid in val_qids:
        qtext = str(queries[qid].get("text", queries[qid].get("query", "")))
        qterms, qnumbers = set(ear.tokens(qtext)), set(ear.NUMERIC_RE.findall(qtext))
        rank_map = ear.build_rank_map(rankings[qid])
        features[qid] = {
            docid: ear.feature_vector(
                docid, rank_map, qterms, qnumbers,
                doc_features.get(docid, (set(), set(), set())), idf,
            )
            for docid in ear.candidate_set(rankings[qid])
        }

    report = {
        "status": "validation_development_metrics_only",
        "test_partition_labels_read": False,
        "calibration_partition_labels_read": False,
        "validation_previously_observed_for_policy_selection": True,
        "validation_metrics_are_not_confirmatory": True,
        "queries": len(val_qids),
        "query_groups": len({manifest["query_group_id"][qid] for qid in val_qids}),
        "candidate_count_mean": float(np.mean([len(v) for v in features.values()])),
        "candidate_generator_actions": list(ear.GENERATORS),
        "fixed_action_reference": "tfidf_cosine",
        "checkpoints": [],
    }
    # Compare the lexical/dense base on the identical three-retriever union.
    base_scores = {
        qid: sorted(
            [(docid, float(vector[4])) for docid, vector in features[qid].items()],
            key=lambda item: (-item[1], item[0]),
        )
        for qid in val_qids
    }
    report["base_fusion"] = ear.metric_report(base_scores, val_qids, qrels, rankings)
    report["fixed_action_validation"] = ear.metric_report(
        {qid: [(docid, 0.0) for docid in rankings[qid]["tfidf_cosine"]] for qid in val_qids},
        val_qids, qrels, rankings,
    )
    tfidf_scores = {qid: [(docid, 0.0) for docid in rankings[qid]["tfidf_cosine"]]
                    for qid in val_qids}
    query_scores = {
        "base_fusion": per_query_ndcg(base_scores, val_qids, qrels),
        "tfidf_cosine": per_query_ndcg(tfidf_scores, val_qids, qrels),
    }
    model_query_scores = defaultdict(list)

    run_results = defaultdict(list)
    for checkpoint in sorted(args.checkpoint_dir.glob("scientia-ear-arguana-*.npz")):
        start = time.perf_counter()
        data = np.load(checkpoint)
        residual = "residual" in checkpoint.name
        seed_text = checkpoint.stem.rsplit("seed", 1)[-1]
        model = ear.CuPyRankNet(cp, len(ear.FEATURE_NAMES), int(seed_text), residual, gamma=1.0)
        for key in model.params:
            model.params[key] = cp.asarray(data[key])
        mean, std = cp.asarray(data["feature_mean"]), cp.asarray(data["feature_std"])
        scores = ear.score_all(cp, model, mean, std, features, rankings)
        metrics = ear.metric_report(scores, val_qids, qrels, rankings)
        name = "residual" if residual else "direct_learned_fusion"
        model_query_scores[name].append(per_query_ndcg(scores, val_qids, qrels))
        cp.cuda.get_current_stream().synchronize()
        elapsed = time.perf_counter() - start
        item = {"checkpoint": checkpoint.name, "seed": int(seed_text), "mode": name,
                "metrics": metrics, "validation_rescoring_wall_seconds": elapsed,
                "mean_rescoring_ms_per_query": elapsed * 1000.0 / len(val_qids)}
        report["checkpoints"].append(item)
        run_results[name].append(metrics)
    report["seed_summary"] = {}
    for mode, rows in run_results.items():
        report["seed_summary"][mode] = {
            key: {"mean": float(np.mean([x[key] for x in rows])),
                  "sd": float(np.std([x[key] for x in rows], ddof=1)) if len(rows) > 1 else 0.0}
            for key in ("candidate_pool_nDCG10", "candidate_pool_recall10", "candidate_pool_recall50")
        }
    averaged_query_scores = {}
    for mode, runs in model_query_scores.items():
        qids_with_metrics = [qid for qid in val_qids if all(qid in row for row in runs)]
        averaged_query_scores[mode] = {
            qid: float(np.mean([row[qid] for row in runs])) for qid in qids_with_metrics
        }
    group_map = manifest["query_group_id"]
    report["paired_group_bootstrap_validation_only"] = {
        "base_fusion_vs_tfidf": paired_group_bootstrap(
            query_scores["base_fusion"], query_scores["tfidf_cosine"], val_qids, group_map),
        "three_seed_mean_residual_vs_base_fusion": paired_group_bootstrap(
            averaged_query_scores["residual"], query_scores["base_fusion"], val_qids, group_map),
        "three_seed_mean_direct_vs_base_fusion": paired_group_bootstrap(
            averaged_query_scores["direct_learned_fusion"], query_scores["base_fusion"], val_qids, group_map),
        "interpretation": "development-only intervals on previously observed validation queries; not confirmatory and not used on test",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "base_fusion": report["base_fusion"]["candidate_pool_nDCG10"],
                      "fixed_tfidf": report["fixed_action_validation"]["fixed_tfidf_cosine_nDCG10"],
                      "seed_summary": report["seed_summary"]}, indent=2))


if __name__ == "__main__":
    main()
