"""Document-level IR metrics; retain per-query values and denominators."""
from __future__ import annotations

import math
import random
import statistics


def query_metrics(ranking, judgments):
    positives = {key: grade for key, grade in judgments.items() if grade > 0}
    if not positives:
        raise ValueError("Every evaluated query needs at least one positive judgment.")
    if len(ranking) != len(set(ranking)):
        raise ValueError("Duplicate document IDs in ranking.")
    result = {}
    for k in (10, 50):
        result[f"recall@{k}"] = len(set(ranking[:k]) & positives.keys()) / len(positives)
    dcg = sum((2 ** positives.get(doc, 0) - 1) / math.log2(i + 2) for i, doc in enumerate(ranking[:10]))
    ideal = sum((2 ** grade - 1) / math.log2(i + 2) for i, grade in enumerate(sorted(positives.values(), reverse=True)[:10]))
    result["ndcg@10"] = dcg / ideal
    result["mrr@10"] = next((1 / (i + 1) for i, doc in enumerate(ranking[:10]) if doc in positives), 0.0)
    found, precision_sum = 0, 0.0
    for i, doc in enumerate(ranking):
        if doc in positives:
            found += 1
            precision_sum += found / (i + 1)
    result["map"] = precision_sum / len(positives)
    return result


def bootstrap_difference(left, right, seed=42, resamples=2000):
    if len(left) != len(right) or not left:
        raise ValueError("Paired nonempty query values required.")
    differences = [b - a for a, b in zip(left, right)]
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(differences, k=len(differences))) for _ in range(resamples))
    return {"difference": statistics.mean(differences), "ci95": [means[int(.025 * resamples)], means[int(.975 * resamples)]],
            "denominator": len(left), "resamples": resamples, "seed": seed, "method": "paired_query_bootstrap"}


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]
