"""Train a GPU pairwise residual ranker on ArguAna development data only.

The model is a small MLP implemented with CuPy custom backpropagation so it can
train in the existing CUDA environment without installing multi-gigabyte
PyTorch CUDA wheels. It is not a transformer and makes no test-set claim.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np


GENERATORS = ("scientia_expanded_bm25", "tfidf_cosine", "frozen_minilm")
FEATURE_ACTIONS = (
    "scientia_expanded_bm25",
    "tfidf_cosine",
    "frozen_minilm",
    "bm25_minilm_rrf",
)
ALL_ACTIONS = (
    "scientia_expanded_bm25",
    "okapi_bm25",
    "tfidf_cosine",
    "frozen_minilm",
    "bm25_minilm_rrf",
    "msmarco_crossencoder_top100",
    "train_adapted_minilm",
)
TOKEN_RE = re.compile(r"[a-z0-9]+")
NUMERIC_RE = re.compile(r"\d+(?:\.\d+)?")
FEATURE_NAMES = [
    "expanded_bm25_reciprocal_log_rank",
    "tfidf_reciprocal_log_rank",
    "minilm_reciprocal_log_rank",
    "rrf_reciprocal_log_rank",
    "base_score_lexical_dense",
    "lexical_dense_score_gap",
    "first_stage_top10_consensus_fraction",
    "first_stage_rank_disagreement",
    "query_term_coverage",
    "idf_query_term_coverage",
    "title_query_term_coverage",
    "numeric_token_match",
]


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text.casefold())


def normalized_rank(rank: int | None) -> float:
    return 1.0 / math.log2(rank + 1.0) if rank is not None and rank > 0 else 0.0


def load_qrels_development(path: Path, allowed: set[str]) -> dict[str, set[str]]:
    """Parse labels only for custom train/validation qids."""
    labels: dict[str, set[str]] = defaultdict(set)
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            parts = line.split()
            if len(parts) < 3 or parts[0] not in allowed:
                continue
            if int(parts[2]) > 0:
                labels[parts[0]].add(parts[1])
    return dict(labels)


def load_jsonl_text(path: Path, allowed: set[str] | None = None) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            item_id = item.get("_id", item.get("id"))
            if allowed is None or item_id in allowed:
                records[item_id] = item
    return records


def load_rankings(path: Path, allowed: set[str], partition_for: dict[str, str]):
    result: dict[str, dict[str, list[str]]] = {}
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            qid = row["query_id"]
            if qid not in allowed:
                continue
            if row["partition"] != partition_for[qid]:
                raise ValueError(f"rank archive partition mismatch for {qid}")
            result[qid] = row["rankings"]
    if set(result) != allowed:
        raise ValueError(f"expected {len(allowed)} development rankings, got {len(result)}")
    return result


def make_idf(corpus: dict[str, dict[str, Any]]) -> dict[str, float]:
    df: Counter[str] = Counter()
    for item in corpus.values():
        body = item.get("text", item.get("contents", ""))
        title = item.get("title", "")
        df.update(set(tokens(f"{title} {body}")))
    size = len(corpus)
    return {term: math.log((size + 1.0) / (count + 1.0)) + 1.0 for term, count in df.items()}


def build_rank_map(rankings: dict[str, list[str]]) -> dict[str, dict[str, int]]:
    return {
        action: {doc_id: rank for rank, doc_id in enumerate(rankings[action], start=1)}
        for action in FEATURE_ACTIONS
    }


def feature_vector(
    document_id: str,
    rank_map: dict[str, dict[str, int]],
    query_terms: set[str],
    query_numbers: set[str],
    document_features: tuple[set[str], set[str], set[str]],
    idf: dict[str, float],
) -> np.ndarray:
    scores = {
        action: normalized_rank(rank_map[action].get(document_id))
        for action in FEATURE_ACTIONS
    }
    lexical = 0.5 * (scores[GENERATORS[0]] + scores[GENERATORS[1]])
    dense = scores[GENERATORS[2]]
    base = 0.5 * lexical + 0.5 * dense
    ranks = [rank_map[action].get(document_id, 101) for action in GENERATORS]
    top10 = sum(rank <= 10 for rank in ranks) / len(ranks)
    log_ranks = np.log1p(np.asarray(ranks, dtype=np.float64)) / np.log(102.0)
    disagreement = float(np.std(log_ranks))

    doc_terms, title_terms, doc_numbers = document_features
    coverage = len(query_terms & doc_terms) / max(len(query_terms), 1)
    title_coverage = len(query_terms & title_terms) / max(len(query_terms), 1)
    weights = [idf.get(term, 1.0) for term in query_terms]
    idf_coverage = sum(idf.get(term, 1.0) for term in query_terms & doc_terms) / max(sum(weights), 1e-9)
    numeric_match = len(query_numbers & doc_numbers) / max(len(query_numbers), 1) if query_numbers else 0.0

    return np.asarray(
        [
            scores["scientia_expanded_bm25"],
            scores["tfidf_cosine"],
            scores["frozen_minilm"],
            scores["bm25_minilm_rrf"],
            base,
            abs(lexical - dense),
            top10,
            disagreement,
            coverage,
            idf_coverage,
            title_coverage,
            numeric_match,
        ],
        dtype=np.float32,
    )


def candidate_set(ranking: dict[str, list[str]]) -> list[str]:
    seen: set[str] = set()
    result = []
    for action in GENERATORS:
        for document_id in ranking[action][:100]:
            if document_id not in seen:
                seen.add(document_id)
                result.append(document_id)
    return result


def make_pairs(
    qids: list[str],
    rankings: dict[str, dict[str, list[str]]],
    qrels: dict[str, set[str]],
    features: dict[str, dict[str, np.ndarray]],
    negative_rank_floor: int,
    max_negatives: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    positives: list[np.ndarray] = []
    negatives: list[np.ndarray] = []
    positive_base: list[float] = []
    negative_base: list[float] = []
    for qid in qids:
        relevant = qrels.get(qid, set())
        if not relevant:
            continue
        docs = candidate_set(rankings[qid])
        present_positive = [doc for doc in docs if doc in relevant]
        if not present_positive:
            continue
        rank_map = build_rank_map(rankings[qid])
        negative_pool = [
            doc
            for doc in docs
            if doc not in relevant
            and min(rank_map[action].get(doc, 101) for action in GENERATORS) >= negative_rank_floor
        ]
        if not negative_pool:
            negative_pool = [doc for doc in docs if doc not in relevant]
        if not negative_pool:
            continue
        for pos_doc in present_positive:
            take = min(max_negatives, len(negative_pool))
            sampled = rng.choice(negative_pool, size=take, replace=False)
            for neg_doc in sampled:
                positives.append(features[qid][pos_doc])
                negatives.append(features[qid][str(neg_doc)])
                positive_base.append(float(features[qid][pos_doc][4]))
                negative_base.append(float(features[qid][str(neg_doc)][4]))
    if not positives:
        raise ValueError("no positive-vs-negative training pairs could be constructed")
    return (
        np.stack(positives),
        np.stack(negatives),
        np.asarray(positive_base, dtype=np.float32),
        np.asarray(negative_base, dtype=np.float32),
    )


class CuPyRankNet:
    def __init__(self, cp, input_dim: int, seed: int, residual: bool, gamma: float):
        self.cp = cp
        cp.random.seed(seed)
        self.residual = residual
        self.gamma = gamma if residual else 0.0
        self.params = {
            "w1": (cp.random.standard_normal((input_dim, 32), dtype=cp.float32) * 0.08),
            "b1": cp.zeros((1, 32), dtype=cp.float32),
            "w2": (cp.random.standard_normal((32, 16), dtype=cp.float32) * 0.08),
            "b2": cp.zeros((1, 16), dtype=cp.float32),
            "w3": (cp.random.standard_normal((16, 1), dtype=cp.float32) * 0.08),
            "b3": cp.zeros((1, 1), dtype=cp.float32),
        }
        self.m = {k: cp.zeros_like(v) for k, v in self.params.items()}
        self.v = {k: cp.zeros_like(v) for k, v in self.params.items()}
        self.step = 0

    def forward(self, x):
        cp = self.cp
        z1 = x @ self.params["w1"] + self.params["b1"]
        h1 = cp.maximum(z1, 0)
        z2 = h1 @ self.params["w2"] + self.params["b2"]
        h2 = cp.maximum(z2, 0)
        residual = h2 @ self.params["w3"] + self.params["b3"]
        return residual[:, 0], (x, z1, h1, z2, h2)

    def backward(self, cache, grad_out):
        cp = self.cp
        x, z1, h1, z2, h2 = cache
        gout = grad_out[:, None]
        grads = {}
        grads["w3"] = h2.T @ gout
        grads["b3"] = cp.sum(gout, axis=0, keepdims=True)
        gh2 = gout @ self.params["w3"].T
        gz2 = gh2 * (z2 > 0)
        grads["w2"] = h1.T @ gz2
        grads["b2"] = cp.sum(gz2, axis=0, keepdims=True)
        gh1 = gz2 @ self.params["w2"].T
        gz1 = gh1 * (z1 > 0)
        grads["w1"] = x.T @ gz1
        grads["b1"] = cp.sum(gz1, axis=0, keepdims=True)
        return grads

    def scores(self, x, base):
        residual, _ = self.forward(x)
        return base + self.gamma * residual if self.residual else residual

    def train_epoch(self, xp, xn, bp, bn, lr, weight_decay, lambda_residual, clip_norm):
        cp = self.cp
        fp, cache_p = self.forward(xp)
        fn, cache_n = self.forward(xn)
        delta = (bp + self.gamma * fp) - (bn + self.gamma * fn) if self.residual else fp - fn
        n = max(int(delta.shape[0]), 1)
        pair_loss = cp.mean(cp.logaddexp(0.0, -delta))
        residual_loss = lambda_residual * 0.5 * cp.mean(fp * fp + fn * fn)
        weight_loss = sum(cp.sum(self.params[k] ** 2) for k in ("w1", "w2", "w3")) * 1e-5
        loss = pair_loss + residual_loss + weight_loss

        # d softplus(-delta)/d delta = -sigmoid(-delta)
        gd = -1.0 / (1.0 + cp.exp(cp.clip(delta, -30, 30))) / n
        gfp = self.gamma * gd + lambda_residual * fp / n if self.residual else gd
        gfn = -self.gamma * gd + lambda_residual * fn / n if self.residual else -gd
        gp = self.backward(cache_p, gfp)
        gn = self.backward(cache_n, gfn)
        grads = {k: gp[k] + gn[k] for k in gp}
        for key in ("w1", "w2", "w3"):
            grads[key] += 2e-5 * self.params[key]
        norm = cp.sqrt(sum(cp.sum(g * g) for g in grads.values()))
        scale = cp.minimum(1.0, clip_norm / (norm + 1e-12))
        self.step += 1
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        for key in self.params:
            grad = grads[key] * scale
            self.m[key] = beta1 * self.m[key] + (1.0 - beta1) * grad
            self.v[key] = beta2 * self.v[key] + (1.0 - beta2) * grad * grad
            mhat = self.m[key] / (1.0 - beta1**self.step)
            vhat = self.v[key] / (1.0 - beta2**self.step)
            if key.startswith("w"):
                self.params[key] *= 1.0 - lr * weight_decay
            self.params[key] -= lr * mhat / (cp.sqrt(vhat) + eps)
        return float(loss.get()), float(pair_loss.get()), float(norm.get())

    def eval_loss(self, xp, xn, bp, bn, lambda_residual):
        cp = self.cp
        fp, _ = self.forward(xp)
        fn, _ = self.forward(xn)
        delta = (bp + self.gamma * fp) - (bn + self.gamma * fn) if self.residual else fp - fn
        loss = cp.mean(cp.logaddexp(0.0, -delta)) + lambda_residual * 0.5 * cp.mean(fp * fp + fn * fn)
        return float(loss.get())


def score_all(cp, model, mean, std, query_features, query_rankings):
    output = {}
    for qid, features_by_doc in query_features.items():
        doc_ids = candidate_set(query_rankings[qid])
        x = np.stack([features_by_doc[d] for d in doc_ids])
        x_gpu = (cp.asarray(x) - mean) / std
        base = cp.asarray(x[:, 4])
        scores = model.scores(x_gpu, base)
        score_values = cp.asnumpy(scores)
        output[qid] = sorted(
            zip(doc_ids, score_values.tolist()), key=lambda pair: (-pair[1], pair[0])
        )
    return output


def metric_report(scored, qids, qrels, rankings):
    def ndcg(docs, rel):
        gain = sum(1.0 / math.log2(i + 2.0) for i, d in enumerate(docs[:10]) if d in rel)
        ideal = sum(1.0 / math.log2(i + 2.0) for i in range(min(len(rel), 10)))
        return gain / ideal if ideal else 0.0

    result = {}
    values = []
    for qid in qids:
        rel = qrels.get(qid, set())
        if not rel:
            continue
        rank = [d for d, _ in scored[qid]]
        value = ndcg(rank, rel)
        values.append(value)
    result["candidate_pool_nDCG10"] = float(np.mean(values)) if values else 0.0
    result["candidate_pool_recall10"] = float(np.mean([
        bool(set(d for d, _ in scored[qid][:10]) & qrels.get(qid, set())) for qid in qids if qrels.get(qid)
    ]))
    result["candidate_pool_recall50"] = float(np.mean([
        bool(set(d for d, _ in scored[qid][:50]) & qrels.get(qid, set())) for qid in qids if qrels.get(qid)
    ]))
    result["candidate_pool_recall100"] = float(np.mean([
        bool(set(d for d, _ in scored[qid][:100]) & qrels.get(qid, set())) for qid in qids if qrels.get(qid)
    ]))
    result["evaluated_queries"] = len(values)
    for action in ALL_ACTIONS:
        action_values = [ndcg(rankings[qid][action], qrels[qid]) for qid in qids if qrels.get(qid)]
        result[f"fixed_{action}_nDCG10"] = float(np.mean(action_values)) if action_values else 0.0
    return result


def train_one(cp, spec, train_data, val_data, seed, residual, epochs, patience, lr, lambda_residual):
    xp_np, xn_np, bp_np, bn_np = train_data
    vxp_np, vxn_np, vbp_np, vbn_np = val_data
    mean = cp.asarray((np.concatenate([xp_np, xn_np], axis=0)).mean(axis=0), dtype=cp.float32)
    std = cp.asarray((np.concatenate([xp_np, xn_np], axis=0)).std(axis=0), dtype=cp.float32)
    std = cp.where(std < 1e-6, 1.0, std)
    xp, xn = (cp.asarray(xp_np) - mean) / std, (cp.asarray(xn_np) - mean) / std
    vxp, vxn = (cp.asarray(vxp_np) - mean) / std, (cp.asarray(vxn_np) - mean) / std
    bp, bn = cp.asarray(bp_np), cp.asarray(bn_np)
    vbp, vbn = cp.asarray(vbp_np), cp.asarray(vbn_np)
    model = CuPyRankNet(cp, xp.shape[1], seed, residual, gamma=1.0)
    best_loss = float("inf")
    best_params = None
    best_epoch = 0
    wait = 0
    history = []
    pool = cp.get_default_memory_pool()
    peak_pool = pool.used_bytes()
    start_wall = time.perf_counter()
    start_evt, end_evt = cp.cuda.Event(), cp.cuda.Event()
    start_evt.record()
    for epoch in range(1, epochs + 1):
        loss, pair_loss, grad_norm = model.train_epoch(
            xp, xn, bp, bn, lr, weight_decay=1e-4,
            lambda_residual=lambda_residual, clip_norm=1.0,
        )
        val_loss = model.eval_loss(vxp, vxn, vbp, vbn, lambda_residual)
        history.append({"epoch": epoch, "train_loss": loss, "train_pairwise_loss": pair_loss,
                        "validation_pairwise_loss": val_loss, "preclip_gradient_norm": grad_norm})
        peak_pool = max(peak_pool, pool.used_bytes())
        if val_loss < best_loss - 1e-6:
            best_loss, best_epoch = val_loss, epoch
            best_params = {key: cp.asnumpy(value) for key, value in model.params.items()}
            wait = 0
        else:
            wait += 1
            if wait >= patience:
                break
    end_evt.record()
    end_evt.synchronize()
    wall_seconds = time.perf_counter() - start_wall
    gpu_ms = cp.cuda.get_elapsed_time(start_evt, end_evt)
    for key in model.params:
        model.params[key] = cp.asarray(best_params[key])
    standardizer = {"mean": cp.asnumpy(mean), "std": cp.asnumpy(std)}
    return model, standardizer, {
        "seed": seed,
        "mode": "residual" if residual else "direct_learned_fusion",
        "epochs_run": len(history),
        "best_epoch": best_epoch,
        "best_validation_pairwise_loss": best_loss,
        "training_wall_seconds": wall_seconds,
        "training_cuda_event_ms": gpu_ms,
        "peak_cupy_pool_bytes_observed": peak_pool,
        "train_pair_count": int(len(xp_np)),
        "validation_pair_count": int(len(vxp_np)),
        "parameter_count": int(sum(int(np.prod(x.shape)) for x in best_params.values())),
        "trainable_parameter_count": int(sum(int(np.prod(x.shape)) for x in best_params.values())),
        "train_history": history,
    }


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--qrels", type=Path, required=True)
    p.add_argument("--splits", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--queries", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=[13, 29, 41])
    p.add_argument("--epochs", type=int, default=80)
    p.add_argument("--patience", type=int, default=8)
    p.add_argument("--max-negatives", type=int, default=24)
    p.add_argument("--negative-rank-floor", type=int, default=20)
    p.add_argument("--learning-rate", type=float, default=0.003)
    p.add_argument("--lambda-residual", type=float, default=0.01)
    return p.parse_args()


def main():
    args = parse_args()
    try:
        import cupy as cp
    except Exception as exc:
        raise SystemExit(f"CuPy/CUDA unavailable; no GPU training was run: {exc}") from exc
    if cp.cuda.runtime.getDeviceCount() < 1:
        raise SystemExit("No CUDA GPU available; no GPU training was run")

    manifest = json.loads(args.splits.read_text(encoding="utf-8"))
    partitions = {
        part: set(manifest["splits"][part]["query_ids"])
        for part in ("train", "validation", "calibration", "test")
    }
    if partitions["train"] & partitions["validation"]:
        raise ValueError("train and validation overlap")
    if (partitions["train"] | partitions["validation"]) & (partitions["calibration"] | partitions["test"]):
        raise ValueError("development partitions overlap calibration or test")
    allowed = partitions["train"] | partitions["validation"]
    expected = {qid: "train" for qid in partitions["train"]}
    expected.update({qid: "validation" for qid in partitions["validation"]})
    qrels = load_qrels_development(args.qrels, allowed)
    rankings = load_rankings(args.runs, allowed, expected)
    queries = load_jsonl_text(args.queries, allowed)
    corpus = load_jsonl_text(args.corpus)
    if not allowed.issubset(queries):
        raise ValueError(f"missing query text for {len(allowed - set(queries))} development queries")
    idf = make_idf(corpus)
    document_features = {}
    for document_id, item in corpus.items():
        body_text = str(item.get("text", item.get("contents", "")))
        title_text = str(item.get("title", ""))
        document_features[document_id] = (
            set(tokens(f"{title_text} {body_text}")),
            set(tokens(title_text)),
            set(NUMERIC_RE.findall(f"{title_text} {body_text}")),
        )

    features: dict[str, dict[str, np.ndarray]] = {}
    candidates_by_qid: dict[str, list[str]] = {}
    for qid in sorted(allowed):
        candidates = candidate_set(rankings[qid])
        candidates_by_qid[qid] = candidates
        query_text = str(queries[qid].get("text", queries[qid].get("query", "")))
        query_terms = set(tokens(query_text))
        query_numbers = set(NUMERIC_RE.findall(query_text))
        rank_map = build_rank_map(rankings[qid])
        features[qid] = {
            doc_id: feature_vector(
                doc_id, rank_map, query_terms, query_numbers,
                document_features.get(doc_id, (set(), set(), set())), idf,
            )
            for doc_id in candidates
        }

    train_qids, val_qids = sorted(partitions["train"]), sorted(partitions["validation"])
    # Unjudged documents are sampled as proxy negatives, never asserted to be
    # confirmed nonrelevant. Top 20 ranks are skipped to reduce likely false negatives.
    train_pairs = make_pairs(train_qids, rankings, qrels, features, args.negative_rank_floor,
                             args.max_negatives, 4101)
    val_pairs = make_pairs(val_qids, rankings, qrels, features, args.negative_rank_floor,
                           args.max_negatives, 9921)
    cp.cuda.Device(0).use()
    device = cp.cuda.runtime.getDeviceProperties(0)
    device_name = device["name"].decode() if isinstance(device["name"], bytes) else device["name"]
    total_mem = int(device["totalGlobalMem"])
    free_before, total_mem_runtime = cp.cuda.runtime.memGetInfo()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "experiment_id": f"scientia-ear-arguana-development-negfloor{args.negative_rank_floor}-v1",
        "status": "trained_and_evaluated_on_development_only",
        "test_partition_qrels_read": False,
        "calibration_partition_qrels_read": False,
        "validation_is_previously_observed_for_prior_policy_selection": True,
        "validation_metrics_are_exploratory_model_development_not_confirmatory": True,
        "negative_label_assumption": "sampled unjudged documents treated as pairwise proxies; not confirmed negatives",
        "negative_rank_floor": args.negative_rank_floor,
        "max_negatives_per_positive": args.max_negatives,
        "feature_names": FEATURE_NAMES,
        "formula": "S0=0.5*(0.5*BM25_rank+0.5*TFIDF_rank)+0.5*MiniLM_rank; S=S0+gamma*f_theta(x); RankNet softplus pairwise loss plus weight and residual penalties",
        "architecture": {"input_dim": len(FEATURE_NAMES), "hidden": [32, 16], "output": 1,
                          "activation": "ReLU", "optimizer": "AdamW-style custom CuPy backprop",
                          "precision": "FP32", "gradient_clip_norm": 1.0},
        "hardware": {"gpu": device_name, "vram_bytes": total_mem,
                     "free_vram_before_training_bytes": int(free_before),
                     "runtime_vram_bytes": int(total_mem_runtime),
                     "cupy_version": cp.__version__, "cuda_runtime_version": int(cp.cuda.runtime.runtimeGetVersion())},
        "training": {"train_queries": len(train_qids), "validation_queries": len(val_qids),
                     "train_pairs": len(train_pairs[0]), "validation_pairs": len(val_pairs[0]),
                     "seed_list": args.seeds, "epochs_max": args.epochs, "patience": args.patience,
                     "learning_rate": args.learning_rate, "lambda_residual": args.lambda_residual},
        "source_sha256": {"rankings": file_sha256(args.runs), "qrels": file_sha256(args.qrels),
                          "splits": file_sha256(args.splits), "corpus": file_sha256(args.corpus),
                          "queries": file_sha256(args.queries)},
        "model_runs": [],
    }
    val_flat_candidates = [
        (qid, doc_id, features[qid][doc_id])
        for qid in val_qids for doc_id in candidates_by_qid[qid]
    ]
    val_x = np.stack([item[2] for item in val_flat_candidates])
    result["fixed_action_validation"] = metric_report(
        {qid: [(doc, 0.0) for doc in rankings[qid]["tfidf_cosine"]] for qid in val_qids},
        val_qids, qrels, rankings,
    )
    result["candidate_generation_validation"] = {
        "generator_actions": list(GENERATORS),
        "candidate_count_mean": float(np.mean([len(candidates_by_qid[q]) for q in val_qids])),
        "positive_documents_absent_from_union": sum(
            not (set(candidates_by_qid[q]) & qrels.get(q, set())) for q in val_qids if qrels.get(q)
        ),
        "queries_with_relevance_judgment": sum(bool(qrels.get(q)) for q in val_qids),
    }

    all_model_metrics = defaultdict(list)
    for residual in (True, False):
        mode = "residual" if residual else "direct_learned_fusion"
        for seed in args.seeds:
            model, standardizer, run = train_one(
                cp, None, train_pairs, val_pairs, seed, residual, args.epochs,
                args.patience, args.learning_rate, args.lambda_residual,
            )
            scored = score_all(
                cp, model, cp.asarray(standardizer["mean"]), cp.asarray(standardizer["std"]),
                features, rankings,
            )
            metric = metric_report(scored, val_qids, qrels, rankings)
            run.update({"validation_metrics": metric, "mode": mode, "gamma": 1.0 if residual else 0.0})
            model_path = args.output_dir / f"scientia-ear-arguana-{mode}-seed{seed}.npz"
            np.savez_compressed(
                model_path,
                **{k: cp.asnumpy(v) for k, v in model.params.items()},
                feature_mean=standardizer["mean"], feature_std=standardizer["std"],
                gamma=np.asarray([1.0 if residual else 0.0], dtype=np.float32),
            )
            run["checkpoint"] = str(model_path)
            run["checkpoint_sha256"] = file_sha256(model_path)
            run["checkpoint_bytes"] = model_path.stat().st_size
            result["model_runs"].append(run)
            all_model_metrics[mode].append(metric)

    result["summary"] = {}
    for mode, metrics in all_model_metrics.items():
        fields = ("candidate_pool_nDCG10", "candidate_pool_recall10", "candidate_pool_recall50")
        result["summary"][mode] = {
            key: {"mean": float(np.mean([m[key] for m in metrics])),
                  "sd_across_seeds": float(np.std([m[key] for m in metrics], ddof=1)) if len(metrics) > 1 else 0.0}
            for key in fields
        }
    result["development_candidate_row_count"] = int(len(val_x))
    output_json = args.output_dir / "scientia-ear-arguana-development-v1.json"
    output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(output_json),
        "gpu": device_name,
        "train_pairs": len(train_pairs[0]),
        "validation_pairs": len(val_pairs[0]),
        "test_partition_qrels_read": False,
        "summary": result["summary"],
    }, indent=2))


if __name__ == "__main__":
    main()
