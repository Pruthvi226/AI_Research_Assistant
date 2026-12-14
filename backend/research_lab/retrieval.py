"""Read-only lexical handles, always scoped to an owned frozen dataset."""
import json
import threading
import time
from collections import OrderedDict
from types import SimpleNamespace

from embeddings_engine import EmbeddingEngine
from research_lab.schemas import LabError, checksum


_ENGINE_CACHE_LIMIT = 4
_ENGINE_CACHE = OrderedDict()
_ENGINE_CACHE_LOCK = threading.RLock()


def build_engine(records):
    config = SimpleNamespace(USE_SEMANTIC_EMBEDDINGS=False, TOP_K_RESULTS=50)
    engine = EmbeddingEngine(config)
    # Preserve exact B0 scoring and preprocessing; no shared scratch writes.
    engine.create_index([r["title"] + "\n" + r["elements"][0]["text"] for r in records], persist_chunks=False)
    return engine


def clear_engine_cache():
    """Clear process-local frozen index cache (primarily for deterministic tests)."""
    with _ENGINE_CACHE_LOCK:
        _ENGINE_CACHE.clear()


def _cached_engine(records, owner, version, dataset_checksum, records_checksum):
    key = (owner, version, dataset_checksum, records_checksum)
    with _ENGINE_CACHE_LOCK:
        engine = _ENGINE_CACHE.get(key)
        if engine is not None:
            _ENGINE_CACHE.move_to_end(key)
            return engine, True
        engine = build_engine(records)
        _ENGINE_CACHE[key] = engine
        _ENGINE_CACHE.move_to_end(key)
        while len(_ENGINE_CACHE) > _ENGINE_CACHE_LIMIT:
            _ENGINE_CACHE.popitem(last=False)
        return engine, False


def index_payload(store, owner, version):
    current = store.version(owner, version)
    if current["state"] != "frozen":
        raise LabError("Dataset is not frozen.", "lab_conflict", 409)
    records = store.records(owner, version)
    records_digest = checksum(records)
    _cached_engine(records, owner, version, current["manifest"]["checksum"], records_digest)
    return {"schema_version": 1, "dataset_version": version, "dataset_checksum": current["manifest"]["checksum"],
            "records_checksum": records_digest, "variant": "legacy_bm25", "model": "expanded-bm25",
            "model_revision": "legacy-embedding-engine", "dimension": None, "metric": "legacy_distance_lower_better",
            "document_ids": [r["record_id"] for r in records], "chunker": "one_record_one_document",
            "index_checksum": checksum([[r["record_id"], r["content_hash"]] for r in records])}


def handle(store, owner, version):
    current = store.version(owner, version)
    with store.connection() as conn:
        row = conn.execute("SELECT manifest_json FROM index_manifests WHERE owner_id=? AND version_id=?", (owner, version)).fetchone()
    if row is None:
        raise LabError("Build this frozen version's index first.", "lab_conflict", 409)
    manifest = json.loads(row[0])
    records = store.records(owner, version)
    if current["state"] != "frozen" or checksum(records) != manifest["records_checksum"] or current["manifest"]["checksum"] != manifest["dataset_checksum"]:
        raise LabError("Index integrity verification failed.", "lab_index_integrity", 409)
    engine, _ = _cached_engine(records, owner, version, manifest["dataset_checksum"], manifest["records_checksum"])
    return engine, records, manifest


def ranked_hits(engine, records, query, top_k):
    by_text = {r["title"] + "\n" + r["elements"][0]["text"]: r for r in records}
    hits = []
    for rank, (chunk, distance) in enumerate(engine.search(query, top_k=top_k), 1):
        record = by_text[chunk]
        element = record["elements"][0]
        hits.append({"document_id": record["record_id"], "element_id": element["element_id"], "rank": rank,
                     "distance": distance, "component_scores": {"legacy_distance": distance},
                     "title": record["title"], "text": element["text"], "page": element["page"],
                     "source_uri": record["source_uri"], "source_type": record["source_type"],
                     "license": record["license"], "verification_status": "unverified"})
    return hits


def retrieve(store, owner, version, query, top_k=10):
    started = time.perf_counter()
    engine, records, manifest = handle(store, owner, version)
    lexical_started = time.perf_counter()
    hits = ranked_hits(engine, records, query, top_k)
    elapsed = (time.perf_counter() - started) * 1000
    return {"hits": hits, "index": manifest, "mode": "legacy_bm25", "generation": False,
            "selected_action": "bm25", "reranking_decision": "not_selected",
            "latency_ms": {"total": elapsed,
                           "stages": {"lexical": (time.perf_counter() - lexical_started) * 1000}}}
