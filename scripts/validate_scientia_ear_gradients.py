"""Finite-difference check for the custom CuPy RankNet backpropagation."""

from __future__ import annotations

import json
from pathlib import Path

import cupy as cp
import numpy as np

from scripts.train_scientia_ear_cupy import CuPyRankNet


def objective(model, xp, xn, bp, bn):
    fp, _ = model.forward(xp)
    fn, _ = model.forward(xn)
    delta = (bp + model.gamma * fp) - (bn + model.gamma * fn)
    return cp.mean(cp.logaddexp(0.0, -delta))


def main():
    cp.cuda.Device(0).use()
    model = CuPyRankNet(cp, 12, seed=137, residual=True, gamma=1.0)
    xp = cp.linspace(-0.7, 0.9, 12, dtype=cp.float32).reshape(1, -1)
    xn = cp.linspace(0.8, -0.6, 12, dtype=cp.float32).reshape(1, -1)
    bp, bn = cp.asarray([0.6], dtype=cp.float32), cp.asarray([0.2], dtype=cp.float32)
    fp, cache_p = model.forward(xp)
    fn, cache_n = model.forward(xn)
    delta = (bp + fp) - (bn + fn)
    grad_delta = -1.0 / (1.0 + cp.exp(delta))
    gp = model.backward(cache_p, grad_delta)
    gn = model.backward(cache_n, -grad_delta)
    analytic = {name: gp[name] + gn[name] for name in gp}

    probes = []
    for name in ("w1", "w2", "w3"):
        flat_index = int(cp.argmax(cp.abs(analytic[name])).get())
        row, col = np.unravel_index(flat_index, analytic[name].shape)
        parameter = model.params[name]
        original = float(parameter[row, col].get())
        epsilon = 2e-3
        parameter[row, col] = original + epsilon
        plus = float(objective(model, xp, xn, bp, bn).get())
        parameter[row, col] = original - epsilon
        minus = float(objective(model, xp, xn, bp, bn).get())
        parameter[row, col] = original
        numeric = (plus - minus) / (2.0 * epsilon)
        analytic_value = float(analytic[name][row, col].get())
        absolute_error = abs(numeric - analytic_value)
        relative_error = absolute_error / max(abs(numeric), abs(analytic_value), 1e-6)
        probes.append({"parameter": f"{name}[{row},{col}]", "numeric": numeric,
                       "analytic": analytic_value, "absolute_error": absolute_error,
                       "relative_error": relative_error})
    result = {
        "status": "passed" if max(x["relative_error"] for x in probes) < 0.05 else "failed",
        "device": str(xp.device), "gpu_name": cp.cuda.runtime.getDeviceProperties(0)["name"].decode(),
        "method": "central finite difference epsilon=0.002 against CuPy analytic RankNet gradients",
        "probes": probes,
    }
    path = Path("research/reports/scientia-ear-gradient-check-v1.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
