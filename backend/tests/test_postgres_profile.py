"""Integration tests for an explicitly designated empty PostgreSQL fixture database."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as module
from auth_service import AuthService
from database import DBManager
from research_lab.storage import LabStore
from research_lab.worker import Worker


URL = os.environ.get("SCIENTIA_POSTGRES_TEST_URL")


@unittest.skipUnless(URL, "Requires a dedicated disposable PostgreSQL/pgvector database")
class PostgresProfileTest(unittest.TestCase):
    def test_sqlite_transfer_auth_lab_worker_and_vector_tenant_boundaries(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            private = Path(temp)
            source = DBManager(str(private / "source.db"))
            registration = AuthService(source, 3600)
            owner = registration.register("postgres-owner@example.test", "postgres-fixture-password")
            other = registration.register("postgres-other@example.test", "postgres-fixture-password")
            owner_id = owner["user"]["id"]
            source.save_document("legacy-pdf", "legacy.pdf", "", {"summary": {}}, owner_id,
                                 chunks=["scientific retrieval evidence"])
            old_output = source.save_generated_output("legacy-pdf", "markdown", "fixture", owner_id, content="fixture")
            store = LabStore(source.db_path)
            corpus = store.create_corpus(owner_id, "Verified migration fixture")["id"]
            metadata = {"url": "authored-fixture", "revision": "1", "license": "synthetic", "retrieved_at": "2026-11-29"}
            records = [{"record_id": "lexical", "title": "BM25 evidence", "text": "scientific retrieval evidence",
                        "license": "synthetic", "source_type": "synthetic"}]
            imported = store.enqueue_import(owner_id, corpus, records, metadata, "initial")
            Worker(store).once()
            version = imported["version_id"]
            store.freeze(owner_id, version)

            command = [sys.executable, str(root / "scripts/migrate_sqlite_to_postgres.py"), source.db_path,
                       "--backup", str(private / "backup.db")]
            env = dict(os.environ, DATABASE_URL=URL)
            subprocess.run(command + ["--report", str(private / "first.json")], env=env, check=True)
            subprocess.run(command + ["--reuse-backup", "--report", str(private / "repeat.json")], env=env, check=True)
            self.assertEqual((private / "first.json").read_text(), (private / "repeat.json").read_text())

            postgres = DBManager(URL)
            postgres.verify_schema()
            self.assertGreater(postgres.save_generated_output("legacy-pdf", "markdown", "new", owner_id), old_output)
            self.assertEqual(LabStore(URL).version(owner_id, version)["state"], "frozen")
            with self.assertRaises(RuntimeError):
                with postgres.get_connection() as connection:
                    connection.execute("INSERT INTO settings VALUES (?, ?)", ("rollback_fixture", "unused"))
                    raise RuntimeError("rollback")
            with postgres.get_connection() as connection:
                self.assertIsNone(connection.execute("SELECT value FROM settings WHERE key=?", ("rollback_fixture",)).fetchone())
            owner_headers = {"Authorization": "Bearer " + owner["token"]}
            other_headers = {"Authorization": "Bearer " + other["token"]}
            with (
                patch.object(module, "db", postgres),
                patch.object(module.system_health, "db", postgres),
                patch.object(module.auth_service, "database", postgres),
                patch.dict(os.environ, {"VECTOR_BACKEND": "pgvector"}),
                TestClient(module.app) as client,
            ):
                self.assertEqual("postgresql", client.get("/api/system/readiness").json()["checks"]["database"]["engine"])
                self.assertEqual(200, client.get("/api/documents/legacy-pdf", headers=owner_headers).status_code)
                self.assertEqual(404, client.get("/api/documents/legacy-pdf", headers=other_headers).status_code)
                prefix = "/api/v2/lab"
                result = client.post(prefix + "/retrieve/full-text", headers=owner_headers, json={"query": "scientific evidence"})
                self.assertEqual(200, result.status_code, result.text)
                self.assertEqual("legacy-pdf", result.json()["hits"][0]["document_id"])
                index = client.post(prefix + f"/corpora/{corpus}/versions/{version}/index", headers=owner_headers, json={})
                self.assertEqual(202, index.status_code, index.text)
                self.assertTrue(Worker(LabStore(URL)).once())
                job_id = index.json()["job_id"]
                self.assertEqual("succeeded", client.get(prefix + f"/jobs/{job_id}", headers=owner_headers).json()["job"]["status"])
                options = {"kind": "chunk", "model": "minilm", "model_revision": "pinned"}
                vector = [1.0] + [0.0] * 383
                item = {**options, "source_id": "legacy-chunk", "document_id": "legacy-pdf",
                        "content_checksum": "0" * 64, "embedding": vector}
                path = prefix + "/vectors"
                result = client.post(path, headers=owner_headers, json=item)
                self.assertEqual(201, result.status_code, result.text)
                self.assertEqual(404, client.post(path, headers=other_headers, json=item).status_code)
                self.assertEqual([], client.post(path + "/search", headers=other_headers,
                    json={**options, "embedding": vector}).json()["hits"])
                for method in ("exact", "hnsw"):
                    result = client.post(path + "/search", headers=owner_headers,
                        json={**options, "embedding": vector, "method": method})
                    self.assertEqual(200, result.status_code, result.text)
                    self.assertEqual("legacy-chunk", result.json()["hits"][0]["source_id"])
                wrong_space = client.post(path + "/search", headers=owner_headers,
                    json={**options, "embedding": [1.0, 0.0]})
                self.assertEqual([], wrong_space.json()["hits"])
                deleted = client.post(path + "/delete", headers=owner_headers,
                    json={**options, "source_id": "legacy-chunk", "dimensions": 384})
                self.assertEqual(200, deleted.status_code, deleted.text)
                self.assertEqual([], client.post(path + "/search", headers=owner_headers,
                    json={**options, "embedding": vector}).json()["hits"])
