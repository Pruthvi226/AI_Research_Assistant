"""Run frozen full-corpus lexical and ONNX retrieval actions without reading qrels."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import random
import subprocess
import statistics
import sys
import time
import platform
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_CUDA_CACHE_DIR = ROOT / ".codex-test" / "cupy-cache"
_CUDA_TEMP_DIR = ROOT / ".codex-test" / "cuda-temp"
_CUDA_CACHE_DIR.mkdir(parents=True, exist_ok=True)
_CUDA_TEMP_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("CUPY_CACHE_DIR", str(_CUDA_CACHE_DIR))
os.environ.setdefault("TMP", str(_CUDA_TEMP_DIR))
os.environ.setdefault("TEMP", str(_CUDA_TEMP_DIR))
tempfile.tempdir = str(_CUDA_TEMP_DIR)

import numpy as np
try:
    import cupy as cp
except ImportError:  # pragma: no cover - optional for CPU-only baselines
    cp = None

sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from embeddings_engine import EmbeddingEngine
from neural_onnx import MiniLMEncoder, MiniLMCrossEncoder
from retrieval_baselines import OkapiBM25, TfidfCosine


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--queries", type=Path, required=True)
    p.add_argument("--splits", type=Path, required=True)
    p.add_argument("--embeddings", type=Path, required=True)
    p.add_argument("--adapter", type=Path)
    p.add_argument("--encoder-model", type=Path, required=True)
    p.add_argument("--encoder-tokenizer", type=Path, required=True)
    p.add_argument("--cross-model", type=Path, required=True)
    p.add_argument("--cross-tokenizer", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--seed", type=int, default=20261214)
    p.add_argument("--mask-query-document", action="store_true",
                   help="Mask a corpus row with the same ID as the query; follows BEIR ArguAna evaluation guidance.")
    p.add_argument("--require-cuda", action="store_true")
    args = p.parse_args()
    docs, queries = read_jsonl(args.corpus), read_jsonl(args.queries)
    doc_ids = [str(row["_id"]) for row in docs]
    doc_texts = [str(row.get("title", "")) + "\n" + str(row.get("text", "")) for row in docs]
    query_ids = [str(row["_id"]) for row in queries]
    query_text = {str(row["_id"]): str(row.get("text", row.get("title", ""))) for row in queries}
    if len(doc_ids) != len(set(doc_ids)) or len(query_ids) != len(set(query_ids)):
        raise ValueError("duplicate document/query IDs")
    split_manifest = json.loads(args.splits.read_text(encoding="utf-8"))
    if split_manifest["corpus_sha256"] != digest(args.corpus) or split_manifest["queries_sha256"] != digest(args.queries):
        raise ValueError("split manifest corpus/query hashes do not match inputs")
    q2group = split_manifest["query_group_id"]
    q2split = {qid: name for name, block in split_manifest["splits"].items()
               for qid in block["query_ids"]}
    if set(query_ids) != set(q2group):
        raise ValueError("split manifest must cover every benchmark query")

    # Full corpus is indexed once and retained for every split.
    lexical_start = time.perf_counter()
    tokenized_docs = [EmbeddingEngine._tokenize(text) for text in doc_texts]
    bm25 = OkapiBM25(doc_ids, tokenized_docs)
    tfidf = TfidfCosine(doc_ids, tokenized_docs)
    engine = EmbeddingEngine()
    engine.create_index(doc_texts, persist_chunks=False)
    lexical_index_ms = (time.perf_counter() - lexical_start) * 1000

    with np.load(args.embeddings, allow_pickle=False) as cached:
        cached_docs = [str(x) for x in cached["document_ids"].tolist()]
        cached_queries = [str(x) for x in cached["query_ids"].tolist()]
        dv = cached["document_vectors"].astype(np.float32)
        qv = cached["query_vectors"].astype(np.float32)
    if cached_docs != doc_ids or cached_queries != query_ids:
        raise ValueError("embedding cache catalog order differs from source")
    encoder = MiniLMEncoder(args.encoder_model, args.encoder_tokenizer, require_cuda=args.require_cuda)
    cross = MiniLMCrossEncoder(args.cross_model, args.cross_tokenizer, require_cuda=args.require_cuda)
    encoder_load_ms, cross_load_ms = encoder.load_ms, cross.load_ms
    weights = None
    if args.adapter:
        with np.load(args.adapter, allow_pickle=False) as data:
            weights = np.exp(np.clip(data["log_dimension_weights"].astype(np.float32), -3, 3))
        if len(weights) != dv.shape[1]:
            raise ValueError("adapter dimension mismatch")
    if args.require_cuda and (cp is None or cp.cuda.runtime.getDeviceCount() < 1):
        raise RuntimeError("CUDA vector ranking requested, but CuPy CUDA device is unavailable")
    dense_index_started = time.perf_counter()
    if cp is not None and "CUDAExecutionProvider" in __import__("onnxruntime").get_available_providers():
        dense_vectors_gpu = cp.asarray(dv)
        adapter_vectors_gpu = None
        if weights is not None:
            adapter_cpu = dv * weights[None, :]
            adapter_cpu /= np.maximum(np.linalg.norm(adapter_cpu, axis=1, keepdims=True), 1e-12)
            adapter_vectors_gpu = cp.asarray(adapter_cpu)
        cp.cuda.Stream.null.synchronize()
    else:
        dense_vectors_gpu = None
        adapter_vectors_gpu = None
    dense_vector_index_ms = (time.perf_counter() - dense_index_started) * 1000
    doc_index = {did: i for i, did in enumerate(doc_ids)}
    query_index = {qid: i for i, qid in enumerate(query_ids)}
    text_by_id = {did: text for did, text in zip(doc_ids, doc_texts)}
    text_ids = {}
    for did, text in zip(doc_ids, doc_texts):
        text_ids.setdefault(text, []).append(did)
    query_tokens = {qid: EmbeddingEngine._tokenize(query_text[qid]) for qid in query_ids}

    def dense_rank(qid, top_k, matrix=None):
        if matrix is not None:
            q_cpu = qv[query_index[qid]]
            if matrix is adapter_vectors_gpu:
                q_cpu = q_cpu * weights
                q_cpu = q_cpu / max(float(np.linalg.norm(q_cpu)), 1e-12)
            q = cp.asarray(q_cpu)
            scores = matrix @ q
            take = min(top_k, len(doc_ids))
            host_scores = cp.asnumpy(scores)
            inds = np.argpartition(-host_scores, min(take - 1, len(doc_ids) - 1))[:take]
            vals = host_scores[inds]
        else:
            scores = dv @ qv[query_index[qid]]
            inds = np.argpartition(-scores, min(top_k - 1, len(doc_ids) - 1))[:top_k]
            vals = scores[inds]
        ordered = sorted(zip(inds.tolist(), vals.tolist()), key=lambda item: (-float(item[1]), doc_ids[int(item[0])]))
        return [doc_ids[int(i)] for i, _ in ordered]

    names = ["scientia_expanded_bm25", "okapi_bm25", "tfidf_cosine", "frozen_minilm",
             "bm25_minilm_rrf", "msmarco_crossencoder_top100"]
    if weights is not None:
        names.append("train_adapted_minilm")
    run_order = []
    latencies = {name: {qid: [] for qid in query_ids} for name in names}
    rankings = {name: {} for name in names}
    rng = random.Random(args.seed)
    candidate_k = 101 if args.mask_query_document else 100
    # Deterministically interleave action order, query order, and repeats.
    for repeat in range(args.repeats):
        action_order = names.copy()
        rng.shuffle(action_order)
        query_order = query_ids.copy()
        rng.shuffle(query_order)
        for name in action_order:
            run_order.append({"repeat": repeat + 1, "action": name})
            for qid in query_order:
                qtext, qt = query_text[qid], query_tokens[qid]
                start = time.perf_counter()
                if name == "scientia_expanded_bm25":
                    result = engine.search(qtext, candidate_k)
                    used = {}
                    ranked = []
                    for chunk, _ in result:
                        offset = used.get(chunk, 0)
                        ranked.append(text_ids[chunk][offset])
                        used[chunk] = offset + 1
                elif name == "okapi_bm25":
                    ranked, _ = bm25.rank(qt, candidate_k)
                elif name == "tfidf_cosine":
                    ranked, _ = tfidf.rank(qt, candidate_k)
                elif name == "frozen_minilm":
                    ranked = dense_rank(qid, candidate_k, dense_vectors_gpu)
                elif name == "train_adapted_minilm":
                    if adapter_vectors_gpu is not None:
                        ranked = dense_rank(qid, candidate_k, adapter_vectors_gpu)
                    else:
                        q = qv[query_index[qid]] * weights
                        q = q / max(float(np.linalg.norm(q)), 1e-12)
                        d = dv * weights
                        dnorm = np.linalg.norm(d, axis=1)
                        scores = (d @ q) / np.maximum(dnorm, 1e-12)
                        ix = np.argpartition(-scores, min(candidate_k - 1, len(scores) - 1))[:candidate_k]
                        ix = sorted(ix.tolist(), key=lambda i: (-float(scores[i]), doc_ids[i]))
                        ranked = [doc_ids[i] for i in ix]
                elif name == "bm25_minilm_rrf":
                    br, _ = bm25.rank(qt, candidate_k)
                    dr = dense_rank(qid, candidate_k, dense_vectors_gpu)
                    rrf = {}
                    for rank, did in enumerate(br, 1): rrf[did] = rrf.get(did, 0) + 1 / (60 + rank)
                    for rank, did in enumerate(dr, 1): rrf[did] = rrf.get(did, 0) + 1 / (60 + rank)
                    ranked = sorted(rrf, key=lambda did: (-rrf[did], did))[:candidate_k]
                else:
                    candidates, _ = bm25.rank(qt, candidate_k)
                    pairs = [(qtext, text_by_id[did]) for did in candidates]
                    scores = cross.predict_pairs(pairs, batch_size=32)
                    ranked = [did for _, did in sorted(zip(scores.tolist(), candidates), key=lambda x: (-x[0], x[1]))]
                if args.mask_query_document and qid in ranked:
                    ranked.remove(qid)
                ranked = ranked[:100]
                elapsed = (time.perf_counter() - start) * 1000
                latencies[name][qid].append(elapsed)
                rankings[name].setdefault(qid, ranked)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(args.output, "wt", encoding="utf-8") as out:
        for qid in query_ids:
            out.write(json.dumps({"query_id": qid, "group_id": q2group[qid], "partition": q2split[qid],
                                  "rankings": {name: rankings[name][qid] for name in names},
                                  "latency_ms": {name: latencies[name][qid] for name in names}},
                                 separators=(",", ":")) + "\n")
    summary = {}
    for name in names:
        vals = [x for qid in query_ids for x in latencies[name][qid]]
        summary[name] = {"mean_ms": statistics.mean(vals), "p50_ms": float(np.percentile(vals, 50)),
                         "p95_ms": float(np.percentile(vals, 95)), "p99_ms": float(np.percentile(vals, 99)),
                         "per_query_mean_ms": statistics.mean(statistics.mean(latencies[name][q]) for q in query_ids)}
    report = {"status": "rankings_and_costs_only_no_qrels_read", "dataset": "ArguAna", "full_corpus_document_count": len(docs),
              "query_count": len(queries), "repeats": args.repeats, "seed": args.seed,
              "query_id_document_masked": args.mask_query_document,
              "split_manifest_sha256": digest(args.splits), "embedding_cache_sha256": digest(args.embeddings),
              "corpus_sha256": digest(args.corpus), "queries_sha256": digest(args.queries),
              "output_sha256": digest(args.output), "lexical_index_construction_ms": lexical_index_ms,
              "dense_encoder_load_ms": encoder_load_ms, "crossencoder_load_ms": cross_load_ms,
              "dense_encoder_execution_provider": encoder.provider,
              "crossencoder_execution_provider": cross.provider,
              "dense_vector_index_execution_provider": "cupy-cuda" if dense_vectors_gpu is not None else "numpy-cpu",
              "dense_vector_index_construction_ms": dense_vector_index_ms,
              "hardware": {"os": platform.platform(), "cpu": platform.processor(),
                           "gpu": subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                                                    "--format=csv,noheader"], capture_output=True, text=True).stdout.strip(),
                           "onnxruntime_providers": __import__("onnxruntime").get_available_providers()},
              "action_order": run_order, "latency": summary, "result_file": str(args.output)}
    args.output.with_suffix(args.output.suffix + ".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "action_order"}, indent=2))


if __name__ == "__main__":
    main()
