"""Read-only lexical handles, always scoped to an owned frozen dataset."""
import json
import time
from types import SimpleNamespace

from embeddings_engine import EmbeddingEngine
from research_lab.schemas import LabError, checksum


def build_engine(records):
    config = SimpleNamespace(USE_SEMANTIC_EMBEDDINGS=False, TOP_K_RESULTS=50)
    engine = EmbeddingEngine(config)
    # Preserve exact B0 scoring and preprocessing; no shared scratch writes.
    engine.create_index([r["title"] + "\n" + r["elements"][0]["text"] for r in records], persist_chunks=False)
    return engine


def index_payload(store, owner, version):
    current = store.version(owner, version)
    if current["state"] != "frozen":
        raise LabError("Dataset is not frozen.", "lab_conflict", 409)
    records = store.records(owner, version)
    build_engine(records)
    return {"schema_version": 1, "dataset_version": version, "dataset_checksum": current["manifest"]["checksum"],
            "records_checksum": checksum(records), "variant": "legacy_bm25", "model": "expanded-bm25",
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
    return build_engine(records), records, manifest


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
