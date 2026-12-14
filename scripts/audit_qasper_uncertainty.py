"""Recompute development-set confidence diagnostics from saved per-question records."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("research/reports/level-b-qasper-grounded-dev.json"))
    parser.add_argument("--output", type=Path, default=Path("research/reports/qasper-uncertainty-audit-v1.json"))
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))
    rows = source["per_question"]
    confidence = np.asarray([float(row["confidence"]) for row in rows], dtype=np.float64)
    target = np.asarray([float(float(row["answer_f1"]) >= .5) for row in rows], dtype=np.float64)
    confidence = np.clip(confidence, 0, 1)
    order = np.argsort(-confidence, kind="stable")
    risks = []
    for fraction in np.linspace(.05, 1.0, 20):
        count = max(1, int(np.ceil(fraction * len(order))))
        indices = order[:count]
        risks.append({"coverage": count / len(order), "selective_accuracy": float(target[indices].mean()),
                      "selective_risk": float(1 - target[indices].mean()),
                      "mean_confidence": float(confidence[indices].mean())})
    bin_rows = []
    edges = np.linspace(0, 1, 11)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (confidence >= lo) & ((confidence < hi) if hi < 1 else (confidence <= hi))
        if not mask.any():
            continue
        acc, conf = float(target[mask].mean()), float(confidence[mask].mean())
        ece += float(mask.mean()) * abs(acc - conf)
        bin_rows.append({"lower": float(lo), "upper": float(hi), "count": int(mask.sum()),
                         "accuracy": acc, "mean_confidence": conf})
    thresholds = []
    for threshold in (0.0, .1, .25, .5, .75, .9):
        mask = confidence >= threshold
        thresholds.append({"threshold": threshold, "coverage": float(mask.mean()),
                           "selective_accuracy": float(target[mask].mean()) if mask.any() else None,
                           "selective_risk": float(1 - target[mask].mean()) if mask.any() else None,
                           "answer_f1": float(np.mean([row["answer_f1"] for row, keep in zip(rows, mask) if keep])) if mask.any() else None})
    result = {"scope": "QASPER development only; confidence target is reference answer token F1 >= 0.5, not human factuality",
              "input_sha256": sha(args.input), "question_count": len(rows),
              "target_positive_count": int(target.sum()), "target_prevalence": float(target.mean()),
              "brier": float(np.mean((confidence - target) ** 2)), "ece_10_equal_width_bins": ece,
              "calibration_bins": bin_rows, "thresholds": thresholds, "risk_coverage": risks,
              "risk_coverage_area_trapezoid": float(np.trapezoid([r["selective_risk"] for r in risks],
                                                                   [r["coverage"] for r in risks])),
              "limitations": ["Development records reuse prior observed QASPER data and do not create a new held-out test.",
                              "Answer F1 is a lexical reference-overlap proxy; no human factuality labels were available.",
                              "Confidence may be a model score rather than calibrated probability."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("calibration_bins", "risk_coverage")}, indent=2))


if __name__ == "__main__":
    main()
