"""Additive SQLite migration and owner-scoped immutable corpus metadata."""
from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
import time
import uuid

from research_lab.schemas import LabError, canonical_json, checksum, text

SCHEMA = """
CREATE TABLE IF NOT EXISTS lab_schema_versions(version INTEGER PRIMARY KEY, applied_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS corpora(
 id TEXT NOT NULL, owner_id TEXT NOT NULL, name TEXT NOT NULL, created_at REAL NOT NULL,
 PRIMARY KEY(owner_id,id));
CREATE TABLE IF NOT EXISTS dataset_versions(
 id TEXT NOT NULL, owner_id TEXT NOT NULL, corpus_id TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('draft','frozen')), source_json TEXT NOT NULL,
 manifest_json TEXT, created_at REAL NOT NULL,
 PRIMARY KEY(owner_id,id), FOREIGN KEY(owner_id,corpus_id) REFERENCES corpora(owner_id,id));
CREATE TABLE IF NOT EXISTS records(
 owner_id TEXT NOT NULL, version_id TEXT NOT NULL, record_id TEXT NOT NULL,
 doi TEXT NOT NULL, content_hash TEXT NOT NULL, split TEXT NOT NULL, payload_json TEXT NOT NULL,
 PRIMARY KEY(owner_id,version_id,record_id), UNIQUE(owner_id,version_id,content_hash),
 FOREIGN KEY(owner_id,version_id) REFERENCES dataset_versions(owner_id,id));
CREATE UNIQUE INDEX IF NOT EXISTS idx_lab_doi ON records(owner_id,version_id,doi) WHERE doi != '';
CREATE TABLE IF NOT EXISTS lab_jobs(
 id TEXT NOT NULL, owner_id TEXT NOT NULL, version_id TEXT NOT NULL, kind TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('queued','running','succeeded','failed','canceled')),
 idempotency_key TEXT NOT NULL, payload_json TEXT NOT NULL, offset INTEGER NOT NULL DEFAULT 0,
 accepted INTEGER NOT NULL DEFAULT 0, rejected INTEGER NOT NULL DEFAULT 0,
 reasons_json TEXT NOT NULL DEFAULT '{}', result_json TEXT, error TEXT,
 heartbeat REAL, lease_token TEXT, cancel_requested INTEGER NOT NULL DEFAULT 0,
 created_at REAL NOT NULL, updated_at REAL NOT NULL,
 PRIMARY KEY(owner_id,id), UNIQUE(owner_id,kind,idempotency_key),
 FOREIGN KEY(owner_id,version_id) REFERENCES dataset_versions(owner_id,id));
CREATE TABLE IF NOT EXISTS index_manifests(
 owner_id TEXT NOT NULL, version_id TEXT NOT NULL, manifest_json TEXT NOT NULL,
 PRIMARY KEY(owner_id,version_id), FOREIGN KEY(owner_id,version_id) REFERENCES dataset_versions(owner_id,id));
CREATE TABLE IF NOT EXISTS experiment_runs(
 id TEXT NOT NULL, owner_id TEXT NOT NULL, version_id TEXT NOT NULL,
 result_json TEXT NOT NULL, created_at REAL NOT NULL,
 PRIMARY KEY(owner_id,id), FOREIGN KEY(owner_id,version_id) REFERENCES dataset_versions(owner_id,id));
CREATE TABLE IF NOT EXISTS lab_import_errors(
 owner_id TEXT NOT NULL, version_id TEXT NOT NULL, source_offset INTEGER NOT NULL,
 reason TEXT NOT NULL, input_checksum TEXT NOT NULL,
 PRIMARY KEY(owner_id,version_id,source_offset),
 FOREIGN KEY(owner_id,version_id) REFERENCES dataset_versions(owner_id,id));
CREATE TRIGGER IF NOT EXISTS lab_records_frozen_insert BEFORE INSERT ON records
 WHEN (SELECT state FROM dataset_versions WHERE owner_id=NEW.owner_id AND id=NEW.version_id)='frozen'
 BEGIN SELECT RAISE(ABORT,'frozen dataset'); END;
CREATE TRIGGER IF NOT EXISTS lab_records_frozen_update BEFORE UPDATE ON records
 WHEN (SELECT state FROM dataset_versions WHERE owner_id=OLD.owner_id AND id=OLD.version_id)='frozen'
 BEGIN SELECT RAISE(ABORT,'frozen dataset'); END;
CREATE TRIGGER IF NOT EXISTS lab_records_frozen_delete BEFORE DELETE ON records
 WHEN (SELECT state FROM dataset_versions WHERE owner_id=OLD.owner_id AND id=OLD.version_id)='frozen'
 BEGIN SELECT RAISE(ABORT,'frozen dataset'); END;
CREATE TRIGGER IF NOT EXISTS lab_version_immutable BEFORE UPDATE ON dataset_versions
 WHEN OLD.state='frozen' BEGIN SELECT RAISE(ABORT,'frozen dataset'); END;
CREATE TRIGGER IF NOT EXISTS lab_run_immutable BEFORE UPDATE ON experiment_runs
 BEGIN SELECT RAISE(ABORT,'immutable run'); END;
"""


class LabStore:
    def __init__(self, path):
        self.path = str(path)
        with self.connection() as conn:
            conn.executescript("BEGIN IMMEDIATE;" + SCHEMA)
            conn.execute("INSERT OR IGNORE INTO lab_schema_versions VALUES(1,?)", (time.time(),))

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def required(row):
        if row is None:
            raise LabError("Resource not found.", "lab_not_found", 404)
        return dict(row)

    def corpus(self, owner, corpus):
        with self.connection() as conn:
            return self.required(conn.execute("SELECT * FROM corpora WHERE owner_id=? AND id=?", (owner, corpus)).fetchone())

    def create_corpus(self, owner, name):
        name = text(name, "name", 160)
        corpus = {"id": uuid.uuid4().hex, "owner_id": owner, "name": name, "created_at": time.time()}
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT COUNT(*) FROM corpora WHERE owner_id=?", (owner,)).fetchone()[0] >= 20:
                raise LabError("Demo quota: at most 20 corpora per account.", "lab_quota", 429)
            conn.execute("INSERT INTO corpora VALUES(:id,:owner_id,:name,:created_at)", corpus)
        return corpus

    def list_corpora(self, owner, limit=20, offset=0):
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM corpora WHERE owner_id=? ORDER BY created_at DESC,id LIMIT ? OFFSET ?", (owner, limit, offset))
            result = [dict(row) for row in rows]
            for row in result:
                row["versions"] = [dict(v) for v in conn.execute(
                    "SELECT id,state,created_at FROM dataset_versions WHERE owner_id=? AND corpus_id=? ORDER BY created_at DESC", (owner, row["id"]))]
            return result

    def version(self, owner, version, corpus=None):
        with self.connection() as conn:
            row = self.required(conn.execute("SELECT * FROM dataset_versions WHERE owner_id=? AND id=?", (owner, version)).fetchone())
            if corpus is not None and row["corpus_id"] != corpus:
                raise LabError("Resource not found.", "lab_not_found", 404)
            row["source"] = json.loads(row.pop("source_json"))
            manifest_json = row.pop("manifest_json")
            row["manifest"] = json.loads(manifest_json) if manifest_json else None
            row["index_ready"] = conn.execute("SELECT 1 FROM index_manifests WHERE owner_id=? AND version_id=?", (owner, version)).fetchone() is not None
            row["jobs"] = [self.public_job(job) for job in conn.execute(
                "SELECT * FROM lab_jobs WHERE owner_id=? AND version_id=? ORDER BY created_at", (owner, version))]
            return row

    @staticmethod
    def public_job(row):
        value = dict(row)
        return {key: value[key] for key in ("id", "version_id", "kind", "status", "offset", "accepted", "rejected", "error", "created_at", "updated_at", "cancel_requested")} | {
            "reasons": json.loads(value["reasons_json"]),
            "result": json.loads(value["result_json"]) if value["result_json"] else None}

    def job(self, owner, job_id):
        with self.connection() as conn:
            return self.public_job(self.required(conn.execute("SELECT * FROM lab_jobs WHERE owner_id=? AND id=?", (owner, job_id)).fetchone()))

    def enqueue_import(self, owner, corpus, records, source, key):
        self.corpus(owner, corpus)
        if not isinstance(records, list) or not 1 <= len(records) <= 1000:
            raise LabError("Import accepts 1–1000 records per version in demo mode.")
        if not isinstance(source, dict):
            raise LabError("Source metadata is required.")
        source = {name: text(source.get(name), name, 2000) for name in ("url", "revision", "license", "retrieved_at")}
        text(key, "idempotency_key", 100)
        payload = {"records": records, "source": source, "corpus_id": corpus}
        if len(canonical_json(payload).encode()) > 4 * 1024 * 1024:
            raise LabError("Import is limited to 4 MiB.")
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT * FROM lab_jobs WHERE owner_id=? AND kind='import' AND idempotency_key=?", (owner, key)).fetchone()
            if existing:
                if existing["payload_json"] != canonical_json(payload):
                    raise LabError("Idempotency key already used with different input.", "lab_conflict", 409)
                return self.public_job(existing)
            self.check_queue(conn, owner)
            if conn.execute("SELECT COUNT(*) FROM dataset_versions WHERE owner_id=? AND corpus_id=?", (owner, corpus)).fetchone()[0] >= 20:
                raise LabError("Demo quota: at most 20 versions per corpus.", "lab_quota", 429)
            version, job, now = uuid.uuid4().hex, uuid.uuid4().hex, time.time()
            conn.execute("INSERT INTO dataset_versions VALUES(?,?,?,'draft',?,NULL,?)", (version, owner, corpus, canonical_json(source), now))
            self.insert_job(conn, job, owner, version, "import", key, payload, now)
        return self.job(owner, job)

    @staticmethod
    def check_queue(conn, owner):
        count = conn.execute("SELECT COUNT(*) FROM lab_jobs WHERE owner_id=? AND status IN ('queued','running')", (owner,)).fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM lab_jobs WHERE status IN ('queued','running')").fetchone()[0]
        if count >= 5 or total >= 50:
            raise LabError("Lab queue is full; retry after a job finishes.", "lab_queue_full", 429)

    @staticmethod
    def insert_job(conn, job, owner, version, kind, key, payload, now):
        conn.execute("INSERT INTO lab_jobs(id,owner_id,version_id,kind,status,idempotency_key,payload_json,created_at,updated_at) VALUES(?,?,?,?,'queued',?,?,?,?)",
                     (job, owner, version, kind, key, canonical_json(payload), now, now))

    def enqueue(self, owner, version, kind, payload, key):
        current = self.version(owner, version)
        if current["state"] != "frozen":
            raise LabError("Freeze the dataset before indexing or evaluation.", "lab_conflict", 409)
        text(key, "idempotency_key", 100)
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT * FROM lab_jobs WHERE owner_id=? AND kind=? AND idempotency_key=?", (owner, kind, key)).fetchone()
            if existing:
                if existing["payload_json"] != canonical_json(payload) or existing["version_id"] != version:
                    raise LabError("Idempotency key conflicts with existing job.", "lab_conflict", 409)
                return self.public_job(existing)
            self.check_queue(conn, owner)
            job, now = uuid.uuid4().hex, time.time()
            self.insert_job(conn, job, owner, version, kind, key, payload, now)
        return self.job(owner, job)

    def records(self, owner, version):
        self.version(owner, version)
        with self.connection() as conn:
            return [json.loads(row[0]) for row in conn.execute("SELECT payload_json FROM records WHERE owner_id=? AND version_id=? ORDER BY record_id", (owner, version))]

    def freeze(self, owner, version):
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = self.required(conn.execute("SELECT * FROM dataset_versions WHERE owner_id=? AND id=?", (owner, version)).fetchone())
            if row["state"] == "frozen":
                return json.loads(row["manifest_json"])
            jobs = list(conn.execute("SELECT * FROM lab_jobs WHERE owner_id=? AND version_id=? AND kind='import'", (owner, version)))
            if not jobs or any(job["status"] != "succeeded" for job in jobs):
                raise LabError("Import must succeed before freezing.", "lab_conflict", 409)
            records = [json.loads(r[0]) for r in conn.execute("SELECT payload_json FROM records WHERE owner_id=? AND version_id=? ORDER BY record_id", (owner, version))]
            if not records:
                raise LabError("Cannot freeze an empty dataset.", "lab_conflict", 409)
            manifest = {"schema_version": 1, "dataset_version": version, "corpus_id": row["corpus_id"],
                        "source": json.loads(row["source_json"]), "source_records": sum(j["offset"] for j in jobs),
                        "retained_records": len(records), "excluded_records": sum(j["rejected"] for j in jobs),
                        "exclusions": {j["id"]: json.loads(j["reasons_json"]) for j in jobs},
                        "records_checksum": checksum(records),
                        "split_membership_hash": checksum([[r["record_id"], r["split"]] for r in records]),
                        "language_distribution": {lang: sum(r["language"] == lang for r in records) for lang in sorted({r["language"] for r in records})},
                        "domain_distribution": {"unreported": len(records)}, "parser_version": "canonical-json-v1",
                        "preprocessing_version": "legacy-embedding-engine", "access_scope": "private",
                        "resource_limits": {"max_records": 1000, "max_input_bytes": 4194304},
                        "near_duplicate_audit": "not_performed; exact content and DOI duplicates checked",
                        "frozen_at": time.time()}
            manifest["checksum"] = checksum(manifest)
            conn.execute("UPDATE dataset_versions SET state='frozen',manifest_json=? WHERE owner_id=? AND id=?", (canonical_json(manifest), owner, version))
        return manifest

    def cancel(self, owner, job):
        with self.connection() as conn:
            self.required(conn.execute("SELECT id FROM lab_jobs WHERE owner_id=? AND id=?", (owner, job)).fetchone())
            conn.execute("UPDATE lab_jobs SET cancel_requested=1,status=CASE WHEN status='queued' THEN 'canceled' ELSE status END,updated_at=? WHERE owner_id=? AND id=? AND status IN ('queued','running')", (time.time(), owner, job))
        return self.job(owner, job)

    def runs(self, owner, run_id=None):
        with self.connection() as conn:
            if run_id:
                row = self.required(conn.execute("SELECT * FROM experiment_runs WHERE owner_id=? AND id=?", (owner, run_id)).fetchone())
                return json.loads(row["result_json"])
            results = [json.loads(row[0]) for row in conn.execute("SELECT result_json FROM experiment_runs WHERE owner_id=? ORDER BY created_at DESC LIMIT 50", (owner,))]
            for result in results:
                if "per_query" in result:
                    result["query_count"] = len(result.pop("per_query"))
                for variant in result.get("variants", {}).values():
                    variant.pop("per_query", None)
            return results
