"""Lightweight optional-model discovery without importing ML runtimes."""
import importlib.util
import os
from pathlib import Path

from research_lab.neural import ENCODER, ENCODER_REVISION, ENCODER_LOCAL, RERANKER, RERANKER_REVISION, RERANKER_LOCAL


def research_capabilities():
    dependencies = all(importlib.util.find_spec(name) is not None for name in ("torch", "sentence_transformers", "faiss"))
    cached = Path(os.environ.get("HF_HOME", Path.home() / ".cache/huggingface")) / "hub" / "models--sentence-transformers--all-MiniLM-L6-v2" / "snapshots" / ENCODER_REVISION
    encoder = (ENCODER_LOCAL / "model.safetensors").is_file() or (cached / "model.safetensors").is_file()
    reranker = (RERANKER_LOCAL / "model.safetensors").is_file()
    enabled = os.environ.get("LAB_RESEARCH_ENABLED") == "1"
    variants = ["legacy_bm25"]
    if enabled and dependencies and encoder:
        variants += ["dense", "rrf"]
        if reranker:
            variants += ["rrf_rerank"]
    return {"enabled": enabled, "variants": variants, "dependencies_present": dependencies,
            "models": [{"name": ENCODER, "revision": ENCODER_REVISION, "weights_present": encoder},
                       {"name": RERANKER, "revision": RERANKER_REVISION, "weights_present": reranker}]}
