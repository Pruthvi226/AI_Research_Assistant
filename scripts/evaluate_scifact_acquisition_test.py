"""One-pass held-out evaluation for a frozen SciFact acquisition policy."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np


ACTIONS = ("bm25", "tfidf", "rrf", "bm25_tfidf_rerank100")
QUALITY = "ndcg@10"


def load_rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def features(row, key, columns):
    return np.asarray([[float(row[key].get(col, 0.0)) for col in columns]])


def group_bootstrap(rows, differences, replicates=10_000, seed=42):
    grouped = defaultdict(float)
    counts = defaultdict(int)
    for row, difference in zip(rows, differences):
        group = row["group_id"]
        grouped[group] += float(difference)
        counts[group] += 1
    groups = sorted(grouped)
    sums = np.asarray([grouped[group] for group in groups], dtype=float)
    sizes = np.asarray([counts[group] for group in groups], dtype=float)
    observed = float(sums.sum() / sizes.sum())
    rng = np.random.default_rng(seed)
    estimates = np.empty(replicates, dtype=float)
    p_extreme = 0
    for index in range(replicates):
        sampled = rng.integers(0, len(groups), size=len(groups))
        estimate = sums[sampled].sum() / sizes[sampled].sum()
        estimates[index] = estimate
        signs = rng.choice((-1.0, 1.0), size=len(groups))
        permuted = float((sums * signs).sum() / sizes.sum())
        p_extreme += abs(permuted) >= abs(observed)
    low, high = np.quantile(estimates, [.025, .975])
    return {"mean_difference": observed, "ci95_cluster_bootstrap": [float(low), float(high)],
            "paired_cluster_randomization_p_two_sided": (p_extreme + 1) / (replicates + 1),
            "bootstrap_replicates": replicates, "group_count": len(groups),
            "query_count": len(rows)}


def holm(p_values):
    ordered = sorted(p_values, key=lambda key: p_values[key])
    adjusted, running = {}, 0.0
    count = len(ordered)
    for rank, key in enumerate(ordered):
        value = min(1.0, (count - rank) * p_values[key])
        running = max(running, value)
        adjusted[key] = running
    return adjusted


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--test-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = load_rows(args.input)
    model = joblib.load(args.model)
    manifest = json.loads(args.test_manifest.read_text(encoding="utf-8"))
    if len(rows) != manifest["test_query_count"]:
        raise ValueError("Test qrels manifest and measured query outcomes have different counts.")
    if {row["query_id"] for row in rows} != set(manifest["splits"]["test"]["query_ids"]):
        raise ValueError("Held-out query IDs do not match the frozen test manifest.")

    policies = {}
    per_query = []
    for row in rows:
        costs = {action: float(row["costs_ms"][action] + row["stage0_feature_cost_ms"]) for action in ACTIONS}
        results = {action: float(row["metrics"][action][QUALITY]) for action in ACTIONS}
        x0 = features(row, "features_stage0", model["direct_features"])
        direct_predictions = {action: float(model["direct_models"][action].predict(x0)[0]) for action in ACTIONS}
        direct_action = max(ACTIONS, key=lambda action: direct_predictions[action] -
                            model["primary_direct_lambda"] * model["direct_mean_costs_ms"][action] / model["direct_cost_scale_ms"])
        marginal_x = features(row, "features_after_bm25", model["marginal_features"])
        gain_predictions = {action: float(model["marginal_models"][action].predict(marginal_x)[0])
                            for action in ("rrf", "bm25_tfidf_rerank100")}
        beta = float(model["beta"])
        calibration = model["calibration"]
        candidates = [("bm25", results["bm25"], costs["bm25"]),
                      ("rrf", results["rrf"], costs["rrf"]),
                      ("bm25_tfidf_rerank100", results["bm25_tfidf_rerank100"], costs["bm25_tfidf_rerank100"])]
        marginal_scores = [0.0]
        marginal_actions = ["stop"]
        for action in ("rrf", "bm25_tfidf_rerank100"):
            marginal_scores.append(gain_predictions[action] - beta * calibration[action]["absolute_residual_q90"])
            marginal_actions.append(action)
        selected_marginal = marginal_actions[int(np.argmax(marginal_scores))]
        marginal_action = "bm25" if selected_marginal == "stop" else selected_marginal
        item = {"query_id": row["query_id"], "group_id": row["group_id"],
                "actions": {action: {"ndcg@10": results[action], "latency_ms": costs[action],
                                     "recall@10": float(row["metrics"][action]["recall@10"]),
                                     "mrr@10": float(row["metrics"][action]["mrr@10"]),
                                     "map@100": float(row["metrics"][action]["map@100"])} for action in ACTIONS},
                "direct_predictions": direct_predictions, "direct_selected_action": direct_action,
                "marginal_gain_predictions": gain_predictions, "marginal_scores": dict(zip(marginal_actions, marginal_scores)),
                "marginal_selected_action": marginal_action,
                "direct_primary_ndcg@10": results[direct_action], "direct_primary_latency_ms": costs[direct_action],
                "marginal_ndcg@10": results[marginal_action], "marginal_latency_ms": costs[marginal_action]}
        per_query.append(item)

    policies = {f"always_{action}": {"quality": float(np.mean([p["actions"][action][QUALITY] for p in per_query])),
                                      "recall@10": float(np.mean([p["actions"][action]["recall@10"] for p in per_query])),
                                      "mrr@10": float(np.mean([p["actions"][action]["mrr@10"] for p in per_query])),
                                      "map@100": float(np.mean([p["actions"][action]["map@100"] for p in per_query])),
                                      "latency_ms": float(np.mean([p["actions"][action]["latency_ms"] for p in per_query]))}
                for action in ACTIONS}
    policies["direct_utility_50pct_budget"] = {
        "quality": float(np.mean([p["direct_primary_ndcg@10"] for p in per_query])),
        "latency_ms": float(np.mean([p["direct_primary_latency_ms"] for p in per_query])),
        "validation_lambda": model["primary_direct_lambda"],
        "validation_target_budget_ms": model["validation_budget_results"]["50%"]["budget_ms_per_query"],
    }
    policies["marginal_uncertainty"] = {
        "quality": float(np.mean([p["marginal_ndcg@10"] for p in per_query])),
        "latency_ms": float(np.mean([p["marginal_latency_ms"] for p in per_query])),
        "beta": beta, "lambda": model["lambda"],
    }
    baselines = {"direct_vs_bm25": ["direct_utility_50pct_budget", "always_bm25"],
                 "marginal_vs_direct": ["marginal_uncertainty", "direct_utility_50pct_budget"]}

    # Random control retains validation-selected action frequencies (rounded
    # to test N) and is matched to the direct router's observed test latency.
    validation_counts = model["validation_budget_results"]["50%"]["direct_utility"]["action_counts"]
    n = len(per_query)
    total = sum(validation_counts.values())
    desired = {a: int(math.floor(n * validation_counts[a] / total)) for a in ACTIONS}
    for action in sorted(ACTIONS, key=lambda a: -(n * validation_counts[a] / total - desired[a]))[:n - sum(desired.values())]:
        desired[action] += 1
    action_bag = [a for a in ACTIONS for _ in range(desired[a])]
    cost_matrix = np.asarray([[p["actions"][a]["latency_ms"] for a in ACTIONS] for p in per_query])
    quality_matrix = np.asarray([[p["actions"][a][QUALITY] for a in ACTIONS] for p in per_query])
    action_idx = {a: i for i, a in enumerate(ACTIONS)}
    target_cost = policies["direct_utility_50pct_budget"]["latency_ms"]
    random_qualities, random_costs = [], []
    random_query_quality_sum = np.zeros(n, dtype=float)
    random_query_cost_sum = np.zeros(n, dtype=float)
    for seed in range(100):
        rng = np.random.default_rng(seed)
        best = None
        for _ in range(1000):
            order = rng.permutation(n)
            assigned = np.empty(n, dtype=int)
            assigned[order] = [action_idx[a] for a in rng.permutation(action_bag)]
            actual_cost = float(np.mean(cost_matrix[np.arange(n), assigned]))
            distance = abs(actual_cost - target_cost)
            if best is None or distance < best[0]:
                actual_quality = float(np.mean(quality_matrix[np.arange(n), assigned]))
                best = (distance, actual_quality, actual_cost, assigned.copy())
        random_qualities.append(best[1])
        random_costs.append(best[2])
        random_query_quality_sum += quality_matrix[np.arange(n), best[3]]
        random_query_cost_sum += cost_matrix[np.arange(n), best[3]]
    policies["random_action_frequency_matched"] = {"quality": float(np.mean(random_qualities)),
                                                    "latency_ms": float(np.mean(random_costs)),
                                                    "seeds": 100, "action_counts": desired}

    metric_diffs = {}
    for name, (left, right) in baselines.items():
        if name == "direct_vs_random":
            # The random control is randomized over actions at fixed frequency;
            # query-level action outcomes are summarized over 100 assignments.
            continue
        if left == "direct_utility_50pct_budget":
            left_values = [p["direct_primary_ndcg@10"] for p in per_query]
        else:
            left_values = [p["marginal_ndcg@10"] for p in per_query]
        if right == "always_bm25":
            right_values = [p["actions"]["bm25"][QUALITY] for p in per_query]
        else:
            right_values = [p["direct_primary_ndcg@10"] for p in per_query]
        difference = np.asarray(left_values) - np.asarray(right_values)
        metric_diffs[name] = group_bootstrap(rows, difference)

    direct_query_quality = np.asarray([p["direct_primary_ndcg@10"] for p in per_query])
    random_query_quality = random_query_quality_sum / 100.0
    random_grouped = group_bootstrap(rows, direct_query_quality - random_query_quality)
    random_grouped["note"] = "random-policy query utility averaged over 100 seeded assignments with validation-selected action frequencies"
    metric_diffs["direct_vs_random_control"] = random_grouped
    direct_latency = np.asarray([p["direct_primary_latency_ms"] for p in per_query])
    bm25_latency = np.asarray([p["actions"]["bm25"]["latency_ms"] for p in per_query])
    random_query_latency = random_query_cost_sum / 100.0
    cost_diffs = {
        "direct_vs_bm25": group_bootstrap(rows, direct_latency - bm25_latency),
        "direct_vs_random_control": group_bootstrap(rows, direct_latency - random_query_latency),
    }
    p_values = {key: value["paired_cluster_randomization_p_two_sided"] for key, value in metric_diffs.items()}
    adjusted = holm(p_values)
    for key, value in metric_diffs.items():
        value["holm_adjusted_p"] = adjusted[key]
    result = {
        "schema_version": 1, "status": "one_pass_held_out_test",
        "dataset": "BEIR SciFact official test", "test_qrels_sha256": manifest["test_qrels_sha256"],
        "query_count": len(rows), "independent_group_count": len({r["group_id"] for r in rows}),
        "primary_metric": QUALITY, "noninferiority_margin": .01,
        "policies": policies, "paired_group_statistics": metric_diffs,
        "paired_cost_statistics": cost_diffs,
        "per_query_predictions": per_query,
        "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "model_sha256": hashlib.sha256(args.model.read_bytes()).hexdigest(),
        "claims": {"direct_policy_noninferior_to_bm25": bool(metric_diffs["direct_vs_bm25"]["ci95_cluster_bootstrap"][0] > -.01 and policies["direct_utility_50pct_budget"]["latency_ms"] < policies["always_bm25"]["latency_ms"]),
                   "direct_policy_superior_to_matched_random": bool(metric_diffs["direct_vs_random_control"]["ci95_cluster_bootstrap"][0] > 0),
                   "note": "Confirmatory comparisons use paired group bootstrap and group-level randomization tests."},
        "limitations": ["One scientific retrieval dataset.", "Unjudged documents are not verified negatives.",
                        "CPU wall time is machine-specific.", "No dense or cross-encoder full-test action was run.",
                        "Group bootstrap assumes independent paper-connected groups."],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "query_count": len(rows), "groups": result["independent_group_count"],
                      "policies": policies, "primary_statistics": metric_diffs}, indent=2))


if __name__ == "__main__":
    main()
