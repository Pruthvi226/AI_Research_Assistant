"""Select routes on grouped train/validation/calibration, then score test once."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_qrels(path):
    out = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            out.setdefault(row["query-id"], {})[row["corpus-id"]] = float(row["score"])
    return out


def outcome(ranking, judgments):
    relevant = {doc: grade for doc, grade in judgments.items() if grade > 0}
    gains = [2 ** relevant[doc] - 1 if doc in relevant else 0 for doc in ranking]
    dcg = sum(gain / np.log2(i + 2) for i, gain in enumerate(gains[:10]))
    ideal = sorted((2 ** grade - 1 for grade in relevant.values()), reverse=True)[:10]
    idcg = sum(gain / np.log2(i + 2) for i, gain in enumerate(ideal))
    first = next((i for i, doc in enumerate(ranking[:10], 1) if doc in relevant), None)
    found = 0; prec = []
    for i, doc in enumerate(ranking[:100], 1):
        if doc in relevant:
            found += 1; prec.append(found / i)
    return {"ndcg@10": float(dcg / idcg if idcg else 0),
            "recall@10": float(len(set(ranking[:10]) & set(relevant)) / max(len(relevant), 1)),
            "mrr@10": float(1 / first if first else 0),
            "map@100": float(sum(prec) / max(len(relevant), 1))}


def features(text):
    toks = text.split()
    words = [t.strip(".,:;!?()[]{}\"'") for t in toks]
    return [len(text), len(toks), len(set(t.casefold() for t in words if t)),
            sum(t.isupper() and len(t) > 1 for t in words) / max(len(words), 1),
            sum(any(c.isdigit() for c in t) for t in words) / max(len(words), 1)]


def action_stats(actions, qids, rankings, qrels, costs):
    result = {}
    for action in actions:
        rows = [outcome(rankings[qid][action], qrels.get(qid, {})) for qid in qids]
        lat = [costs[qid][action] for qid in qids]
        result[action] = {"quality": {key: float(np.mean([row[key] for row in rows])) for key in rows[0]},
                          "mean_latency_ms": float(np.mean(lat)),
                          "latency_p50_ms": float(np.percentile(lat, 50)),
                          "latency_p95_ms": float(np.percentile(lat, 95)),
                          "latency_p99_ms": float(np.percentile(lat, 99))}
    return result


def fit_models(actions, train_ids, rows, qrels, query_text):
    x = np.asarray([features(query_text[q]) for q in train_ids], dtype=float)
    quality_models, cost_models = {}, {}
    for action in actions:
        yq = np.asarray([outcome(rows[q]["rankings"][action], qrels.get(q, {}))["ndcg@10"] for q in train_ids])
        yc = np.asarray([np.mean(rows[q]["latency_ms"][action]) for q in train_ids])
        quality_models[action] = Ridge(alpha=10).fit(x, yq)
        cost_models[action] = Ridge(alpha=10).fit(x, yc)
    return quality_models, cost_models


def predict(actions, models, ids, query_text):
    x = np.asarray([features(query_text[q]) for q in ids], dtype=float)
    return {action: models[action].predict(x) for action in actions}


def make_quality_route(actions, ids, pred_q, actual_q, costs, epsilon):
    predicted_best = np.maximum.reduce([pred_q[a] for a in actions])
    predicted_loss = {a: predicted_best - pred_q[a] for a in actions}
    candidates = []
    for threshold in np.unique(np.r_[0, np.linspace(0, .30, 301), .30]):
        route = []
        for i, qid in enumerate(ids):
            eligible = [a for a in actions if predicted_loss[a][i] <= threshold]
            route.append(min(eligible or actions, key=lambda a: (costs[qid][a], a)))
        loss = np.asarray([actual_q[qid]["reference"] - actual_q[qid][route[i]] for i, qid in enumerate(ids)])
        mean_loss = float(loss.mean())
        mean_cost = float(np.mean([costs[qid][route[i]] for i, qid in enumerate(ids)]))
        if mean_loss <= epsilon:
            candidates.append((mean_cost, mean_loss, float(threshold), route))
    if not candidates:
        return None
    return min(candidates, key=lambda x: (x[0], x[1]))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=("select", "test"), required=True)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--qrels", type=Path, required=True)
    p.add_argument("--splits", type=Path, required=True)
    p.add_argument("--queries", type=Path, required=True)
    p.add_argument("--policy", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--seed", type=int, default=719)
    args = p.parse_args()
    qrels = read_qrels(args.qrels)
    manifest = json.loads(args.splits.read_text(encoding="utf-8"))
    split_ids = {part: block["query_ids"] for part, block in manifest["splits"].items()}
    q2split = {qid: part for part, ids in split_ids.items() for qid in ids}
    with args.queries.open(encoding="utf-8") as stream:
        query_text = {str(row["_id"]): str(row.get("text", row.get("title", "")))
                      for row in (json.loads(line) for line in stream if line.strip())}
    with gzip.open(args.runs, "rt", encoding="utf-8") as stream:
        run_rows = {row["query_id"]: row for row in map(json.loads, stream)}
    if set(q2split) != set(run_rows) or set(qrels) != set(run_rows):
        raise ValueError("query IDs in splits, run archive, and qrels must match")
    actions = list(next(iter(run_rows.values()))["rankings"])
    rankings = {qid: row["rankings"] for qid, row in run_rows.items()}
    costs = {qid: {a: float(np.mean(row["latency_ms"][a])) for a in actions}
             for qid, row in run_rows.items()}
    metric_ids = (set(split_ids["train"]) | set(split_ids["validation"]) | set(split_ids["calibration"])
                  if args.phase == "select" else set(split_ids["test"]))
    actual = {qid: {a: outcome(rankings[qid][a], qrels[qid]) for a in actions}
              for qid in metric_ids}
    if args.phase == "select":
        train_ids, val_ids, cal_ids = (split_ids[key] for key in ("train", "validation", "calibration"))
        fixed_val = action_stats(actions, val_ids, rankings, qrels, costs)
        reference = max(actions, key=lambda a: (fixed_val[a]["quality"]["ndcg@10"], -fixed_val[a]["mean_latency_ms"]))
        actual_quality = {qid: {**{a: actual[qid][a]["ndcg@10"] for a in actions},
                                "reference": actual[qid][reference]["ndcg@10"]} for qid in val_ids}
        qmodels, cmodels = fit_models(actions, train_ids, run_rows, qrels, query_text)
        predq = predict(actions, qmodels, val_ids, query_text)
        selected = make_quality_route(actions, val_ids, predq, actual_quality, costs, .01)
        if selected is None:
            utility = {"route": [reference] * len(val_ids), "threshold": None,
                       "validation_loss": 0.0, "validation_mean_cost_ms": fixed_val[reference]["mean_latency_ms"]}
        else:
            c, loss, threshold, route = selected
            utility = {"route": route, "threshold": threshold, "validation_loss": loss,
                       "validation_mean_cost_ms": c}
        # Calibrate selected-route loss residuals on the disjoint calibration partition.
        predc = predict(actions, qmodels, cal_ids, query_text)
        c_ref = np.maximum.reduce([predc[a] for a in actions])
        pred_loss, resid = [], []
        threshold = utility["threshold"]
        for i, qid in enumerate(cal_ids):
            if threshold is None:
                chosen = reference
            else:
                elig = [a for a in actions if c_ref[i] - predc[a][i] <= threshold]
                chosen = min(elig or actions, key=lambda a: (costs[qid][a], a))
            pl = float(c_ref[i] - predc[chosen][i])
            al = float(actual[qid][reference]["ndcg@10"] - actual[qid][chosen]["ndcg@10"])
            pred_loss.append(pl); resid.append(al - pl)
        residual_q95 = float(np.quantile(resid, .95))
        bound = float(np.mean(pred_loss) + max(0, residual_q95))
        utility["calibration_mean_predicted_loss"] = float(np.mean(pred_loss))
        utility["calibration_residual_q95"] = residual_q95
        utility["calibration_empirical_upper_loss"] = bound
        utility["fallback_triggered"] = bound > .01
        if utility["fallback_triggered"]:
            utility["route"] = [reference] * len(val_ids)
        # Query-complexity threshold and CE marginal-gain threshold are selected on validation.
        complexities = {qid: features(query_text[qid])[0] for qid in val_ids}
        simple_routes = []
        ce = "msmarco_crossencoder_top100"
        bm = "okapi_bm25"
        for t in sorted(set(complexities.values())):
            route = [ce if complexities[q] >= t else bm for q in val_ids]
            loss = np.mean([actual[q][reference]["ndcg@10"] - actual[q][route[i]]["ndcg@10"] for i, q in enumerate(val_ids)])
            cost = np.mean([costs[q][route[i]] for i, q in enumerate(val_ids)])
            if loss <= .01: simple_routes.append((cost, float(loss), float(t), route))
        complexity = min(simple_routes, key=lambda x: x[0]) if simple_routes else None
        marginal_routes = []
        ce_gain = [predq[ce][i] - predq[bm][i] for i in range(len(val_ids))]
        for t in np.unique(np.r_[-1, np.linspace(-.20, .30, 301), 1]):
            route = [ce if gain > t else bm for gain in ce_gain]
            loss = np.mean([actual[q][reference]["ndcg@10"] - actual[q][route[i]]["ndcg@10"] for i, q in enumerate(val_ids)])
            cost = np.mean([costs[q][route[i]] for i, q in enumerate(val_ids)])
            if loss <= .01: marginal_routes.append((cost, float(loss), float(t), route))
        marginal = min(marginal_routes, key=lambda x: x[0]) if marginal_routes else None
        # Persist only thresholds and policies; no test outcomes enter this file.
        cost_predictors = {}
        train_cost_means = {}
        for action in actions:
            observed_train = np.asarray([costs[q][action] for q in train_ids])
            observed_val = np.asarray([costs[q][action] for q in val_ids])
            predicted_val = cmodels[action].predict(np.asarray([features(query_text[q]) for q in val_ids]))
            train_cost_means[action] = float(observed_train.mean())
            cost_predictors[action] = {
                "ridge_validation_mae_ms": float(np.mean(np.abs(predicted_val - observed_val))),
                "ridge_validation_rmse_ms": float(np.sqrt(np.mean((predicted_val - observed_val) ** 2))),
                "train_mean_baseline_validation_mae_ms": float(np.mean(np.abs(observed_val - observed_train.mean()))),
                "train_mean_baseline_validation_rmse_ms": float(np.sqrt(np.mean((observed_val - observed_train.mean()) ** 2)))}
        policy = {"status": "frozen_before_test_metrics", "split_manifest_sha256": sha(args.splits),
                  "runs_sha256": sha(args.runs), "qrels_sha256": sha(args.qrels), "query_catalog_sha256": sha(args.queries),
                  "epsilon_ndcg10": .01, "reference_action": reference, "validation_fixed_actions": fixed_val,
                  "utility_regression": {k: v for k, v in utility.items() if k != "route"},
                  "quality_models": {a: {"coef": qmodels[a].coef_.tolist(), "intercept": float(qmodels[a].intercept_)} for a in actions},
                  "cost_models": {a: {"coef": cmodels[a].coef_.tolist(), "intercept": float(cmodels[a].intercept_)} for a in actions},
                  "validation_route": dict(zip(val_ids, utility["route"])),
                  "complexity_threshold": None if complexity is None else {"characters": complexity[2], "loss": complexity[1], "cost_ms": complexity[0]},
                  "marginal_gain_threshold": None if marginal is None else {"predicted_ce_gain": marginal[2], "loss": marginal[1], "cost_ms": marginal[0]},
                  "cost_predictors": cost_predictors, "train_mean_cost_ms": train_cost_means,
                  "action_set": actions, "test_metrics_read": False}
        args.policy.parent.mkdir(parents=True, exist_ok=True)
        args.policy.write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in policy.items() if k not in ("validation_route",)}, indent=2))
        return

    # The test path requires the explicit, previously frozen policy manifest.
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    if (policy.get("status") != "frozen_before_test_metrics" or policy["runs_sha256"] != sha(args.runs)
            or policy["qrels_sha256"] != sha(args.qrels) or policy["split_manifest_sha256"] != sha(args.splits)):
        raise ValueError("policy is not frozen against this run archive")
    reference = policy["reference_action"]
    test_ids = split_ids["test"]
    router_started = time.perf_counter()
    x_test = np.asarray([features(query_text[q]) for q in test_ids], dtype=float)
    predicted_quality = {a: x_test @ np.asarray(policy["quality_models"][a]["coef"]) + policy["quality_models"][a]["intercept"] for a in actions}
    predicted_cost = {a: x_test @ np.asarray(policy["cost_models"][a]["coef"]) + policy["cost_models"][a]["intercept"] for a in actions}
    predicted_best = np.maximum.reduce([predicted_quality[a] for a in actions])
    if policy["utility_regression"].get("fallback_triggered"):
        selected_route = {qid: reference for qid in test_ids}
    else:
        threshold = policy["utility_regression"]["threshold"]
        selected_route = {}
        for i, qid in enumerate(test_ids):
            eligible = [a for a in actions if predicted_best[i] - predicted_quality[a][i] <= threshold]
            selected_route[qid] = min(eligible or actions, key=lambda a: (predicted_cost[a][i], a))
    router_elapsed_ms = (time.perf_counter() - router_started) * 1000
    bm_action, ce_action = "okapi_bm25", "msmarco_crossencoder_top100"
    complexity_route = {q: (ce_action if policy["complexity_threshold"] and
                            features(query_text[q])[0] >= policy["complexity_threshold"]["characters"]
                            else bm_action) for q in test_ids}
    marginal_cutoff = policy["marginal_gain_threshold"]
    marginal_route = {}
    for i, qid in enumerate(test_ids):
        if marginal_cutoff is None:
            marginal_route[qid] = bm_action
        else:
            gain = predicted_quality[ce_action][i] - predicted_quality[bm_action][i]
            marginal_route[qid] = ce_action if gain > marginal_cutoff["predicted_ce_gain"] else bm_action
    test_stats = action_stats(actions, test_ids, rankings, qrels, costs)
    reference_values = np.asarray([actual[q][reference]["ndcg@10"] for q in test_ids])
    rng = np.random.default_rng(args.seed)
    groups = {qid: manifest["query_group_id"][qid] for qid in test_ids}
    unique_groups = sorted(set(groups.values()))
    comparisons = {}
    for action in actions:
        diff = np.asarray([actual[q][action]["ndcg@10"] - actual[q][reference]["ndcg@10"] for q in test_ids])
        boot = []
        by_group = {g: [i for i, q in enumerate(test_ids) if groups[q] == g] for g in unique_groups}
        for _ in range(10000):
            sampled = rng.choice(unique_groups, size=len(unique_groups), replace=True)
            ix = [i for g in sampled for i in by_group[g]]
            boot.append(float(diff[ix].mean()))
        comparisons[action] = {"delta_ndcg10_vs_reference": float(diff.mean()),
                               "group_bootstrap_ci95": [float(np.quantile(boot, .025)), float(np.quantile(boot, .975))]}
    selected_quality = [actual[q][selected_route[q]]["ndcg@10"] for q in test_ids]
    selected_costs = [costs[q][selected_route[q]] for q in test_ids]
    selected_loss = [actual[q][reference]["ndcg@10"] - actual[q][selected_route[q]]["ndcg@10"] for q in test_ids]
    route_counts = {a: sum(selected_route[q] == a for q in test_ids) for a in actions}
    # Frequency-matched random policies; accept only assignments with measured mean cost within 1% of selected route.
    target_mean_cost = float(np.mean(selected_costs))
    bag = [a for a, count in route_counts.items() for _ in range(count)]
    random_policies = []
    for _ in range(10000):
        perm = rng.permutation(bag)
        rand_cost = float(np.mean([costs[q][perm[i]] for i, q in enumerate(test_ids)]))
        if abs(rand_cost - target_mean_cost) <= max(.01 * target_mean_cost, .01):
            rand_rows = [actual[q][perm[i]]["ndcg@10"] for i, q in enumerate(test_ids)]
            rand_quality = float(np.mean(rand_rows))
            random_policies.append({"mean_cost_ms": rand_cost, "mean_ndcg10": rand_quality,
                                    "per_query_ndcg10": rand_rows})
            if len(random_policies) == 100: break
    selected_mean_q = float(np.mean(selected_quality))
    selected_delta = np.asarray([selected_quality[i] - reference_values[i] for i in range(len(test_ids))])
    by_group = {g: [i for i, q in enumerate(test_ids) if groups[q] == g] for g in unique_groups}
    selected_boot = []
    for _ in range(10000):
        sampled = rng.choice(unique_groups, size=len(unique_groups), replace=True)
        ix = [i for g in sampled for i in by_group[g]]
        selected_boot.append(float(selected_delta[ix].mean()))
    random_means = [r["mean_ndcg10"] for r in random_policies]
    random_p = ((sum(value >= selected_mean_q for value in random_means) + 1) / (len(random_means) + 1)
                if random_means else None)
    cost_delta = np.asarray([selected_costs[i] - costs[q][reference] for i, q in enumerate(test_ids)])
    group_cost_delta = np.asarray([np.mean(cost_delta[by_group[g]]) for g in unique_groups])
    obs_cost = float(group_cost_delta.mean())
    signs = rng.choice(np.asarray([-1.0, 1.0]), size=(10000, len(unique_groups)))
    null_cost = (signs * group_cost_delta[None, :]).mean(axis=1)
    p_efficiency = float((np.sum(null_cost <= obs_cost) + 1) / 10001)
    raw_ps = [("efficiency", p_efficiency), ("quality_vs_matched_random", random_p if random_p is not None else 1.0)]
    adjusted = {}
    for rank, (name, value) in enumerate(sorted(raw_ps, key=lambda item: item[1])):
        adjusted[name] = min(1.0, value * (len(raw_ps) - rank))
    val_budget = policy["validation_fixed_actions"][reference]["mean_latency_ms"]
    mean_test_cost = float(np.mean(selected_costs))
    cost_model_test = {}
    x_test = np.asarray([features(query_text[q]) for q in test_ids], dtype=float)
    for a in actions:
        pred = x_test @ np.asarray(policy["cost_models"][a]["coef"]) + policy["cost_models"][a]["intercept"]
        obs = np.asarray([costs[q][a] for q in test_ids])
        mean_baseline = policy["train_mean_cost_ms"][a]
        cost_model_test[a] = {"ridge_mae_ms": float(np.mean(np.abs(pred - obs))),
                              "ridge_rmse_ms": float(np.sqrt(np.mean((pred - obs) ** 2))),
                              "train_mean_baseline_mae_ms": float(np.mean(np.abs(mean_baseline - obs))),
                              "train_mean_baseline_rmse_ms": float(np.sqrt(np.mean((mean_baseline - obs) ** 2)))}
    routes = {"direct_utility": selected_route, "query_complexity": complexity_route,
              "predicted_marginal_ce_gain": marginal_route}
    route_results = {}
    for name, route in routes.items():
        qs = [actual[q][route[q]]["ndcg@10"] for q in test_ids]
        cs = [costs[q][route[q]] for q in test_ids]
        ls = [actual[q][reference]["ndcg@10"] - actual[q][route[q]]["ndcg@10"] for q in test_ids]
        route_results[name] = {"mean_ndcg10": float(np.mean(qs)), "mean_loss_vs_reference": float(np.mean(ls)),
                               "mean_latency_ms": float(np.mean(cs)), "latency_p50_ms": float(np.percentile(cs, 50)),
                               "latency_p95_ms": float(np.percentile(cs, 95)), "latency_p99_ms": float(np.percentile(cs, 99)),
                               "action_call_rate": {a: sum(route[q] == a for q in test_ids) / len(test_ids) for a in actions}}
    result = {"status": "test_scored_once_after_frozen_actions_and_policy", "policy_sha256": sha(args.policy),
              "runs_sha256": sha(args.runs), "qrels_sha256": sha(args.qrels), "test_query_count": len(test_ids),
              "independent_test_group_count": len(unique_groups), "reference_action": reference,
              "fixed_action_test_metrics": test_stats, "fixed_action_paired_group_bootstrap": comparisons,
              "selected_policy_test": {"action_call_rate": {a: route_counts[a] / len(test_ids) for a in actions},
                                       "mean_ndcg10": selected_mean_q,
                                       "mean_loss_vs_reference": float(np.mean(selected_loss)),
                                       "delta_ndcg10_vs_reference": float(selected_delta.mean()),
                                       "group_bootstrap_ci95_delta_vs_reference": [float(np.quantile(selected_boot, .025)),
                                                                                   float(np.quantile(selected_boot, .975))],
                                       "noninferiority_epsilon_0_01_pass": bool(np.quantile(selected_boot, .025) > -.01),
                                       "mean_latency_ms": mean_test_cost,
                                       "latency_p50_ms": float(np.percentile(selected_costs, 50)),
                                       "latency_p95_ms": float(np.percentile(selected_costs, 95)),
                                       "latency_p99_ms": float(np.percentile(selected_costs, 99)),
                                       "budget_validation_reference_mean_ms": val_budget,
                                       "budget_violation_rate_vs_validation_mean": float(np.mean(np.asarray(selected_costs) > val_budget)),
                                       "feature_and_router_decision_elapsed_ms_total": router_elapsed_ms,
                                       "feature_and_router_decision_mean_ms": router_elapsed_ms / max(len(test_ids), 1),
                                       "randomized_matched_control_count": len(random_policies),
                                       "randomized_matched_control_mean_ndcg10": float(np.mean([r["mean_ndcg10"] for r in random_policies])) if random_policies else None,
                                       "randomized_matched_control_mean_cost_ms": float(np.mean([r["mean_cost_ms"] for r in random_policies])) if random_policies else None,
                                       "randomization_p_selected_ge_random": random_p},
              "dynamic_policy_test_results": route_results,
              "primary_tests": {"grouped_randomization_p_efficiency_vs_reference": p_efficiency,
                                "randomization_p_quality_vs_frequency_and_cost_matched": random_p,
                                "holm_adjusted_p": adjusted},
              "test_cost_prediction_errors": cost_model_test,
              "limitation": "Matched random assignments are filtered to within 1% realized mean latency and preserve the selected policy's action frequencies.",
              "test_metrics_used_for_selection": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
