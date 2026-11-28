"""Bounded experimental retrieval for an operator-selected staging model."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError
import json
import math
import os
from pathlib import Path
from threading import BoundedSemaphore

from research_lab.model_registry import contained, read_registry, verify_registry

SAFE_MODULES = {
    "sentence_transformers.models.Transformer", "sentence_transformers.models.Pooling",
    "sentence_transformers.models.Normalize", "sentence_transformers.base.modules.transformer.Transformer",
    "sentence_transformers.sentence_transformer.modules.pooling.Pooling",
    "sentence_transformers.sentence_transformer.modules.normalize.Normalize",
}


def configured():
    return os.environ.get("LAB_LIVE_INFERENCE") == "1"


def load_candidate(registry, model_id, version):
    row = next((row for row in read_registry(registry)
                if (row["id"], row["version"]) == (model_id, version)), None)
    if row is None:
        raise ValueError("Selected model version is unavailable.")
    verify_registry(registry)
    directory = contained(registry.parent.resolve(), row["directory"])
    modules = json.loads((directory / "modules.json").read_text())
    if not modules or any(module["type"] not in SAFE_MODULES for module in modules):
        raise ValueError("Unsupported model modules.")
    for module in modules:
        if module["path"]:
            contained(directory, module["path"])
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(4)

    model = SentenceTransformer(str(directory), device={"cpu": "cpu", "gpu": "cuda"}[row["profile"]],
                                local_files_only=True, trust_remote_code=False,
                                model_kwargs={"use_safetensors": True})
    model.max_seq_length = 128
    identity = {key: row[key] for key in ("id", "version", "profile", "manifest_sha256")}
    return model, identity


class LiveInference:
    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lab-live")
        self._slot = BoundedSemaphore(1)
        self._loaded = None
        self._key = None

    def _score(self, key, query, records, top_k):
        if self._key != key:
            self._loaded = None
            self._key = None
            self._loaded = load_candidate(Path(key[0]), *key[1:])
            self._key = key
        model, identity = self._loaded
        texts = [query] + [(row["title"] + "\n" + row["elements"][0]["text"])[:4000] for row in records]
        vectors = model.encode(texts, batch_size=8, normalize_embeddings=True,
                               convert_to_numpy=True, show_progress_bar=False)
        scores = vectors[1:] @ vectors[0]
        if len(scores) != len(records) or not all(math.isfinite(float(value)) for value in scores):
            raise ValueError("Invalid candidate scores.")
        indices = sorted(range(len(scores)), key=lambda i: (-scores[i], records[i]["record_id"]))[:top_k]
        hits = []
        for rank, index in enumerate(indices, 1):
            record = records[index]
            element = record["elements"][0]
            hits.append({"document_id": record["record_id"], "element_id": element["element_id"],
                         "rank": rank, "distance": 1 - float(scores[index]), "title": record["title"],
                         "text": element["text"], "page": element["page"], "source_uri": record["source_uri"],
                         "source_type": record["source_type"], "license": record["license"],
                         "verification_status": "unverified"})
        return hits, identity

    def retrieve(self, query, records, top_k, timeout=15):
        key = tuple(os.environ.get(name, "") for name in
                    ("LAB_MODEL_REGISTRY", "LAB_LIVE_MODEL_ID", "LAB_LIVE_MODEL_VERSION"))
        if not all(key):
            return None, "model_unavailable"
        if len(records) > 128:
            return None, "corpus_limit"
        if not self._slot.acquire(blocking=False):
            return None, "busy"
        try:
            task = self._executor.submit(self._score, key, query, records, top_k)
        except BaseException:
            self._slot.release()
            raise
        task.add_done_callback(lambda _: self._slot.release())
        try:
            return task.result(timeout=timeout), None
        except TimeoutError:
            return None, "timeout"
        except Exception:
            return None, "model_unavailable"
