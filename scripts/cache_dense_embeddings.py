"""Create pinned MiniLM ONNX document/query embeddings without labels."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from neural_onnx import MiniLMEncoder


def rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--require-cuda", action="store_true")
    args = parser.parse_args()
    generation_started = time.perf_counter()
    docs, query_rows = rows(args.corpus), rows(args.queries)
    doc_ids = [str(row["_id"]) for row in docs]
    query_ids = [str(row["_id"]) for row in query_rows]
    if len(set(doc_ids)) != len(doc_ids) or len(set(query_ids)) != len(query_ids):
        raise ValueError("corpus and query identifiers must be unique")
    doc_texts = [str(row.get("title", "")) + "\n" + str(row.get("text", "")) for row in docs]
    query_texts = [str(row.get("text", row.get("title", ""))) for row in query_rows]
    encoder = MiniLMEncoder(args.model, args.tokenizer, require_cuda=args.require_cuda)
    doc_vectors = encoder.encode_batch(doc_texts, batch_size=32)
    query_vectors = encoder.encode_batch(query_texts, batch_size=32)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, document_ids=np.asarray(doc_ids), query_ids=np.asarray(query_ids),
                        document_vectors=doc_vectors, query_vectors=query_vectors)
    meta = {"model_sha256": digest(args.model), "tokenizer_sha256": digest(args.tokenizer),
            "corpus_sha256": digest(args.corpus), "queries_sha256": digest(args.queries),
            "document_count": len(doc_ids), "query_count": len(query_ids), "dimension": 384,
            "max_length": 256, "pooling": "attention-mask mean pooling; L2 normalized",
            "encoder_load_ms": encoder.load_ms, "output_sha256": digest(args.output)}
    meta["onnx_execution_provider"] = encoder.provider
    meta["dense_embedding_generation_ms"] = (time.perf_counter() - generation_started) * 1000
    meta_path = args.output.with_suffix(args.output.suffix + ".json")
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), **meta}, indent=2))


if __name__ == "__main__":
    main()
