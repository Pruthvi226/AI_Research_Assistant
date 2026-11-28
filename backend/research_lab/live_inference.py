"""Bounded experimental retrieval for an operator-selected staging model."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError
import json
import math
import os
from pathlib import Path
from threading import BoundedSemaphore
from time import perf_counter

from research_lab.model_registry import contained, read_registry, verify_registry

SAFE_MODULES = {
    "sentence_transformers.models.Transformer", "sentence_transformers.models.Pooling",
    "sentence_transformers.models.Normalize", "sentence_transformers.base.modules.transformer.Transformer",
    "sentence_transformers.sentence_transformer.modules.pooling.Pooling",
    "sentence_transformers.sentence_transformer.modules.normalize.Normalize",
}


def configured():
    return os.environ.get("LAB_LIVE_INFERENCE") == "1"


def selection():
    return tuple(os.environ.get(name, "") for name in
                 ("LAB_MODEL_REGISTRY", "LAB_LIVE_MODEL_ID", "LAB_LIVE_MODEL_VERSION"))


def request_deadline():
    try:
        value = float(os.environ.get("LAB_LIVE_TIMEOUT_SECONDS", "15"))
    except ValueError:
        return 15
    return value if 0.1 <= value <= 15 else 15


def load_candidate(registry, model_id, version):
    start = perf_counter()
    row = next((row for row in read_registry(registry)
                if (row["id"], row["version"]) == (model_id, version)), None)
    if row is None:
        raise ValueError("Selected model version is unavailable.")
    verify_registry(registry, selection=(model_id, version))
    directory = contained(registry.parent.resolve(), row["directory"])
    modules = json.loads((directory / "modules.json").read_text())
    if not modules or any(module["type"] not in SAFE_MODULES for module in modules):
        raise ValueError("Unsupported model modules.")
    for module in modules:
        if module["path"]:
            contained(directory, module["path"])
    verified = perf_counter()
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(4)

    imported = perf_counter()
    model = SentenceTransformer(str(directory), device={"cpu": "cpu", "gpu": "cuda"}[row["profile"]],
                                local_files_only=True, trust_remote_code=False,
                                model_kwargs={"use_safetensors": True})
    model.max_seq_length = 128
    loaded = perf_counter()
    probe = model.encode(["Scientia staging readiness check"], normalize_embeddings=True,
                         convert_to_numpy=True, show_progress_bar=False)
    if probe.ndim != 2 or probe.shape[0] != 1 or not probe.shape[1] or not all(math.isfinite(float(x)) for x in probe[0]):
        raise ValueError("Model readiness probe failed.")
    ready = perf_counter()
    timings = {name: (finish - begin) * 1000 for name, begin, finish in (
        ("artifact_verification_ms", start, verified), ("runtime_import_ms", verified, imported),
        ("tokenizer_model_device_ms", imported, loaded), ("first_embedding_ms", loaded, ready))}
    identity = {key: row[key] for key in ("id", "version", "profile", "manifest_sha256")}
    return model, identity, timings


class LiveInference:
    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lab-live")
        self._slot = BoundedSemaphore(1)
        self._loaded = None
        self._key = None
        self._status = (None, {"state": "cold"})
        self._corpus_cache = None

    def _ensure(self, key):
        if self._key == key:
            return self._loaded
        self._loaded = None
        self._key = None
        self._corpus_cache = None
        self._status = (key, {"state": "warming"})
        try:
            self._loaded = load_candidate(Path(key[0]), *key[1:])
        except Exception:
            self._status = (key, {"state": "unavailable"})
            raise
        self._key = key
        _, identity, timing = self._loaded
        self._status = (key, {"state": "ready", "model": identity, "initialization_ms": timing})
        return self._loaded

    def _submit(self, action, *args):
        if not self._slot.acquire(blocking=False):
            return None
        try:
            task = self._executor.submit(action, *args)
        except BaseException:
            self._slot.release()
            raise
        task.add_done_callback(lambda _: self._slot.release())
        return task

    def warm_up(self):
        key = selection()
        if configured() and all(key) and self._status[0] != key:
            self._submit(self._ensure, key)

    def readiness(self):
        if not configured():
            return {"state": "disabled"}
        key = selection()
        if not all(key):
            return {"state": "unavailable"}
        state_key, state = self._status
        return state if state_key == key else {"state": "cold"}

    def _score(self, key, query, records, top_k, corpus_key=None):
        model, identity, _ = self._ensure(key)
        opts = {"batch_size": 8, "normalize_embeddings": True, "convert_to_numpy": True,
                "show_progress_bar": False}
        if corpus_key is not None and self._corpus_cache and self._corpus_cache[0] == corpus_key:
            vectors = self._corpus_cache[1]
        else:
            texts = [(row["title"] + "\n" + row["elements"][0]["text"])[:4000] for row in records]
            vectors = model.encode(texts, **opts)
            if corpus_key is not None:
                self._corpus_cache = (corpus_key, vectors)
        query_vector = model.encode([query], **opts)[0]
        scores = vectors @ query_vector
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

    def retrieve(self, query, records, top_k, timeout=None, corpus_key=None):
        key = selection()
        if not all(key):
            return None, "model_unavailable"
        if len(records) > 128:
            return None, "corpus_limit"
        task = self._submit(self._score, key, query, records, top_k, corpus_key)
        if task is None:
            return None, "model_warming" if self.readiness()["state"] == "warming" else "busy"
        try:
            return task.result(timeout=request_deadline() if timeout is None else timeout), None
        except TimeoutError:
            return None, "timeout"
        except Exception:
            return None, "model_unavailable"
