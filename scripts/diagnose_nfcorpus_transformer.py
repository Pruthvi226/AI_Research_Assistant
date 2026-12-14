"""Audit the scratch Transformer and compare cached frozen MiniLM baselines.

Reads only NFCorpus train and dev qrels. It never opens the official test qrels.
The cached models are quantized ONNX inference exports and run on CPU here.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".codex-test"
DATA = LOCAL / "research" / "nfcorpus" / "nfcorpus"
ENCODER = LOCAL / "models" / "all-MiniLM-L6-v2"
CROSS = LOCAL / "models" / "ms-marco-MiniLM-L-6-v2"
SCRATCH = ROOT / "research" / "checkpoints" / "nfcorpus-transformer-cupy-v1"
TRAIN_REPORT = ROOT / "research" / "reports" / "nfcorpus-transformer-cupy-v1.json"
OUT = ROOT / "research" / "reports" / "nfcorpus-transformer-diagnostics-v1.json"
TEMP = ROOT / ".codex-test" / "transformer" / "tmp"
TEMP.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(TEMP)
os.environ["TMP"] = str(TEMP)
os.environ["TMPDIR"] = str(TEMP)
os.environ.setdefault("CUPY_CACHE_DIR", str(LOCAL / "transformer" / "cupy-cache"))

import cupy as cp  # noqa: E402
import numpy as np  # noqa: E402
import onnxruntime as ort  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from retrieval_baselines import OkapiBM25, TfidfCosine  # noqa: E402
from train_nfcorpus_transformer_cupy import (  # noqa: E402
    SEQ, encode, encode_catalog, encode_texts, init_model, metrics_for_rankings,
)

SEED = 20261215
MAX_LEN = 256
CANDIDATE_DEPTH = 50


def digest(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_qrels(path):
    rows = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            rows[str(row["query-id"])][str(row["corpus-id"])] = int(row["score"])
    return dict(rows)


def lex(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def rank_vectors(qvec, dvec, doc_ids):
    scores = qvec @ dvec.T
    idx = np.argsort(-scores, axis=1, kind="stable")[:, :100]
    return {i: [doc_ids[j] for j in idx[i]] for i in range(len(idx))}, scores


def create_session(model_path, threads=4):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = threads
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    started = time.perf_counter()
    session = ort.InferenceSession(str(model_path), sess_options=opts,
                                   providers=["CPUExecutionProvider"])
    return session, (time.perf_counter() - started) * 1000


def encode_onnx(session, tokenizer_path, texts, batch_size=32, max_length=MAX_LEN, pair_inputs=False):
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=max_length)
    tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
    input_names = {x.name for x in session.get_inputs()}
    outputs = []
    started = time.perf_counter()
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        encs = tokenizer.encode_batch(batch)
        feeds = {
            "input_ids": np.asarray([x.ids for x in encs], dtype=np.int64),
            "attention_mask": np.asarray([x.attention_mask for x in encs], dtype=np.int64),
        }
        if "token_type_ids" in input_names:
            feeds["token_type_ids"] = np.asarray([x.type_ids for x in encs], dtype=np.int64)
        values = session.run(None, feeds)[0]
        if pair_inputs:
            outputs.append(np.asarray(values).reshape(-1).astype(np.float32))
        else:
            mask = feeds["attention_mask"].astype(np.float32)[:, :, None]
            pooled = (values * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
            pooled /= np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            outputs.append(pooled.astype(np.float32))
    elapsed = time.perf_counter() - started
    if not outputs:
        return np.empty((0,), np.float32), elapsed
    return np.concatenate(outputs, axis=0), elapsed


def reciprocal_rank_fusion(rank_a, rank_b, qids, doc_ids, k):
    out = {}
    for qid in qids:
        scores = defaultdict(float)
        for rank, did in enumerate(rank_a[qid], 1):
            scores[did] += 1.0 / (k + rank)
        for rank, did in enumerate(rank_b[qid], 1):
            scores[did] += 1.0 / (k + rank)
        out[qid] = sorted(scores, key=lambda d: (-scores[d], d))[:100]
    return out


def score_separation(qvec, dvec, doc_ids, qids, qrels, bm25_rankings):
    d_index = {d: i for i, d in enumerate(doc_ids)}
    pos, neg = [], []
    for i, qid in enumerate(qids):
        relevant = [d for d, grade in qrels[qid].items() if grade > 0 and d in d_index]
        hard = [d for d in bm25_rankings[qid] if d not in set(relevant)][:20]
        if relevant:
            pos.extend((qvec[i] @ dvec[[d_index[d] for d in relevant]].T).tolist())
        if hard:
            neg.extend((qvec[i] @ dvec[[d_index[d] for d in hard]].T).tolist())
    def summary(values):
        return {"count": len(values), "mean": float(np.mean(values)),
                "std": float(np.std(values)), "p05": float(np.quantile(values, .05)),
                "median": float(np.quantile(values, .50)), "p95": float(np.quantile(values, .95))}
    return {"judged_relevant_query_document_pairs": summary(pos),
            "top20_BM25_unjudged_per_query": summary(neg)}


def representation_stats(vectors, seed=SEED):
    rng = np.random.default_rng(seed)
    n = min(20000, vectors.shape[0] * 4)
    a = rng.integers(0, len(vectors), n)
    b = rng.integers(0, len(vectors), n)
    keep = a != b
    pair = np.sum(vectors[a[keep]] * vectors[b[keep]], axis=1)
    axis_std = vectors.std(axis=0)
    return {"vector_norm_mean": float(np.linalg.norm(vectors, axis=1).mean()),
            "random_distinct_doc_pair_cosine_mean": float(pair.mean()),
            "random_distinct_doc_pair_cosine_std": float(pair.std()),
            "embedding_coordinate_std_mean": float(axis_std.mean()),
            "embedding_coordinate_std_min": float(axis_std.min()),
            "coordinates_std_below_1e-3": int(np.sum(axis_std < 1e-3))}


def main():
    cp.get_default_memory_pool().set_limit(size=5 * 1024**3)
    input_paths = [DATA / "corpus.jsonl", DATA / "queries.jsonl",
                   DATA / "qrels" / "train.tsv", DATA / "qrels" / "dev.tsv",
                   ENCODER / "model_quantized.onnx", ENCODER / "tokenizer.json",
                   CROSS / "model_quantized.onnx", CROSS / "tokenizer.json",
                   SCRATCH / "model_best.npz"]
    missing = [str(p) for p in input_paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(missing)

    corpus = read_jsonl(DATA / "corpus.jsonl")
    query_rows = read_jsonl(DATA / "queries.jsonl")
    train_qrels = read_qrels(DATA / "qrels" / "train.tsv")
    dev_qrels = read_qrels(DATA / "qrels" / "dev.tsv")
    qtext = {str(x["_id"]): str(x.get("text", "")) for x in query_rows}
    docs = {str(x["_id"]): f"{x.get('title','')}. {x.get('text','')}" for x in corpus}
    doc_ids = sorted(docs)
    qids = sorted(q for q in dev_qrels if q in qtext)
    doc_texts = [docs[d] for d in doc_ids]
    query_texts = [qtext[q] for q in qids]
    if set(qids) & set(train_qrels):
        raise ValueError("train/dev query overlap detected")

    # Sparse baselines and candidate sets.
    bm25 = OkapiBM25(doc_ids, [lex(x) for x in doc_texts])
    tfidf = TfidfCosine(doc_ids, [lex(x) for x in doc_texts])
    q_tokens = {q: lex(qtext[q]) for q in qids}
    bm25_top = {}
    tfidf_top = {}
    bm25_full_scores = {}
    for q in qids:
        ids, scores = bm25.rank(q_tokens[q], 100)
        bm25_top[q] = ids
        bm25_full_scores[q] = scores
        tfidf_top[q] = tfidf.rank(q_tokens[q], 100)[0]
    bm25_metrics = metrics_for_rankings(bm25_top, dev_qrels)
    tfidf_metrics = metrics_for_rankings(tfidf_top, dev_qrels)

    # Cached pretrained bi-encoder, run on CPU because the local ORT CUDA EP dependencies fail.
    dense_session, dense_load_ms = create_session(ENCODER / "model_quantized.onnx")
    dense_docs, dense_doc_s = encode_onnx(dense_session, ENCODER / "tokenizer.json", doc_texts)
    dense_queries, dense_query_s = encode_onnx(dense_session, ENCODER / "tokenizer.json", query_texts)
    dense_rank_rows, dense_score_mat = rank_vectors(dense_queries, dense_docs, doc_ids)
    dense_rankings = {q: dense_rank_rows[i] for i, q in enumerate(qids)}
    dense_metrics = metrics_for_rankings(dense_rankings, dev_qrels)

    # Development-only RRF sweep. This is model-selection evidence, not confirmation.
    rrf_sweep = {}
    for k in (10, 30, 60, 100):
        fused = reciprocal_rank_fusion(bm25_top, dense_rankings, qids, doc_ids, k)
        rrf_sweep[str(k)] = metrics_for_rankings(fused, dev_qrels)
    best_rrf_k = max(rrf_sweep, key=lambda k: rrf_sweep[k]["nDCG@10"])

    # Cached pretrained cross-encoder reranks BM25's top 50; it remains frozen and CPU-only.
    cross_session, cross_load_ms = create_session(CROSS / "model_quantized.onnx")
    candidate_ids = {q: bm25_top[q][:CANDIDATE_DEPTH] for q in qids}
    pairs = [(qtext[q], docs[d]) for q in qids for d in candidate_ids[q]]
    pair_scores, cross_infer_s = encode_onnx(
        cross_session, CROSS / "tokenizer.json", pairs, batch_size=32, max_length=MAX_LEN, pair_inputs=True)
    cross_rankings = {}
    cursor = 0
    for q in qids:
        ids = candidate_ids[q]
        values = pair_scores[cursor:cursor + len(ids)]
        cursor += len(ids)
        cross_rankings[q] = [ids[i] for i in np.argsort(-values, kind="stable")]
    bm25_50 = {q: candidate_ids[q] for q in qids}
    bm25_50_metrics = metrics_for_rankings(bm25_50, dev_qrels)
    cross_metrics = metrics_for_rankings(cross_rankings, dev_qrels)

    # Re-embed the scratch checkpoint and diagnose collapse and score separation.
    tok = Tokenizer.from_file(str(ENCODER / "tokenizer.json"))
    unk_id = tok.token_to_id("[UNK]")
    tok.no_truncation()
    tok.no_padding()
    raw_encoded_all = tok.encode_batch(doc_texts + query_texts)
    raw_doc_lengths = [len(x.ids) for x in raw_encoded_all[:len(doc_texts)]]
    raw_query_lengths = [len(x.ids) for x in raw_encoded_all[len(doc_texts):]]
    # Count OOV tokens and truncation from untruncated encodings. Truncation
    # must be measured using strict > SEQ, not >= after truncation is applied.
    token_total = sum(len(x.ids) for x in raw_encoded_all)
    unknown_total = sum(sum(i == unk_id for i in x.ids) for x in raw_encoded_all)
    tok.enable_truncation(max_length=SEQ)
    encoded_all = tok.encode_batch(doc_texts + query_texts)
    doc_lengths = [len(x.ids) for x in encoded_all[:len(doc_texts)]]
    query_lengths = [len(x.ids) for x in encoded_all[len(doc_texts):]]
    doc_token_matrix = encode_texts(tok, doc_texts, tok.token_to_id("[PAD]"))
    dev_query_matrix = encode_texts(tok, query_texts, tok.token_to_id("[PAD]"))
    tokenizer_vocab_size = tok.get_vocab_size()
    training_report = json.loads(TRAIN_REPORT.read_text(encoding="utf-8"))
    with np.load(SCRATCH / "model_best.npz", allow_pickle=False) as ckpt:
        scratch_params = {name: cp.asarray(ckpt[name], dtype=cp.float32) for name in ckpt.files}
    scratch_d = encode_catalog(scratch_params, doc_token_matrix, 48)
    scratch_q = encode_catalog(scratch_params, dev_query_matrix, 32)
    scratch_rows, _ = rank_vectors(scratch_q, scratch_d, doc_ids)
    scratch_rankings = {q: scratch_rows[i] for i, q in enumerate(qids)}
    scratch_metrics = metrics_for_rankings(scratch_rankings, dev_qrels)
    scratch_cosines = score_separation(scratch_q, scratch_d, doc_ids, qids, dev_qrels, bm25_top)
    scratch_stats = representation_stats(scratch_d)

    # Query/document token-length profiles under the 96-token scratch limit.
    loss_curve = [{k: row[k] for k in ("epoch", "mean_pairwise_loss", "mean_preclip_gradient_norm",
                                      "dev_nDCG@10", "dev_Recall@100", "epoch_seconds")}
                  for row in training_report["training_epochs"]]
    report = {
        "experiment": "nfcorpus-transformer-diagnostic-and-cached-frozen-baselines-v1",
        "scope": "development only; no official test qrels opened",
        "dataset": {"corpus_documents": len(doc_ids), "train_query_count": len(train_qrels),
                    "dev_query_count": len(qids), "train_dev_query_overlap": 0,
                    "shared_corpus_standard_fixed_corpus": True,
                    "test_qrels_read": False},
        "input_sha256": {str(p.relative_to(ROOT)): digest(p) for p in input_paths},
        "baselines": {
            "BM25_full_corpus": {k: v for k, v in bm25_metrics.items() if k != "per_query_nDCG10"},
            "TFIDF_full_corpus": {k: v for k, v in tfidf_metrics.items() if k != "per_query_nDCG10"},
            "cached_pretrained_all_MiniLM_L6_v2_quantized_ONNX_CPU": {
                **{k: v for k, v in dense_metrics.items() if k != "per_query_nDCG10"},
                "model_parameters_frozen": True, "provider": dense_session.get_providers()[0],
                "model_load_ms": dense_load_ms, "document_encode_seconds": dense_doc_s,
                "query_encode_seconds": dense_query_s, "dimension": int(dense_docs.shape[1]),
                "input_format": "plain query/document text; no E5-style prefix"},
            "dev_tuned_RRF_BM25_plus_frozen_MiniLM": {
                "rrf_k_sweep": {k: {m: v for m, v in met.items() if m != "per_query_nDCG10"}
                                for k, met in rrf_sweep.items()},
                "selected_k_on_dev": int(best_rrf_k),
                "selected_metrics": {k: v for k, v in rrf_sweep[best_rrf_k].items()
                                     if k != "per_query_nDCG10"},
                "selection_status": "exploratory; same dev set used to select k"},
            "BM25_top50_candidate_pool": {k: v for k, v in bm25_50_metrics.items()
                                          if k != "per_query_nDCG10"},
            "cached_pretrained_ms_marco_MiniLM_crossencoder_quantized_ONNX_CPU": {
                **{k: v for k, v in cross_metrics.items() if k != "per_query_nDCG10"},
                "candidate_depth": CANDIDATE_DEPTH, "provider": cross_session.get_providers()[0],
                "model_parameters_frozen": True, "model_load_ms": cross_load_ms,
                "pair_inference_seconds": cross_infer_s,
                "mean_pair_inference_ms_per_query": 1000 * cross_infer_s / max(len(qids), 1),
                "candidate_recall_ceiling_recall100": bm25_50_metrics["Recall@100"]},
            "from_scratch_CuPy_Transformer": {k: v for k, v in scratch_metrics.items()
                                              if k != "per_query_nDCG10"},
        },
        "scratch_model_diagnostics": {
            "training_curve": loss_curve,
            "attention_mask_review": "key-padding mask is applied to attention logits; padded outputs are excluded from masked-mean pooling",
            "query_padding_mask": "padded query positions are not used in pooled outputs; they can attend to valid keys but cannot influence valid token positions",
            "tokenization": {"tokenizer_vocab_size": tokenizer_vocab_size,
                             "unk_token_id": unk_id, "unknown_token_fraction": unknown_total / max(token_total, 1),
                             "documents_truncated_at_96": sum(n > SEQ for n in raw_doc_lengths) / max(len(raw_doc_lengths), 1),
                             "queries_truncated_at_96": sum(n > SEQ for n in raw_query_lengths) / max(len(raw_query_lengths), 1),
                             "document_token_length_p95_untruncated": float(np.quantile(raw_doc_lengths, .95)),
                             "query_token_length_p95_untruncated": float(np.quantile(raw_query_lengths, .95)),
                             "document_token_length_median": float(np.median(raw_doc_lengths)),
                             "query_token_length_median": float(np.median(raw_query_lengths)),
                             "measurement_note": "Lengths and unknown-token rate computed with tokenizer truncation/padding disabled; truncation counts use strict raw length > SEQ."},
            "pooling_and_normalization": "masked mean pooling followed by L2 normalization; output norms verified by representation statistics",
            "representation_statistics": scratch_stats,
            "positive_vs_hard_unjudged_cosine": scratch_cosines,
            "training_pair_construction": {"positive_judgments_available": 110575,
                                            "train_queries": 2590,
                                            "positive_draw_slots": 2590 * 5,
                                            "draws_per_query_per_epoch": 1,
                                            "negative": "random one of BM25 top-100 not judged positive for that train query",
                                            "known_positive_exclusion": True,
                                            "unjudged_false_negative_status": "unmeasured; plausible risk"},
            "interpretation": [
                "Optimization reduced pairwise loss and finite-difference gradients passed, so the main failure is not explained by a detected backward-propagation error.",
                "The scratch encoder starts from random word embeddings and has only 12,950 positive draw slots across 110,575 available positive qrels; limited training signal and absent pretrained representations are the leading explanations.",
                "The 96-token cap truncates long documents and can remove evidence; the measured truncation rate is reported above.",
                "Mean cosine across random distinct document pairs is a direct diagnostic of embedding anisotropy/collapse; interpret it together with retrieval rankings and coordinate variance.",
                "BM25 unjudged hard negatives can be false negatives; their rate cannot be identified from positive-only qrels.",
            ],
        },
        "cost_notes": {"inference_device": "CPUExecutionProvider for cached ONNX models; local CUDA EP dependencies are missing",
                       "not_measured": ["HTTP/API overhead", "index build/hosted serving", "GPU latency for trained scratch checkpoint"]},
        "limitations": ["Dev was used for epoch and RRF-k selection; results are exploratory.",
                        "Frozen ONNX files are quantized inference exports, not trainable checkpoints.",
                        "Model pretraining/source overlap with NFCorpus cannot be fully ruled out; MiniLM model card reports broad sentence-pair pretraining including S2ORC citation pairs.",
                        "No official test qrels were read; no confirmatory claim is made."],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(OUT.relative_to(ROOT)),
                      "frozen_minilm_ndcg10": report["baselines"]["cached_pretrained_all_MiniLM_L6_v2_quantized_ONNX_CPU"]["nDCG@10"],
                      "frozen_crossencoder_ndcg10": report["baselines"]["cached_pretrained_ms_marco_MiniLM_crossencoder_quantized_ONNX_CPU"]["nDCG@10"],
                      "providers": [dense_session.get_providers()[0], cross_session.get_providers()[0]],
                      "scratch_embedding_cosine_mean": scratch_stats["random_distinct_doc_pair_cosine_mean"],
                      "rss_cap": "no training performed"}, indent=2))


if __name__ == "__main__":
    main()
