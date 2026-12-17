"""Leave-one-query-out router and selective-reranking analysis on train rows.

This is exploratory train-partition analysis, never a held-out test estimate.
It uses only measured action quality and latency already in the paired report.
"""
import argparse
import json
import random
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from research_lab.adaptive import (ACTIONS, UtilityRouter, train_utility_model)
from research_lab.evaluation import percentile
from research_lab.schemas import checksum


def mean(rows, key):
    return statistics.mean(float(row[key]) for row in rows)


def ci_difference(base, candidate, seed=42, samples=2000, baseline="bm25"):
    rng = random.Random(seed)
    diffs = [b - a for a, b in zip(base, candidate)]
    means = [statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(samples)]
    means.sort()
    point = statistics.mean(diffs)
    return {f"difference_candidate_minus_{baseline}": point,
            "paired_query_bootstrap_95_ci": [means[int(.025 * samples)], means[min(samples-1, int(.975 * samples))]],
            "unit": "query (same benchmark sampling unit as source report)", "n": len(diffs), "seed": seed}


def evaluate(rows, budgets=(.10, .25, .50, .75, 1.0), seed=42):
    if len(rows) < 5 or any(row.get("split") != "train" for row in rows):
        raise ValueError("Exploratory router analysis requires at least five train rows.")
    oof, temp_root = [], ROOT / ".codex-test" / "adaptive-eval"
    temp_root.mkdir(parents=True, exist_ok=True)
    for index, held in enumerate(rows):
        fit = [row for i, row in enumerate(rows) if i != index]
        checkpoint = temp_root / f"router-fold-{index}.json"
        model = train_utility_model(fit, checkpoint, lambda_cost=.0001)
        router = UtilityRouter(checkpoint)
        _, utilities = router.select(held["features"])
        checkpoint.unlink()
        best_alt = max((action for action in ACTIONS if action != "bm25"), key=lambda action: utilities[action])
        base_uplift = utilities[best_alt] - utilities["bm25"]
        oof.append({**held, "utilities": utilities, "best_alt": best_alt,
                    "predicted_uplift": base_uplift,
                    "rerank_uplift": utilities["hybrid_rerank"] - utilities["hybrid"]})
    outcomes = {action: [row["outcomes"][action] for row in rows] for action in ACTIONS}
    quality = {action: mean(outcomes[action], "quality") for action in ACTIONS}
    cost = {action: mean(outcomes[action], "cost") for action in ACTIONS}
    metric_names = ("mrr@10", "recall@10", "recall@50", "map")
    static = {action: {"mean_ndcg10": quality[action], "mean_latency_ms": cost[action],
                       "p50_latency_ms": percentile([x["cost"] for x in outcomes[action]], .5),
                       "p95_latency_ms": percentile([x["cost"] for x in outcomes[action]], .95),
                       "vs_bm25_paired_95_ci": ci_difference(
                           [x["quality"] for x in outcomes["bm25"]], [x["quality"] for x in outcomes[action]], seed)}
              for action in ACTIONS}
    learned_actions = [row["best_alt"] if row["predicted_uplift"] > 0 else "bm25" for row in oof]
    learned_quality = [row["outcomes"][action]["quality"] for row, action in zip(rows, learned_actions)]
    learned_cost = [row["outcomes"][action]["cost"] for row, action in zip(rows, learned_actions)]
    learned_metrics = {name: statistics.mean(row["outcomes"][action]["metrics"][name]
                                             for row, action in zip(rows, learned_actions))
                       for name in metric_names}
    for action in ACTIONS:
        static[action]["other_metrics"] = {name: statistics.mean(row["metrics"][name] for row in outcomes[action])
                                            for name in metric_names}
    policies = []
    for budget in budgets:
        k = max(1, min(len(rows), round(len(rows) * budget)))
        indices = list(range(len(rows)))
        learned_set = set(i for i in sorted(indices, key=lambda i: (-oof[i]["predicted_uplift"], rows[i]["query_id"]))[:k]
                          if oof[i]["predicted_uplift"] > 0)
        matched_k = len(learned_set)
        margin_set = set(sorted(indices, key=lambda i: (rows[i]["features"].get("bm25_margin", 0), rows[i]["query_id"]))[:matched_k])
        entropy_set = set(sorted(indices, key=lambda i: (-rows[i]["features"].get("bm25_entropy", 0), rows[i]["query_id"]))[:matched_k])
        rerank_set = set(i for i in sorted(indices, key=lambda i: (-oof[i]["rerank_uplift"], rows[i]["query_id"]))[:k]
                         if oof[i]["rerank_uplift"] > 0)
        rng = random.Random(seed + k)
        random_set = set(rng.sample(indices, matched_k))
        learned_assignment = {i: oof[i]["best_alt"] for i in learned_set}
        matched_actions = list(learned_assignment.values())
        rng.shuffle(matched_actions)
        random_assignment = dict(zip(sorted(random_set), matched_actions))
        def route(selected, assigned=None, fixed_action=None):
            assigned = assigned or {}
            actions = [(fixed_action or assigned.get(i) or oof[i]["best_alt"]) if i in selected else "bm25" for i in indices]
            q = [rows[i]["outcomes"][action]["quality"] for i, action in enumerate(actions)]
            c = [rows[i]["outcomes"][action]["cost"] for i, action in enumerate(actions)]
            return {"mean_ndcg10": statistics.mean(q), "mean_latency_ms": statistics.mean(c),
                    "neural_or_upgrade_queries": sum(action != "bm25" for action in actions),
                    "paired_95_ci_vs_bm25": ci_difference([rows[i]["outcomes"]["bm25"]["quality"] for i in indices], q, seed)}
        def rerank(selected):
            actions = ["hybrid_rerank" if i in selected else "hybrid" for i in indices]
            q = [rows[i]["outcomes"][action]["quality"] for i, action in enumerate(actions)]
            c = [rows[i]["outcomes"][action]["cost"] for i, action in enumerate(actions)]
            return {"mean_ndcg10": statistics.mean(q), "mean_latency_ms": statistics.mean(c),
                       "cross_encoder_queries": len(selected),
                       "paired_95_ci_vs_hybrid": ci_difference([rows[i]["outcomes"]["hybrid"]["quality"] for i in indices], q, seed, baseline="hybrid")}
        rerank_k = len(rerank_set)
        random_rerank = set(random.Random(seed + k + 1).sample(indices, rerank_k))
        margin_rerank = set(sorted(indices, key=lambda i: (rows[i]["features"].get("bm25_margin", 0), rows[i]["query_id"]))[:rerank_k])
        entropy_rerank = set(sorted(indices, key=lambda i: (-rows[i]["features"].get("bm25_entropy", 0), rows[i]["query_id"]))[:rerank_k])
        policies.append({"requested_budget": budget, "budget_query_cap": k, "selected_queries": matched_k,
                         "adaptive_routing": route(learned_set, learned_assignment),
                         "random_matched_queries_and_actions": route(random_set, random_assignment),
                         "bm25_margin_heuristic": route(margin_set, fixed_action="hybrid"),
                         "entropy_heuristic": route(entropy_set, fixed_action="hybrid"),
                         "selective_reranking": rerank(rerank_set),
                         "random_matched_reranking": rerank(random_rerank),
                         "margin_reranking": rerank(margin_rerank),
                         "entropy_reranking": rerank(entropy_rerank)})
    return {"schema_version": 1, "evaluation_unit": "paired SciFact training-partition queries",
            "query_count": len(rows), "method": "leave-one-query-out utility regression; model fit excludes each scored query",
            "lambda_cost": .0001, "cost_unit": "milliseconds per query from historical warm CPU comparison",
            "static_baselines": static,
            "learned_leave_one_out": {"mean_ndcg10": statistics.mean(learned_quality),
                                      "other_metrics": learned_metrics,
                                      "mean_latency_ms": statistics.mean(learned_cost),
                                      "action_distribution": {action: learned_actions.count(action) for action in ACTIONS},
                                      "paired_95_ci_vs_bm25": ci_difference([x["quality"] for x in outcomes["bm25"]], learned_quality, seed)},
            "budget_sweep": policies,
            "limitations": ["30 selected training queries; this is development analysis, not held-out performance.",
                            "Query-level bootstrap intervals do not establish paper-level generalization.",
                            "Historical action latency is measured at a different time from routing and may be noisy.",
                            "Cross-encoder outcomes are cached offline results; live serving latency must be remeasured.",
                            "No three-seed or external validation estimate is available."],
            "source_rows_checksum": checksum(rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))
    result = evaluate(source["rows"] if isinstance(source, dict) else source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "queries": result["query_count"],
                      "checksum": checksum(result)}, indent=2))
