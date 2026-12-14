"""Train and select SciFact sparse acquisition policies on frozen development splits.

This script deliberately accepts only the training qrels derived action file;
it contains no test-qrels input. Validation selects the operating points and
calibration is reserved for residual calibration.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import HuberRegressor, LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


QUALITY = "ndcg@10"
ACTIONS = ("bm25", "tfidf", "rrf", "bm25_tfidf_rerank100")


def load_rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def matrix(rows, feature_key, columns=None):
    if columns is None:
        columns = sorted(rows[0][feature_key])
    return np.asarray([[float(row[feature_key].get(column, 0.0)) for column in columns]
                       for row in rows], dtype=float), columns


def build_models(seed=42):
    return {
        "ridge": lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "huber": lambda: make_pipeline(StandardScaler(), HuberRegressor(alpha=0.01, epsilon=1.35, max_iter=500)),
        "gradient_boosting_huber": lambda: GradientBoostingRegressor(
            loss="huber", n_estimators=100, max_leaf_nodes=7, learning_rate=0.03,
            random_state=seed),
        "quantile_gradient_boosting_median": lambda: GradientBoostingRegressor(
            loss="quantile", alpha=0.5, n_estimators=100, max_leaf_nodes=7,
            learning_rate=0.03, random_state=seed),
    }


def group_quantile(rows, residuals, alpha=0.10):
    by_group = defaultdict(list)
    for row, residual in zip(rows, residuals):
        by_group[row["group_id"]].append(float(residual))
    # Conservative group score: the largest absolute residual within each
    # independent paper-connected component.
    values = sorted(max(group_values) for group_values in by_group.values())
    if not values:
        return 0.0, 0
    index = min(len(values) - 1, max(0, math.ceil((len(values) + 1) * (1 - alpha)) - 1))
    return values[index], len(values)


def pick_lambdas(validation, gain_predictions, costs, features):
    # lambda is dimensionless after normalizing each action cost by the median
    # incremental cost observed in training.
    candidates = [0.0, .02, .05, .1, .2, .4, .8, 1.6]
    result = {}
    for beta in (0.0, 0.5, 1.0, 1.5, 2.0):
        for lam in candidates:
            qualities, totals = [], []
            for i, row in enumerate(validation):
                bm25_q = row["metrics"]["bm25"][QUALITY]
                bm25_cost = row["costs_ms"]["bm25"]
                alternatives = [
                    ("stop", bm25_q, 0.0, 0.0, 0.0),
                    ("rrf", row["metrics"]["rrf"][QUALITY], gain_predictions[i, 0], costs[0], features[i, 0]),
                    ("rerank", row["metrics"]["bm25_tfidf_rerank100"][QUALITY], gain_predictions[i, 1], costs[1], features[i, 1]),
                ]
                scores = [gain - beta * sigma - lam * cost / max(np.mean(costs), 1e-9)
                          for _, _, gain, cost, sigma in alternatives]
                # stop's score is zero; actions with negative conservative net value are skipped.
                selected = max(range(3), key=lambda j: scores[j])
                _, quality, _, incremental, _ = alternatives[selected]
                qualities.append(quality)
                totals.append(row["stage0_feature_cost_ms"] + bm25_cost + incremental)
            mean_quality, mean_cost = float(np.mean(qualities)), float(np.mean(totals))
            # Validation scalarization; report the full frontier as well.
            objective = mean_quality - lam * mean_cost / max(np.mean(costs), 1e-9)
            result[(beta, lam)] = {"quality": mean_quality, "cost_ms": mean_cost,
                                   "objective": objective}
    selected = max(result, key=lambda key: result[key]["objective"])
    return selected, result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = load_rows(args.input)
    split = {name: [row for row in rows if row["split"] == name]
             for name in ("train", "validation", "calibration")}
    if not all(split.values()):
        raise ValueError("Expected non-empty train, validation, and calibration partitions.")

    x_train, columns = matrix(split["train"], "features_after_bm25")
    x_val, _ = matrix(split["validation"], "features_after_bm25", columns)
    x_cal, _ = matrix(split["calibration"], "features_after_bm25", columns)
    train = split["train"]
    val = split["validation"]
    cal = split["calibration"]
    targets = {
        "rrf": np.asarray([r["metrics"]["rrf"][QUALITY] - r["metrics"]["bm25"][QUALITY] for r in train]),
        "bm25_tfidf_rerank100": np.asarray([r["metrics"]["bm25_tfidf_rerank100"][QUALITY] - r["metrics"]["bm25"][QUALITY] for r in train]),
    }
    validation_targets = {
        action: np.asarray([r["metrics"][action][QUALITY] - r["metrics"]["bm25"][QUALITY] for r in val])
        for action in targets
    }
    calibration_targets = {
        action: np.asarray([r["metrics"][action][QUALITY] - r["metrics"]["bm25"][QUALITY] for r in cal])
        for action in targets
    }
    costs = [float(np.median([r["costs_ms"]["rrf"] - r["costs_ms"]["bm25"] for r in train])),
             float(np.median([r["costs_ms"]["bm25_tfidf_rerank100"] - r["costs_ms"]["bm25"] for r in train]))]
    family_results, fitted = {}, {}
    for family, factory in build_models().items():
        action_models = {}
        val_pred = np.zeros((len(val), 2))
        cal_pred = np.zeros((len(cal), 2))
        for j, action in enumerate(targets):
            model = factory()
            model.fit(x_train, targets[action])
            val_pred[:, j] = model.predict(x_val)
            cal_pred[:, j] = model.predict(x_cal)
            action_models[action] = model
        mse = float(np.mean((val_pred - np.column_stack([validation_targets[a] for a in targets])) ** 2))
        family_results[family] = {"validation_mse": mse, "validation_predictions": val_pred.tolist()}
        fitted[family] = {"models": action_models, "val_pred": val_pred, "cal_pred": cal_pred}

    # Improvement classification baseline: probability of positive gain times
    # train-only mean gain among positive examples.
    cls_predictions = np.zeros((len(val), 2))
    cls_models = {}
    for j, action in enumerate(targets):
        y = (targets[action] > 0).astype(int)
        if len(np.unique(y)) < 2:
            cls_predictions[:, j] = float(np.mean(targets[action] > 0)) * max(float(np.mean(targets[action][y == 1])) if y.any() else 0.0, 0.0)
        else:
            classifier = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500, random_state=42))
            classifier.fit(x_train, y)
            positive_gain = max(float(np.mean(targets[action][y == 1])), 0.0)
            cls_predictions[:, j] = classifier.predict_proba(x_val)[:, 1] * positive_gain
            cls_models[action] = classifier

    best_family = min(family_results, key=lambda name: family_results[name]["validation_mse"])
    chosen = fitted[best_family]
    uncertainty = np.zeros_like(chosen["val_pred"])
    calibration = {}
    for j, action in enumerate(targets):
        residuals = np.abs(calibration_targets[action] - chosen["cal_pred"][:, j])
        q, groups = group_quantile(cal, residuals, alpha=.10)
        calibration[action] = {"absolute_residual_q90": q, "calibration_groups": groups,
                               "coverage_target": .90,
                               "interpretation": "group-calibrated empirical residual bound; exchangeability of independent groups is an assumption"}
        uncertainty[:, j] = q

    (beta, lam), grid = pick_lambdas(val, chosen["val_pred"], costs, uncertainty)
    selected_val = grid[(beta, lam)]

    policies = {}
    for action in ACTIONS:
        policies[f"always_{action}"] = {
            "quality": float(np.mean([r["metrics"][action][QUALITY] for r in val])),
            "cost_ms": float(np.mean([r["stage0_feature_cost_ms"] + r["costs_ms"][action] for r in val])),
            "n": len(val),
        }
    policies["marginal_best_validation_model"] = selected_val | {"model": best_family, "beta": beta, "lambda": lam}

    # Validation-only comparison of marginal prediction families and direct
    # query-level absolute-action utility. Direct regressors see no post-action features.
    for family, record in fitted.items():
        chosen_policy, _ = pick_lambdas(val, record["val_pred"], costs, uncertainty)
        b, l = chosen_policy
        policies[f"marginal_{family}"] = {"validation_quality": grid.get((b, l), {}).get("quality"),
                                              "validation_cost_ms": grid.get((b, l), {}).get("cost_ms"),
                                              "beta": b, "lambda": l}
    policies["logistic_improvement"] = {"validation_mse": float(np.mean((cls_predictions - np.column_stack([validation_targets[a] for a in targets])) ** 2))}

    # Direct utility regression predicts absolute nDCG for each fixed action
    # from query-only features; select by predicted quality minus normalized cost.
    x0_train, cols0 = matrix(train, "features_stage0")
    x0_val, _ = matrix(val, "features_stage0", cols0)
    absolute = {}
    direct_models = {}
    direct_mean_costs_ms = {action: float(np.mean([r["costs_ms"][action] for r in train])) for action in ACTIONS}
    direct_cost_scale_ms = float(np.mean(list(direct_mean_costs_ms.values())))
    for action in ACTIONS:
        model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        model.fit(x0_train, [r["metrics"][action][QUALITY] for r in train])
        absolute[action] = model.predict(x0_val)
        direct_models[action] = model
    direct_frontier = []
    direct_choices = {}
    for l in (0.0, .01, .02, .05, .1, .2, .4, .8, 1.6, 3.2, 6.4, 12.8):
        qs, cs = [], []
        chosen_actions = []
        for i, row in enumerate(val):
            action = max(ACTIONS, key=lambda a: absolute[a][i] - l * (direct_mean_costs_ms[a] / max(direct_cost_scale_ms, 1e-9)))
            qs.append(row["metrics"][action][QUALITY])
            cs.append(row["stage0_feature_cost_ms"] + row["costs_ms"][action])
            chosen_actions.append(action)
        item = {"quality": float(np.mean(qs)), "cost_ms": float(np.mean(cs)), "lambda": l,
                "action_counts": {a: chosen_actions.count(a) for a in ACTIONS}}
        direct_frontier.append(item)
        direct_choices[l] = chosen_actions
    budget_results = {}
    bm25_budget = float(np.mean([r["stage0_feature_cost_ms"] + r["costs_ms"]["bm25"] for r in val]))
    for fraction in (.25, .50, .75, 1.0):
        budget = fraction * bm25_budget
        feasible = [p for p in direct_frontier if p["cost_ms"] <= budget]
        selected_policy = max(feasible, key=lambda p: (p["quality"], -p["cost_ms"])) if feasible else min(direct_frontier, key=lambda p: p["cost_ms"])
        budget_results[f"{fraction:.0%}"] = {"budget_ms_per_query": budget, "direct_utility": selected_policy}
    policies["direct_utility_ridge"] = {
        "validation_frontier": direct_frontier,
        "validation_budget_results": budget_results,
        "always_bm25_budget_ms_per_query": bm25_budget,
    }

    # Cost-matched random control: preserve selected action counts and use a
    # seeded random assignment of those actions to validation queries.
    random_control = {}
    for fraction, budget_result in budget_results.items():
        action_counts = budget_result["direct_utility"]["action_counts"]
        action_bag = [action for action in ACTIONS for _ in range(action_counts[action])]
        random_quality, random_cost = [], []
        quality_by_action = np.asarray([[r["metrics"][a][QUALITY] for a in ACTIONS] for r in val])
        cost_by_action = np.asarray([[r["stage0_feature_cost_ms"] + r["costs_ms"][a] for a in ACTIONS] for r in val])
        action_index = {action: i for i, action in enumerate(ACTIONS)}
        target_cost = budget_result["direct_utility"]["cost_ms"]
        for seed in range(100):
            rng = np.random.default_rng(seed)
            best = None
            for _ in range(250):
                order = rng.permutation(len(val))
                sampled_actions = rng.permutation(action_bag)
                assignment = np.empty(len(val), dtype=int)
                assignment[order] = [action_index[action] for action in sampled_actions]
                actual_cost = float(np.mean(cost_by_action[np.arange(len(val)), assignment]))
                distance = abs(actual_cost - target_cost)
                if best is None or distance < best[0]:
                    quality = float(np.mean(quality_by_action[np.arange(len(val)), assignment]))
                    best = (distance, quality, actual_cost)
            random_quality.append(best[1])
            random_cost.append(best[2])
        random_control[fraction] = {"seeds": 100, "mean_quality": float(np.mean(random_quality)),
                                    "mean_cost_ms": float(np.mean(random_cost)),
                                    "quality_sd": float(np.std(random_quality, ddof=1)),
                                    "action_counts_matched": action_counts}
    policies["random_action_count_matched"] = random_control

    result = {
        "schema_version": 1,
        "status": "development_only_no_test_qrels_read",
        "input_sha256": __import__("hashlib").sha256(args.input.read_bytes()).hexdigest(),
        "partition_counts": {name: len(part) for name, part in split.items()},
        "train_group_count": len({r["group_id"] for r in train}),
        "validation_group_count": len({r["group_id"] for r in val}),
        "calibration_group_count": len({r["group_id"] for r in cal}),
        "feature_columns_after_bm25": columns,
        "marginal_target": "paired delta nDCG@10 relative to BM25",
        "incremental_median_cost_ms": {"rrf": costs[0], "rerank100": costs[1]},
        "validation_model_selection": {name: {"validation_mse": val0["validation_mse"]}
                                       for name, val0 in family_results.items()},
        "selected_model": best_family,
        "group_calibration": calibration,
        "selected_conservative_parameters": {"beta": beta, "lambda": lam},
        "validation_policy_results": policies,
        "selection_grid": {f"beta={b};lambda={l}": v for (b, l), v in grid.items()},
        "limitations": ["One dataset and sparse actions only.", "Local CPU wall-clock costs are environment-specific.",
                        "The group residual calibration is an empirical bound unless independent groups are exchangeable.",
                        "Validation-selected results are not test estimates.", "No dense or cross-encoder action was run on this full corpus."],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    import joblib
    model_path = args.output.with_suffix(".joblib")
    joblib.dump({"marginal_models": chosen["models"], "marginal_features": columns,
                 "direct_models": direct_models, "direct_features": cols0,
                 "beta": beta, "lambda": lam, "calibration": calibration,
                 "direct_cost_scale_ms": direct_cost_scale_ms,
                 "direct_mean_costs_ms": direct_mean_costs_ms,
                 "primary_direct_lambda": budget_results["50%"]["direct_utility"]["lambda"],
                 "low_budget_direct_lambda": budget_results["25%"]["direct_utility"]["lambda"],
                 "validation_budget_results": budget_results}, model_path)
    result["model_artifact"] = str(model_path)
    result["model_sha256"] = __import__("hashlib").sha256(model_path.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "selected_model": best_family,
                      "selected_beta": beta, "selected_lambda": lam,
                      "validation_policies": policies}, indent=2))


if __name__ == "__main__":
    main()
