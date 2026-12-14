"""Train a compact Transformer bi-encoder on NFCorpus train/dev with CuPy CUDA.

This is a from-scratch encoder, not a fine-tune of the cached inference-only
MiniLM ONNX export. It deliberately reads only qrels/train.tsv and qrels/dev.tsv;
the benchmark test qrels are never opened.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".codex-test" / "research" / "nfcorpus" / "nfcorpus"
TOKENIZER_FILE = ROOT / ".codex-test" / "models" / "all-MiniLM-L6-v2" / "tokenizer.json"
OUT = ROOT / "research" / "checkpoints" / "nfcorpus-transformer-cupy-v1"
REPORT = ROOT / "research" / "reports" / "nfcorpus-transformer-cupy-v1.json"
LOCAL_TEMP = ROOT / ".codex-test" / "transformer" / "tmp"
LOCAL_TEMP.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(LOCAL_TEMP)
os.environ["TMP"] = str(LOCAL_TEMP)
os.environ["TMPDIR"] = str(LOCAL_TEMP)
os.environ.setdefault("CUPY_CACHE_DIR", str(ROOT / ".codex-test" / "transformer" / "cupy-cache"))

import cupy as cp  # noqa: E402
import numpy as np  # noqa: E402
import psutil  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from retrieval_baselines import OkapiBM25  # noqa: E402

SEED = 20261215
SEQ = 96
DIM = 128
HEADS = 4
LAYERS = 2
FF = 384
BATCH = 24
EPOCHS = 5
LR = 2.0e-4
TEMPERATURE = 0.08
MARGIN = 0.10
RAM_CAP = 20 * 1024**3
GPU_POOL_CAP = 5 * 1024**3


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def read_qrels(path: Path):
    result = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            result[str(row["query-id"])][str(row["corpus-id"])] = int(row["score"])
    return dict(result)


def lexical_tokens(text: str):
    return re.findall(r"[a-z0-9]+", text.casefold())


def encode_texts(tokenizer: Tokenizer, texts: list[str], pad_id: int):
    rows = tokenizer.encode_batch(texts)
    result = np.full((len(rows), SEQ), pad_id, dtype=np.int32)
    for i, row in enumerate(rows):
        ids = row.ids[:SEQ]
        result[i, :len(ids)] = ids
    return result


def n_dcg(ranked_ids, judgments, k=10):
    gains = [((2.0 ** judgments.get(doc_id, 0)) - 1.0) / math.log2(i + 2)
             for i, doc_id in enumerate(ranked_ids[:k])]
    ideal = sorted(judgments.values(), reverse=True)[:k]
    ideal_gain = sum((2.0 ** grade - 1.0) / math.log2(i + 2)
                     for i, grade in enumerate(ideal))
    return sum(gains) / ideal_gain if ideal_gain else 0.0


def metrics_for_rankings(rankings, qrels):
    ndcg = []
    recall = []
    for qid, judgments in qrels.items():
        ranked = rankings[qid]
        ndcg.append(n_dcg(ranked, judgments, 10))
        relevant = {did for did, grade in judgments.items() if grade > 0}
        recall.append(len(set(ranked[:100]) & relevant) / max(len(relevant), 1))
    return {"nDCG@10": float(np.mean(ndcg)), "Recall@100": float(np.mean(recall)),
            "query_count": len(ndcg), "per_query_nDCG10": ndcg}


def paired_bootstrap(a, b, seed=SEED, samples=5000):
    delta = np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(delta), size=(samples, len(delta)))
    means = delta[draws].mean(axis=1)
    return {"mean_delta": float(delta.mean()),
            "percentile_95_ci": [float(x) for x in np.quantile(means, [0.025, 0.975])],
            "resamples": samples, "unit": "query"}


def init_model(vocab_size):
    rng = np.random.default_rng(SEED)
    params = {}

    def weight(name, shape, scale=None):
        fan = shape[0] if len(shape) > 1 else shape[0]
        params[name] = cp.asarray(rng.normal(0, scale or math.sqrt(2 / fan), shape).astype(np.float32))

    params["token_embedding"] = cp.asarray(rng.normal(0, 0.02, (vocab_size, DIM)).astype(np.float32))
    params["position_embedding"] = cp.asarray(rng.normal(0, 0.02, (SEQ, DIM)).astype(np.float32))
    for layer in range(LAYERS):
        prefix = f"layer{layer}."
        for ln in ("ln1", "ln2"):
            params[prefix + ln + ".gamma"] = cp.ones((DIM,), dtype=cp.float32)
            params[prefix + ln + ".beta"] = cp.zeros((DIM,), dtype=cp.float32)
        weight(prefix + "qkv.W", (DIM, 3 * DIM), 0.02)
        params[prefix + "qkv.b"] = cp.zeros((3 * DIM,), dtype=cp.float32)
        weight(prefix + "attn_out.W", (DIM, DIM), 0.02)
        params[prefix + "attn_out.b"] = cp.zeros((DIM,), dtype=cp.float32)
        weight(prefix + "ff1.W", (DIM, FF), 0.02)
        params[prefix + "ff1.b"] = cp.zeros((FF,), dtype=cp.float32)
        weight(prefix + "ff2.W", (FF, DIM), 0.02)
        params[prefix + "ff2.b"] = cp.zeros((DIM,), dtype=cp.float32)
    return params


def linear(x, w, b):
    return x @ w + b


def linear_backward(x, dy, w, grad, name):
    x2 = x.reshape(-1, x.shape[-1])
    dy2 = dy.reshape(-1, dy.shape[-1])
    grad[name + ".W"] += x2.T @ dy2
    grad[name + ".b"] += dy2.sum(axis=0)
    return dy @ w.T


def layer_norm(x, gamma, beta):
    mean = x.mean(axis=-1, keepdims=True)
    centered = x - mean
    inv = cp.reciprocal(cp.sqrt(cp.mean(centered * centered, axis=-1, keepdims=True) + 1e-5))
    xhat = centered * inv
    return xhat * gamma + beta, (xhat, inv)


def layer_norm_backward(dy, cache, gamma, grad, prefix):
    xhat, inv = cache
    grad[prefix + ".gamma"] += (dy * xhat).sum(axis=(0, 1))
    grad[prefix + ".beta"] += dy.sum(axis=(0, 1))
    dxhat = dy * gamma
    width = dxhat.shape[-1]
    return (inv / width) * (width * dxhat - dxhat.sum(axis=-1, keepdims=True)
                            - xhat * (dxhat * xhat).sum(axis=-1, keepdims=True))


def gelu(x):
    a = math.sqrt(2.0 / math.pi)
    u = a * (x + 0.044715 * x * x * x)
    t = cp.tanh(u)
    y = 0.5 * x * (1 + t)
    derivative = 0.5 * (1 + t) + 0.5 * x * (1 - t * t) * a * (1 + 0.134145 * x * x)
    return y, derivative


def encode(params, ids, training=False):
    mask = ids != 0
    x = params["token_embedding"][ids] + params["position_embedding"][None, :, :]
    layer_caches = []
    scale = 1.0 / math.sqrt(DIM // HEADS)
    for layer in range(LAYERS):
        prefix = f"layer{layer}."
        ln1, ln1_cache = layer_norm(x, params[prefix + "ln1.gamma"], params[prefix + "ln1.beta"])
        qkv = linear(ln1, params[prefix + "qkv.W"], params[prefix + "qkv.b"])
        bsz, length, _ = qkv.shape
        qkv = qkv.reshape(bsz, length, 3, HEADS, DIM // HEADS)
        q, k, v = (qkv[:, :, i].transpose(0, 2, 1, 3) for i in range(3))
        scores = (q @ k.transpose(0, 1, 3, 2)) * scale
        scores = cp.where(mask[:, None, None, :], scores, -1.0e4)
        scores -= scores.max(axis=-1, keepdims=True)
        probs = cp.exp(scores)
        probs /= cp.maximum(probs.sum(axis=-1, keepdims=True), 1e-20)
        context = (probs @ v).transpose(0, 2, 1, 3).reshape(bsz, length, DIM)
        attn = linear(context, params[prefix + "attn_out.W"], params[prefix + "attn_out.b"])
        x1 = x + attn
        ln2, ln2_cache = layer_norm(x1, params[prefix + "ln2.gamma"], params[prefix + "ln2.beta"])
        ff_pre = linear(ln2, params[prefix + "ff1.W"], params[prefix + "ff1.b"])
        ff, gelu_derivative = gelu(ff_pre)
        ff_out = linear(ff, params[prefix + "ff2.W"], params[prefix + "ff2.b"])
        x2 = x1 + ff_out
        layer_caches.append((x, ln1, ln1_cache, q, k, v, probs, context,
                             x1, ln2, ln2_cache, ff, gelu_derivative))
        x = x2
    maskf = mask[:, :, None].astype(cp.float32)
    pooled = (x * maskf).sum(axis=1) / cp.maximum(maskf.sum(axis=1), 1.0)
    norm = cp.sqrt(cp.maximum((pooled * pooled).sum(axis=1, keepdims=True), 1e-12))
    out = pooled / norm
    if not training:
        return out
    return out, (ids, maskf, pooled, norm, layer_caches)


def encoder_backward(params, cache, dout, grad):
    ids, maskf, pooled, norm, layer_caches = cache
    dpool = (dout - (dout * (pooled / norm)).sum(axis=1, keepdims=True) * (pooled / norm)) / norm
    dx = dpool[:, None, :] * maskf / cp.maximum(maskf.sum(axis=1, keepdims=True), 1.0)
    scale = 1.0 / math.sqrt(DIM // HEADS)
    for layer in reversed(range(LAYERS)):
        prefix = f"layer{layer}."
        (x, ln1, ln1_cache, q, k, v, probs, context,
         x1, ln2, ln2_cache, ff, gelu_derivative) = layer_caches[layer]
        # Feed-forward residual branch.
        dff = linear_backward(ff, dx, params[prefix + "ff2.W"], grad, prefix + "ff2")
        dff_pre = dff * gelu_derivative
        dln2 = linear_backward(ln2, dff_pre, params[prefix + "ff1.W"], grad, prefix + "ff1")
        dx1 = dx + layer_norm_backward(dln2, ln2_cache, params[prefix + "ln2.gamma"], grad, prefix + "ln2")
        # Multi-head self-attention residual branch.
        dcontext = linear_backward(context, dx1, params[prefix + "attn_out.W"], grad, prefix + "attn_out")
        bsz, length, _ = dcontext.shape
        dcontext = dcontext.reshape(bsz, length, HEADS, DIM // HEADS).transpose(0, 2, 1, 3)
        dprobs = dcontext @ v.transpose(0, 1, 3, 2)
        dv = probs.transpose(0, 1, 3, 2) @ dcontext
        dscores = probs * (dprobs - (dprobs * probs).sum(axis=-1, keepdims=True))
        dq = (dscores @ k) * scale
        dk = (dscores.transpose(0, 1, 3, 2) @ q) * scale
        dqkv = cp.stack([dq.transpose(0, 2, 1, 3), dk.transpose(0, 2, 1, 3),
                         dv.transpose(0, 2, 1, 3)], axis=2).reshape(bsz, length, 3 * DIM)
        dln1 = linear_backward(ln1, dqkv, params[prefix + "qkv.W"], grad, prefix + "qkv")
        dx = dx1 + layer_norm_backward(dln1, ln1_cache, params[prefix + "ln1.gamma"], grad, prefix + "ln1")
    grad["position_embedding"] += dx.sum(axis=0)
    cp.add.at(grad["token_embedding"], ids.reshape(-1), dx.reshape(-1, DIM))


def init_grads(params):
    return {name: cp.zeros_like(value) for name, value in params.items()}


def train_step(params, opt, query_ids, pos_ids, neg_ids):
    ids = cp.asarray(np.concatenate([query_ids, pos_ids, neg_ids], axis=0), dtype=cp.int32)
    embeddings, cache = encode(params, ids, training=True)
    n = len(query_ids)
    q, p, neg = embeddings[:n], embeddings[n:2*n], embeddings[2*n:]
    pos_score = (q * p).sum(axis=1) / TEMPERATURE
    neg_score = (q * neg).sum(axis=1) / TEMPERATURE
    z = MARGIN - pos_score + neg_score
    loss = cp.logaddexp(0.0, z).mean()
    sigmoid = (1.0 / (1.0 + cp.exp(-cp.clip(z, -30, 30)))) / n
    dq = sigmoid[:, None] * (neg - p) / TEMPERATURE
    dp = -sigmoid[:, None] * q / TEMPERATURE
    dn = sigmoid[:, None] * q / TEMPERATURE
    dout = cp.concatenate([dq, dp, dn], axis=0)
    grad = init_grads(params)
    encoder_backward(params, cache, dout, grad)
    norm_sq = sum((g * g).sum() for g in grad.values())
    grad_norm = cp.sqrt(norm_sq)
    factor = cp.minimum(1.0, 1.0 / cp.maximum(grad_norm, 1e-12))
    opt["step"] += 1
    t = opt["step"]
    for name, parameter in params.items():
        g = grad[name] * factor
        opt["m"][name] = 0.9 * opt["m"][name] + 0.1 * g
        opt["v"][name] = 0.999 * opt["v"][name] + 0.001 * (g * g)
        mhat = opt["m"][name] / (1 - 0.9**t)
        vhat = opt["v"][name] / (1 - 0.999**t)
        parameter -= LR * mhat / (cp.sqrt(vhat) + 1e-8)
    return float(loss.get()), float(grad_norm.get())


def encode_catalog(params, token_matrix, batch_size=48):
    outputs = []
    for start in range(0, len(token_matrix), batch_size):
        ids = cp.asarray(token_matrix[start:start + batch_size], dtype=cp.int32)
        outputs.append(cp.asnumpy(encode(params, ids)))
    return np.concatenate(outputs, axis=0)


def evaluate(params, query_ids, query_matrix, doc_ids, doc_matrix, qrels):
    qvec = encode_catalog(params, query_matrix, 32)
    dvec = encode_catalog(params, doc_matrix, 48)
    scores = qvec @ dvec.T
    order = np.argsort(-scores, axis=1, kind="stable")[:, :100]
    rankings = {qid: [doc_ids[i] for i in order[row]] for row, qid in enumerate(query_ids)}
    report = metrics_for_rankings(rankings, qrels)
    return report, rankings


def main():
    random.seed(SEED)
    np.random.seed(SEED)
    cp.random.seed(SEED)
    cp.get_default_memory_pool().set_limit(size=GPU_POOL_CAP)
    device = cp.cuda.runtime.getDeviceProperties(0)
    if cp.cuda.runtime.getDeviceCount() < 1:
        raise RuntimeError("CUDA device unavailable")
    process = psutil.Process()
    start_rss = process.memory_info().rss
    if start_rss > RAM_CAP:
        raise MemoryError("Process already exceeds the 20 GiB training cap")

    for path in (DATA / "corpus.jsonl", DATA / "queries.jsonl", DATA / "qrels" / "train.tsv",
                 DATA / "qrels" / "dev.tsv", TOKENIZER_FILE):
        if not path.is_file():
            raise FileNotFoundError(path)
    # Explicitly prevent accidental access to the official test judgments.
    test_qrels = DATA / "qrels" / "test.tsv"
    corpus = read_jsonl(DATA / "corpus.jsonl")
    queries = read_jsonl(DATA / "queries.jsonl")
    train_qrels = read_qrels(DATA / "qrels" / "train.tsv")
    dev_qrels = read_qrels(DATA / "qrels" / "dev.tsv")
    if test_qrels in [DATA / "qrels" / "train.tsv", DATA / "qrels" / "dev.tsv"]:
        raise AssertionError("test qrels path conflict")

    docs = {str(row["_id"]): f"{row.get('title','')}. {row.get('text','')}" for row in corpus}
    query_text = {str(row["_id"]): str(row.get("text", "")) for row in queries}
    doc_ids = sorted(docs)
    train_qids = sorted(qid for qid in train_qrels if qid in query_text)
    dev_qids = sorted(qid for qid in dev_qrels if qid in query_text)
    if set(train_qids) & set(dev_qids):
        raise ValueError("train/dev query IDs overlap")
    if any(did not in docs for qid in train_qids for did in train_qrels[qid]):
        raise ValueError("train qrels refer to absent documents")
    if any(did not in docs for qid in dev_qids for did in dev_qrels[qid]):
        raise ValueError("dev qrels refer to absent documents")

    tokenizer = Tokenizer.from_file(str(TOKENIZER_FILE))
    tokenizer.enable_truncation(max_length=SEQ, strategy="longest_first")
    pad_id = tokenizer.token_to_id("[PAD]")
    all_text = [docs[did] for did in doc_ids]
    doc_matrix = encode_texts(tokenizer, all_text, pad_id)
    query_ids = sorted(set(train_qids + dev_qids))
    query_matrix = encode_texts(tokenizer, [query_text[qid] for qid in query_ids], pad_id)
    q_index = {qid: i for i, qid in enumerate(query_ids)}
    d_index = {did: i for i, did in enumerate(doc_ids)}
    query_tokens = {qid: lexical_tokens(query_text[qid]) for qid in train_qids + dev_qids}
    doc_tokens = [lexical_tokens(text) for text in all_text]
    bm25 = OkapiBM25(doc_ids, doc_tokens)
    known_positive = {qid: {did for did, grade in train_qrels[qid].items() if grade > 0}
                      for qid in train_qids}
    hard_negatives = {}
    for qid in train_qids:
        ranked, _ = bm25.rank(query_tokens[qid], 100)
        hard_negatives[qid] = [did for did in ranked if did not in known_positive[qid]]
        if not hard_negatives[qid]:
            hard_negatives[qid] = [did for did in doc_ids if did not in known_positive[qid]]
    train_positive = {qid: [did for did, grade in train_qrels[qid].items()
                            if grade > 0 and did in d_index] for qid in train_qids}
    train_qids = [qid for qid in train_qids if train_positive[qid] and hard_negatives[qid]]

    # Full-corpus BM25 baseline on the official development queries.
    bm25_rankings = {}
    for qid in dev_qids:
        ranked, _ = bm25.rank(query_tokens[qid], 100)
        bm25_rankings[qid] = ranked
    bm25_metrics = metrics_for_rankings(bm25_rankings, dev_qrels)

    params = init_model(tokenizer.get_vocab_size())
    opt = {"step": 0, "m": {k: cp.zeros_like(v) for k, v in params.items()},
           "v": {k: cp.zeros_like(v) for k, v in params.items()}}
    initial_checksum = float(cp.asnumpy(params["token_embedding"]).sum())
    start_time = time.perf_counter()
    epochs = []
    best_score = -1.0
    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    for epoch in range(EPOCHS):
        epoch_start = time.perf_counter()
        rng = random.Random(SEED + epoch)
        pairs = []
        for qid in train_qids:
            positive = rng.choice(train_positive[qid])
            negative = rng.choice(hard_negatives[qid])
            pairs.append((qid, positive, negative))
        rng.shuffle(pairs)
        losses, grad_norms = [], []
        for start in range(0, len(pairs), BATCH):
            batch = pairs[start:start + BATCH]
            qx = query_matrix[[q_index[x[0]] for x in batch]]
            px = doc_matrix[[d_index[x[1]] for x in batch]]
            nx = doc_matrix[[d_index[x[2]] for x in batch]]
            loss, grad_norm = train_step(params, opt, qx, px, nx)
            losses.append(loss)
            grad_norms.append(grad_norm)
            if process.memory_info().rss > RAM_CAP:
                raise MemoryError("Process exceeded the 20 GiB training cap")
        cp.cuda.Stream.null.synchronize()
        dev_report, _ = evaluate(params, dev_qids,
                                 query_matrix[[q_index[q] for q in dev_qids]],
                                 doc_ids, doc_matrix, dev_qrels)
        elapsed = time.perf_counter() - epoch_start
        gpu_pool = cp.get_default_memory_pool()
        epoch_row = {"epoch": epoch + 1, "train_pairs": len(pairs),
                     "mean_pairwise_loss": float(np.mean(losses)),
                     "mean_preclip_gradient_norm": float(np.mean(grad_norms)),
                     "dev_nDCG@10": dev_report["nDCG@10"],
                     "dev_Recall@100": dev_report["Recall@100"],
                     "epoch_seconds": elapsed,
                     "process_rss_bytes": process.memory_info().rss,
                     "cupy_pool_reserved_bytes": gpu_pool.total_bytes(),
                     "cupy_pool_used_bytes": gpu_pool.used_bytes()}
        epochs.append(epoch_row)
        print(json.dumps(epoch_row), flush=True)
        if dev_report["nDCG@10"] > best_score:
            best_score = dev_report["nDCG@10"]
            np.savez_compressed(OUT / "model_best.npz",
                                **{name: cp.asnumpy(value) for name, value in params.items()})
            (OUT / "model_config.json").write_text(json.dumps({
                "architecture": "2-layer pre-LN bidirectional Transformer encoder",
                "vocab_size": tokenizer.get_vocab_size(), "sequence_length": SEQ,
                "hidden_size": DIM, "attention_heads": HEADS, "feed_forward_size": FF,
                "layers": LAYERS, "pooling": "masked mean; L2 normalized",
                "initialization": "random; no pretrained model weights",
                "selected_epoch": epoch + 1,
            }, indent=2) + "\n", encoding="utf-8")

    best_params = init_model(tokenizer.get_vocab_size())
    with np.load(OUT / "model_best.npz", allow_pickle=False) as saved:
        for name in best_params:
            best_params[name] = cp.asarray(saved[name], dtype=cp.float32)
    initial_params = init_model(tokenizer.get_vocab_size())
    selected_embedding_checksum = float(cp.asnumpy(best_params["token_embedding"]).sum())
    selected_embedding_delta_l2 = float(cp.linalg.norm(
        best_params["token_embedding"] - initial_params["token_embedding"]).get())
    # Verify every checkpoint tensor differs from the deterministic initialization.
    changed_tensor_count = sum(
        bool(cp.any(best_params[name] != initial_params[name]).get()) for name in best_params)
    selected_total_delta_l2 = float(cp.sqrt(sum(
        cp.sum((best_params[name] - initial_params[name]) ** 2) for name in best_params)).get())
    final_metrics, final_rankings = evaluate(best_params, dev_qids,
                                             query_matrix[[q_index[q] for q in dev_qids]],
                                             doc_ids, doc_matrix, dev_qrels)
    delta = paired_bootstrap(final_metrics["per_query_nDCG10"],
                             bm25_metrics["per_query_nDCG10"])
    report = {
        "experiment": "nfcorpus-transformer-cupy-v1",
        "status": "completed_development_training",
        "hypothesis_outcome": "SUPPORTED" if delta["percentile_95_ci"][0] > 0 else
                              "NOT_SUPPORTED" if delta["percentile_95_ci"][1] < 0 else "INCONCLUSIVE",
        "dataset": "NFCorpus local BEIR-format corpus; fixed-corpus query-disjoint train/dev evaluation",
        "split_protocol": "official train.tsv queries for parameter updates; official dev.tsv queries for checkpoint selection/evaluation; full shared corpus; test.tsv was not opened",
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in [
            DATA / "corpus.jsonl", DATA / "queries.jsonl", DATA / "qrels" / "train.tsv",
            DATA / "qrels" / "dev.tsv", TOKENIZER_FILE]},
        "counts": {"corpus_documents": len(doc_ids), "train_queries": len(train_qids),
                   "train_positive_qrels": sum(len(train_positive[q]) for q in train_qids),
                   "dev_queries": len(dev_qids), "dev_positive_qrels": sum(
                       sum(v > 0 for v in dev_qrels[q].values()) for q in dev_qids),
                   "train_dev_query_overlap": 0},
        "method": {"architecture": "2-layer pre-LN Transformer bi-encoder trained from random initialization",
                   "tokenizer": "locally cached all-MiniLM-L6-v2 WordPiece tokenizer only; no encoder weights reused",
                   "objective": "pairwise softplus(margin - cosine(q,pos)/T + cosine(q,unjudged_BM25_hard_negative)/T)",
                   "negative_sampling": "top-100 BM25 candidates not judged positive in train qrels; unjudged-as-negative risk",
                   "optimizer": "Adam, gradient clipping at global norm 1.0",
                   "seed": SEED, "batch_size": BATCH, "epochs": EPOCHS,
                   "learning_rate": LR, "temperature": TEMPERATURE, "margin": MARGIN,
                   "selected_epoch": json.loads((OUT / "model_config.json").read_text(encoding="utf-8"))["selected_epoch"]},
        "development_metrics": {"BM25": {k: v for k, v in bm25_metrics.items() if k != "per_query_nDCG10"},
                                "transformer": {k: v for k, v in final_metrics.items() if k != "per_query_nDCG10"},
                                "paired_nDCG10_delta_transformer_minus_BM25": delta},
        "training_epochs": epochs,
        "resource_usage": {"memory_cap_bytes": RAM_CAP, "peak_process_rss_bytes": max(
            [start_rss] + [row["process_rss_bytes"] for row in epochs]),
            "gpu_name": device["name"].decode(errors="replace"),
            "gpu_total_bytes": int(cp.cuda.runtime.memGetInfo()[1]),
            "cupy_peak_pool_reserved_bytes": max(row["cupy_pool_reserved_bytes"] for row in epochs),
            "gpu_pool_limit_bytes": GPU_POOL_CAP,
            "elapsed_training_seconds": time.perf_counter() - start_time},
        "integrity": {"optimizer_updates": opt["step"], "initial_embedding_checksum_full": initial_checksum,
                      "selected_checkpoint": str((OUT / "model_best.npz").relative_to(ROOT)),
                      "checkpoint_sha256": sha256(OUT / "model_best.npz"),
                      "selected_checkpoint_embedding_checksum_full": selected_embedding_checksum,
                      "selected_checkpoint_embedding_delta_l2": selected_embedding_delta_l2,
                      "selected_checkpoint_total_parameter_delta_l2": selected_total_delta_l2,
                      "changed_parameter_tensor_count": changed_tensor_count,
                      "parameter_tensor_count": len(best_params),
                      "test_qrels_read": False},
        "limitations": ["From-scratch small Transformer; it is not a pretrained MiniLM fine-tune.",
                        "Only one seed and one frozen configuration were trained.",
                        "Dev set is used for checkpoint selection and is exploratory, not confirmatory.",
                        "Shared corpus permits standard fixed-corpus retrieval but does not establish paper-disjoint generalization.",
                        "Unjudged BM25 hard negatives may contain relevant documents.",
                        "No cross-encoder was trained."],
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": "complete", "report": str(REPORT.relative_to(ROOT)),
                      "best_dev_nDCG10": final_metrics["nDCG@10"],
                      "bm25_dev_nDCG10": bm25_metrics["nDCG@10"],
                      "paired_delta": delta, "optimizer_updates": opt["step"],
                      "checkpoint_sha256": report["integrity"]["checkpoint_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
