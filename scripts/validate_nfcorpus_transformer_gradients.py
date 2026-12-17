"""Finite-difference checks for the CuPy Transformer encoder backpropagation."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("CUPY_CACHE_DIR", str(ROOT / ".codex-test" / "transformer" / "cupy-cache"))
os.environ.setdefault("TEMP", str(ROOT / ".codex-test" / "transformer" / "tmp"))
os.environ.setdefault("TMP", os.environ["TEMP"])
os.environ.setdefault("TMPDIR", os.environ["TEMP"])

import cupy as cp  # noqa: E402
import numpy as np  # noqa: E402

from train_nfcorpus_transformer_cupy import (  # noqa: E402
    DIM, MARGIN, TEMPERATURE, encode, encoder_backward, init_grads, init_model,
)

SEED = 20261215
EPSILON = 1e-2
GRADIENT_FLOOR = 5e-3
RELATIVE_ERROR_LIMIT = 2e-2


def loss(params, ids):
    vectors = encode(params, ids)
    q, positive, negative = vectors[:2], vectors[2:4], vectors[4:]
    z = MARGIN - (q * positive).sum(axis=1) / TEMPERATURE
    z += (q * negative).sum(axis=1) / TEMPERATURE
    return cp.logaddexp(0.0, z).mean()


def main():
    np.random.seed(SEED)
    cp.random.seed(SEED)
    params = init_model(128)
    ids_np = np.zeros((6, 96), dtype=np.int32)
    ids_np[:, :4] = [[101, 7, 8, 102], [101, 9, 10, 102],
                     [101, 11, 12, 102], [101, 13, 14, 102],
                     [101, 15, 16, 102], [101, 17, 18, 102]]
    ids = cp.asarray(ids_np)
    vectors, cache = encode(params, ids, training=True)
    q, positive, negative = vectors[:2], vectors[2:4], vectors[4:]
    z = MARGIN - (q * positive).sum(axis=1) / TEMPERATURE
    z += (q * negative).sum(axis=1) / TEMPERATURE
    sigmoid = (1.0 / (1.0 + cp.exp(-cp.clip(z, -30, 30)))) / 2
    dout = cp.concatenate([
        sigmoid[:, None] * (negative - positive) / TEMPERATURE,
        -sigmoid[:, None] * q / TEMPERATURE,
        sigmoid[:, None] * q / TEMPERATURE,
    ])
    grads = init_grads(params)
    encoder_backward(params, cache, dout, grads)
    cp.cuda.Stream.null.synchronize()

    names = ["layer0.qkv.W", "layer1.qkv.W", "layer0.attn_out.W",
             "layer1.attn_out.W", "layer0.ff1.W", "layer1.ff2.W",
             "layer0.ln2.gamma", "layer1.ln1.gamma", "token_embedding"]
    checks = []
    for name in names:
        host_grad = cp.asnumpy(grads[name])
        eligible = np.argwhere(np.abs(host_grad) >= GRADIENT_FLOOR)
        if not len(eligible):
            raise AssertionError(f"No gradient above floor for {name}")
        idx = tuple(int(i) for i in eligible[len(eligible) // 2])
        parameter = params[name]
        old = float(parameter[idx].get())
        parameter[idx] = old + EPSILON
        plus = float(loss(params, ids).get())
        parameter[idx] = old - EPSILON
        minus = float(loss(params, ids).get())
        parameter[idx] = old
        numeric = (plus - minus) / (2 * EPSILON)
        analytic = float(grads[name][idx].get())
        relative = abs(numeric - analytic) / max(abs(numeric) + abs(analytic), 1e-6)
        checks.append({"parameter": name, "index": idx, "analytic": analytic,
                       "finite_difference": numeric, "relative_error": relative})

    max_relative = max(row["relative_error"] for row in checks)
    report = {"experiment": "nfcorpus-transformer-cupy-gradient-check-v1",
              "seed": SEED, "finite_difference_epsilon": EPSILON,
              "gradient_magnitude_floor": GRADIENT_FLOOR,
              "relative_error_limit": RELATIVE_ERROR_LIMIT,
              "checks": checks, "max_relative_error": max_relative,
              "status": "PASS" if max_relative <= RELATIVE_ERROR_LIMIT else "FAIL",
              "note": "Low-magnitude entries are excluded because float32 symmetric finite differences are resolution-limited."}
    out = ROOT / "research" / "reports" / "nfcorpus-transformer-gradient-check-v1.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
