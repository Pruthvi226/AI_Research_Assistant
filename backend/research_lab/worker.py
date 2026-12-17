"""Dedicated local worker: leased jobs and transactional batch checkpoints."""
from __future__ import annotations

from collections import Counter
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sqlite3
import statistics
import sys
import time
import uuid

from research_lab.evaluation import percentile, query_metrics
from research_lab.retrieval import handle, index_payload, ranked_hits
from research_lab.schemas import LabError, canonical_json, canonical_record, checksum, text


def validate_queries(queries):
    if not isinstance(queries, list) or not 1 <= len(queries) <= 100:
        raise LabError("Evaluation requires 1–100 labeled queries.")
    ids = set()
    for query in queries:
        if not isinstance(query, dict):
            raise LabError("Invalid query record.")
        qid = text(query.get("query_id"), "query_id", 100)
        text(query.get("text"), "query text", 4000)
        if qid in ids:
            raise LabError("Duplicate query IDs.")
        ids.add(qid)
        judgments = query.get("judgments")
        if not isinstance(judgments, dict) or not judgments or len(judgments) > 1000:
            raise LabError("Each query needs document relevance judgments.")
        if any(not isinstance(key, str) or type(grade) is not int or not 0 <= grade <= 5 for key, grade in judgments.items()) or not any(judgments.values()):
            raise LabError("Relevance grades must be integers 0–5 with a positive judgment.")
    return queries


class Worker:
    def __init__(self, store, batch_size=128):
        self.store = store
        self.batch_size = batch_size

    def claim(self):
        now, token = time.time(), uuid.uuid4().hex
        with self.store.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM lab_jobs WHERE (status='queued' OR (status='running' AND heartbeat<?)) AND cancel_requested=0 ORDER BY created_at LIMIT 1", (now - 600,)).fetchone()
            if row is None:
                return None
            conn.execute("UPDATE lab_jobs SET status='running',lease_token=?,heartbeat=?,updated_at=? WHERE owner_id=? AND id=?", (token, now, now, row["owner_id"], row["id"]))
            job = dict(row)
            job["lease_token"] = token
            return job

    def guard(self, conn, job):
        row = conn.execute("SELECT * FROM lab_jobs WHERE owner_id=? AND id=?", (job["owner_id"], job["id"])).fetchone()
        if row["lease_token"] != job["lease_token"] or row["status"] != "running":
            raise LabError("Worker lease lost.", "lab_lease_lost", 409)
        if row["cancel_requested"]:
            raise LabError("Canceled.", "lab_canceled", 409)
        conn.execute("UPDATE lab_jobs SET heartbeat=?,updated_at=? WHERE owner_id=? AND id=?", (time.time(), time.time(), job["owner_id"], job["id"]))
        return row

    def import_records(self, job, payload):
        owner, version = job["owner_id"], job["version_id"]
        rows = payload["records"]
        for start in range(job["offset"], len(rows), self.batch_size):
            with self.store.connection() as conn:
                conn.execute("BEGIN IMMEDIATE")
                state = self.guard(conn, job)
                reasons, accepted, rejected = Counter(json.loads(state["reasons_json"])), state["accepted"], state["rejected"]
                for offset, raw in enumerate(rows[start:start + self.batch_size], start):
                    try:
                        record = canonical_record(raw, owner, payload["corpus_id"], version)
                        record["ingested_at"] = job["created_at"]
                        inserted = conn.execute("INSERT INTO records VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING", (owner, version, record["record_id"], record["doi"], record["content_hash"], record["split"], canonical_json(record)))
                        if inserted.rowcount == 0:
                            raise LabError("duplicate_id_doi_or_content")
                        accepted += 1
                    except (LabError, sqlite3.IntegrityError) as exc:
                        reason = str(exc) if isinstance(exc, LabError) else "duplicate_id_doi_or_content"
                        reasons[reason] += 1
                        rejected += 1
                        conn.execute("INSERT INTO lab_import_errors VALUES(?,?,?,?,?)", (owner, version, offset, reason, checksum(raw)))
                conn.execute('UPDATE lab_jobs SET "offset"=?,accepted=?,rejected=?,reasons_json=? WHERE owner_id=? AND id=?', (min(start + self.batch_size, len(rows)), accepted, rejected, canonical_json(dict(reasons)), owner, job["id"]))
        return {"version_id": version, "input_checksum": checksum(rows)}

    def evaluate(self, job, payload):
        queries = validate_queries(payload.get("queries"))
        engine, records, index = handle(self.store, job["owner_id"], job["version_id"])
        record_ids = {r["record_id"] for r in records}
        per_query = []
        for query in queries:
            with self.store.connection() as conn:
                self.guard(conn, job)
            if set(query["judgments"]) - record_ids:
                raise LabError("Judgments reference documents outside this corpus.")
            started = time.perf_counter()
            hits = ranked_hits(engine, records, query["text"], len(records))
            elapsed = (time.perf_counter() - started) * 1000
            ranking = [hit["document_id"] for hit in hits]
            per_query.append({"query_id": query["query_id"], "ranking": ranking,
                              "judgments": query["judgments"], "metrics": query_metrics(ranking, query["judgments"]),
                              "latency_ms": elapsed})
        latencies = [q["latency_ms"] for q in per_query]
        source_root = Path(__file__).resolve().parents[1]
        source_files = [source_root / "embeddings_engine.py", *sorted(Path(__file__).parent.glob("*.py"))]
        code_hash = checksum({str(p.relative_to(source_root)): checksum(p.read_text(encoding="utf-8")) for p in source_files})
        result = {"run_id": job["id"], "dataset_version_id": job["version_id"],
                  "dataset_checksum": index["dataset_checksum"], "variant": "legacy_bm25", "split": payload["split"],
                  "evaluation_unit": "document", "query_checksum": checksum(queries), "code_hash": code_hash,
                  "kind": payload["kind"], "hypothesis": payload["hypothesis"], "seed": 42,
                  "metrics": {key: {"value": statistics.mean(q["metrics"][key] for q in per_query),
                                     "denominator": len(queries), "unit": "fraction", "ci95": None}
                              for key in per_query[0]["metrics"]},
                  "latency_ms": {"p50": percentile(latencies, .5), "p95": percentile(latencies, .95),
                                 "concurrency": 1, "scope": "ranking_only_warm_engine_no_generation"},
                  "corpus_records": len(records), "per_query": per_query, "index": index,
                  "runtime": {"python": sys.version.split()[0], "platform": platform.platform(),
                              "processor": platform.processor(), "numpy": importlib.metadata.version("numpy")},
                  "created_at": time.time(), "limitations": ["Single baseline; no improvement comparison or CI computed.",
                       "Exact duplicate audit only; no near-duplicate audit.", "Pilot results are not official full-benchmark scores."]}
        result["checksum"] = checksum(result)
        return result

    def once(self):
        job = self.claim()
        if job is None:
            return False
        try:
            payload = json.loads(job["payload_json"])
            if job["kind"] == "import":
                result = self.import_records(job, payload)
            elif job["kind"] == "index":
                result = index_payload(self.store, job["owner_id"], job["version_id"])
            elif job["kind"] == "evaluate":
                if payload.get("variants"):
                    if os.environ.get("LAB_RESEARCH_ENABLED") != "1":
                        raise LabError("Enable the optional research worker to evaluate neural variants.")
                    from research_lab.neural import compare_dataset
                    def heartbeat():
                        with self.store.connection() as conn:
                            self.guard(conn, job)
                    result = compare_dataset(self.store, job["owner_id"], job["version_id"], payload["queries"], payload, heartbeat)
                    result.update(run_id=job["id"], hypothesis=payload["hypothesis"])
                    result.pop("checksum", None)
                    result["checksum"] = checksum(result)
                else:
                    result = self.evaluate(job, payload)
            else:
                raise LabError("Unsupported job type.")
            with self.store.connection() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self.guard(conn, job)
                if job["kind"] == "index":
                    conn.execute("INSERT INTO index_manifests VALUES(?,?,?) ON CONFLICT DO NOTHING", (job["owner_id"], job["version_id"], canonical_json(result)))
                if job["kind"] == "evaluate":
                    conn.execute("INSERT INTO experiment_runs VALUES(?,?,?,?,?)", (job["id"], job["owner_id"], job["version_id"], canonical_json(result), time.time()))
                conn.execute("UPDATE lab_jobs SET status='succeeded',result_json=?,updated_at=? WHERE owner_id=? AND id=?", (canonical_json(result), time.time(), job["owner_id"], job["id"]))
        except Exception as exc:
            with self.store.connection() as conn:
                # Never persist document content or internal paths in public errors.
                canceled = isinstance(exc, LabError) and exc.code == "lab_canceled"
                conn.execute("UPDATE lab_jobs SET status=?,error=?,updated_at=? WHERE owner_id=? AND id=? AND lease_token=? AND status='running'", ("canceled" if canceled else "failed", "Canceled." if canceled else "Job failed; validate input or inspect local worker diagnostics.", time.time(), job["owner_id"], job["id"], job["lease_token"]))
            if not isinstance(exc, LabError):
                raise
        return True


def run_worker(database, once=False, drain=False):
    """Process leased Lab jobs against the same initialized database as the API."""
    from pathlib import Path
    from research_lab.storage import LabStore

    from persistence import is_postgres

    if is_postgres(database):
        from database import DBManager
        DBManager(database).verify_schema()
    elif not Path(database).is_file():
        raise ValueError("Database must exist. Use the same storage configuration as the API.")
    worker = Worker(LabStore(database))
    while True:
        worked = worker.once()
        if once or (drain and not worked):
            return
        if not worked:
            time.sleep(1)


if __name__ == "__main__":
    from config import RuntimeConfig

    run_worker(RuntimeConfig.DATABASE_URI)
