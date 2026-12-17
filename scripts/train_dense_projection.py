"""Train a shared diagonal metric adapter on train-only paired retrieval labels."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from retrieval_baselines import OkapiBM25


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_qrels(path):
    rows = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            rows[row["query-id"]][row["corpus-id"]] = float(row["score"])
    return rows


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))


def score_and_gradient(query, document, weights):
    weighted_dot = (query * document) * weights
    q_sq = query * query * weights
    d_sq = document * document * weights
    q_norm = np.sqrt(np.maximum(q_sq.sum(axis=1), 1e-12))
    d_norm = np.sqrt(np.maximum(d_sq.sum(axis=1), 1e-12))
    denominator = q_norm * d_norm
    score = weighted_dot.sum(axis=1) / denominator
    gradient = (weighted_dot / denominator[:, None] - 0.5 * score[:, None] *
                (q_sq / (q_norm * q_norm)[:, None] + d_sq / (d_norm * d_norm)[:, None]))
    return score, gradient


def make_pairs(query_ids, qrels, query_index, doc_index, doc_vectors, bm25, query_tokens,
               seed, max_positives=8, negatives_per_positive=4):
    rng = np.random.default_rng(seed)
    qi, pi, ni = [], [], []
    for qid in query_ids:
        positive = [doc for doc, grade in qrels.get(qid, {}).items() if grade > 0 and doc in doc_index]
        if not positive:
            continue
        positive.sort()
        if len(positive) > max_positives:
            positive = [positive[i] for i in np.linspace(0, len(positive) - 1, max_positives, dtype=int)]
        all_positive = {doc for doc, grade in qrels[qid].items() if grade > 0}
        hard = [doc for doc in bm25.rank(query_tokens[qid], 100)[0] if doc not in all_positive]
        fallback = [doc for doc in doc_index if doc not in all_positive]
        negatives = hard[:max(negatives_per_positive * 2, negatives_per_positive)]
        if len(negatives) < negatives_per_positive:
            pool = fallback if len(fallback) < 500 else rng.choice(fallback, size=500, replace=False).tolist()
            negatives += [doc for doc in pool if doc not in set(negatives)]
        if not negatives:
            continue
        for positive_id in positive:
            chosen = rng.choice(negatives, size=negatives_per_positive,
                                replace=len(negatives) < negatives_per_positive)
            for negative_id in chosen:
                qi.append(query_index[qid])
                pi.append(doc_index[positive_id])
                ni.append(doc_index[str(negative_id)])
    return np.asarray(qi, np.int32), np.asarray(pi, np.int32), np.asarray(ni, np.int32)


def pair_loss(theta, pairs, q_vectors, d_vectors, batch_size=4096):
    qi, pi, ni = pairs
    weights = np.exp(np.clip(theta, -3, 3))
    losses = []
    for start in range(0, len(qi), batch_size):
        sl = slice(start, start + batch_size)
        q = q_vectors[qi[sl]]
        pos = d_vectors[pi[sl]]
        neg = d_vectors[ni[sl]]
        ps, _ = score_and_gradient(q, pos, weights)
        ns, _ = score_and_gradient(q, neg, weights)
        losses.extend(np.logaddexp(0.0, -(ps - ns) / 0.08).tolist())
    return float(np.mean(losses)) if losses else float("inf")


def train(train_pairs, val_pairs, q_vectors, d_vectors, epochs=20, batch_size=512, learning_rate=.025):
    qi, pi, ni = train_pairs
    theta = np.zeros(d_vectors.shape[1], dtype=np.float64)
    m, v, step = np.zeros_like(theta), np.zeros_like(theta), 0
    best_theta, best_loss, best_epoch, bad_epochs = theta.copy(), float("inf"), 0, 0
    rng = np.random.default_rng(314159)
    for epoch in range(1, epochs + 1):
        order = rng.permutation(len(qi))
        weights = np.exp(np.clip(theta, -3, 3))
        for start in range(0, len(order), batch_size):
            batch = order[start:start + batch_size]
            q, pos, neg = q_vectors[qi[batch]], d_vectors[pi[batch]], d_vectors[ni[batch]]
            ps, pg = score_and_gradient(q, pos, weights)
            ns, ng = score_and_gradient(q, neg, weights)
            coeff = -sigmoid(-(ps - ns) / .08) / .08
            gradient = (coeff[:, None] * (pg - ng)).mean(axis=0) + .002 * theta
            step += 1
            m = .9 * m + .1 * gradient
            v = .999 * v + .001 * gradient * gradient
            mhat = m / (1 - .9 ** step)
            vhat = v / (1 - .999 ** step)
            theta -= learning_rate * mhat / (np.sqrt(vhat) + 1e-8)
            theta = np.clip(theta, -3, 3)
            weights = np.exp(theta)
        val_loss = pair_loss(theta, val_pairs, q_vectors, d_vectors)
        if val_loss < best_loss - 1e-5:
            best_loss, best_theta, best_epoch, bad_epochs = val_loss, theta.copy(), epoch, 0
        else:
            bad_epochs += 1
            if bad_epochs >= 5:
                break
    return best_theta.astype(np.float32), {"best_epoch": best_epoch, "validation_pairwise_log_loss": best_loss,
                                           "epochs_run": epoch, "train_pair_count": len(train_pairs[0]),
                                           "validation_pair_count": len(val_pairs[0]),
                                           "learning_rate": learning_rate, "batch_size": batch_size,
                                           "temperature": .08}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--embeddings", type=Path, required=True)
    parser.add_argument("--qrels", type=Path, required=True)
    parser.add_argument("--splits", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with np.load(args.embeddings, allow_pickle=False) as data:
        doc_ids = [str(x) for x in data["document_ids"].tolist()]
        query_ids = [str(x) for x in data["query_ids"].tolist()]
        d_vectors, q_vectors = data["document_vectors"].astype(np.float32), data["query_vectors"].astype(np.float32)
    manifest = json.loads(args.splits.read_text(encoding="utf-8"))
    qrels = read_qrels(args.qrels)
    split_ids = manifest["splits"]
    assigned = {name: set(block["query_ids"]) for name, block in split_ids.items()}
    id_to_index = {qid: i for i, qid in enumerate(query_ids)}
    doc_to_index = {did: i for i, did in enumerate(doc_ids)}
    if set().union(*assigned.values()) != set(qrels) or set(qrels) != set(query_ids):
        raise ValueError("embedding query catalog and globally assigned qrels IDs must match exactly")
    corpus, query_rows = [], []
    with args.corpus.open(encoding="utf-8") as stream:
        corpus = [json.loads(line) for line in stream if line.strip()]
    with args.queries.open(encoding="utf-8") as stream:
        query_rows = [json.loads(line) for line in stream if line.strip()]
    query_text = {str(row["_id"]): str(row.get("text", row.get("title", ""))) for row in query_rows}
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from embeddings_engine import EmbeddingEngine  # noqa: E402
    tokenized_docs = [EmbeddingEngine._tokenize(str(row.get("title", "")) + "\n" + str(row.get("text", "")))
                      for row in corpus]
    tokenized_query = {str(row["_id"]): EmbeddingEngine._tokenize(query_text[str(row["_id"])]) for row in query_rows}
    bm25 = OkapiBM25(doc_ids, tokenized_docs)
    train_qids = sorted(assigned["train"] & set(qrels))
    val_qids = sorted(assigned["validation"] & set(qrels))
    train_pairs = make_pairs(train_qids, qrels, id_to_index, doc_to_index, d_vectors, bm25, tokenized_query, 41)
    val_pairs = make_pairs(val_qids, qrels, id_to_index, doc_to_index, d_vectors, bm25, tokenized_query, 83)
    if not len(train_pairs[0]) or not len(val_pairs[0]):
        raise ValueError("training and validation must each contain positive/hard-negative pairs")
    theta, metrics = train(train_pairs, val_pairs, q_vectors, d_vectors)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, log_dimension_weights=theta)
    result = {"method": "frozen all-MiniLM-L6-v2 with trainable shared diagonal metric adapter",
              "scope": "parameter-efficient dense bi-encoder adaptation; transformer backbone frozen",
              "training_queries": len(train_qids), "validation_queries": len(val_qids),
              "training_group_count": len({manifest["query_group_id"][qid] for qid in train_qids}),
              "validation_group_count": len({manifest["query_group_id"][qid] for qid in val_qids}),
              "validation_used_for": "early stopping by pairwise logistic hard-negative loss",
              "calibration_and_test_labels_used": False,
              "metrics": metrics, "embedding_sha256": sha256(args.embeddings),
              "qrels_sha256": sha256(args.qrels), "split_manifest_sha256": manifest["manifest_sha256"],
              "output_sha256": sha256(args.output), "log_dimension_weights": theta.tolist()}
    args.output.with_suffix(args.output.suffix + ".json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "log_dimension_weights"}, indent=2))


if __name__ == "__main__":
    main()
