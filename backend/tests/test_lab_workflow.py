from fastapi.testclient import TestClient
"""Real SQLite/Flask worker integration, ownership, immutable artifacts and metrics."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import app as module
from database import DBManager
from research_lab.evaluation import bootstrap_difference, query_metrics
from research_lab.retrieval import retrieve
from research_lab.schemas import LabError
from research_lab.storage import LabStore
from research_lab.worker import Worker

SOURCE = {"url": "authored-test-fixture", "revision": "1", "license": "synthetic", "retrieved_at": "2026-11-28"}


def record(identifier="a", **changes):
    return {"record_id": identifier, "title": f"Document {identifier}", "text": "Lexical retrieval ranks scientific evidence.",
            "license": "synthetic", "source_type": "synthetic", **changes}


class LabWorkflowTest(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2] / ".codex-test" / "backend-tests"
        root.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.path = Path(self.temp.name) / "lab.db"
        self.db = DBManager(str(self.path))
        self.store = LabStore(self.path)

    def tearDown(self):
        import gc
        gc.collect()  # Legacy DBManager connection contexts close on collection.
        self.temp.cleanup()

    def test_registry_verification_and_authenticated_metadata(self):
        from research_lab.model_registry import inventory, sha256, verify_registry

        root = self.path.parent
        directory = root / "model"
        directory.mkdir()
        weights = directory / "model.safetensors"
        weights.write_bytes(b"authored hash fixture")
        artifact_manifest = directory / "training-manifest.json"
        artifact_manifest.write_text(json.dumps({"files": {weights.name: sha256(weights)}}))
        path = root / "registry.json"
        path.write_text(json.dumps({"schema_version": 1, "models": [
            {"id": "fixture", "version": "v1", "profile": "cpu", "directory": "model",
             "manifest_sha256": sha256(artifact_manifest)}
        ]}))
        self.assertEqual(1, verify_registry(path)[0]["verified_files"])
        self.assertEqual("disabled", inventory(None)["state"])
        with patch.object(module, "db", self.db), patch.object(module.auth_service, "database", self.db), patch.dict("os.environ", {"LAB_MODEL_REGISTRY": str(path)}):
            module.auth_rate_limiter._hits.clear()
            client = TestClient(module.app)
            endpoint = "/api/v2/lab/capabilities"
            self.assertEqual(401, client.get(endpoint).status_code)
            login = client.post("/api/auth/register", json={"email": "registry@example.test", "password": "registry-test-password"})
            headers = {"Authorization": "Bearer " + login.json()["token"]}
            response = client.get(endpoint, headers=headers)
            self.assertEqual({"state": "experimental", "models": [{"id": "fixture", "version": "v1", "profile": "cpu"}]},
                             response.json()["model_registry"])
        weights.write_bytes(b"modified fixture")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            verify_registry(path)
        weights.unlink()
        (root / "external.safetensors").write_bytes(b"authored hash fixture")
        try:
            weights.symlink_to(root / "external.safetensors")
        except OSError as error:
            if os.name == "nt" and getattr(error, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege is unavailable")
            raise
        with self.assertRaisesRegex(ValueError, "symlinks"):
            verify_registry(path)

    def test_adaptive_retrieval_endpoint_reports_action_without_unneeded_dense_call(self):
        from research_lab.adaptive import ACTIONS, train_utility_model

        router_path = self.path.parent / "router.json"
        rows = [{"split": "train", "query_id": f"train-{index}", "features": {},
                 "outcomes": {action: {"quality": 1.0 if action == "bm25" else .1,
                                       "cost": 1.0 if action == "bm25" else 100.0}
                              for action in ACTIONS}} for index in range(4)]
        train_utility_model(rows, router_path, lambda_cost=.01)
        with patch.object(module, "db", self.db), patch.object(module.auth_service, "database", self.db), \
                patch.dict("os.environ", {"SCIENTIA_ROUTER_MODEL": str(router_path), "LAB_LIVE_INFERENCE": "0"}):
            module.auth_rate_limiter._hits.clear()
            client = TestClient(module.app)
            account = client.post("/api/auth/register", json={"email": "adaptive@example.test", "password": "adaptive-test-password"}).json()
            headers = {"Authorization": "Bearer " + account["token"]}
            created = client.post("/api/v2/lab/corpora", headers=headers, json={"name": "Adaptive endpoint"}).json()
            corpus = created["corpus"]["id"]
            imported = client.post(f"/api/v2/lab/corpora/{corpus}/imports", headers=headers,
                                   json={"records": [record()], "source": SOURCE, "idempotency_key": "adaptive"}).json()
            version = imported["dataset_version_id"]
            Worker(self.store).once()
            self.assertEqual(200, client.post(f"/api/v2/lab/corpora/{corpus}/versions/{version}/freeze", headers=headers).status_code)
            indexed = client.post(f"/api/v2/lab/corpora/{corpus}/versions/{version}/index", headers=headers)
            self.assertEqual(202, indexed.status_code)
            Worker(self.store).once()
            result = client.post("/api/v2/lab/retrieve", headers=headers,
                                 json={"dataset_version_id": version, "query": "scientific evidence", "variant": "adaptive"})
            self.assertEqual(200, result.status_code, result.text)
            self.assertEqual("bm25", result.json()["requested_action"])
            self.assertEqual("bm25", result.json()["selected_action"])
            self.assertEqual("not_selected", result.json()["reranking_decision"])
            self.assertIsNone(result.json()["fallback_reason"])
    def prepare(self, owner="alice", rows=None):
        corpus = self.store.create_corpus(owner, "Fixture")
        job = self.store.enqueue_import(owner, corpus["id"], rows or [record()], SOURCE, "import:" + corpus["id"])
        Worker(self.store).once()
        return corpus["id"], job["version_id"], job["id"]

    def index(self, owner, version):
        self.store.freeze(owner, version)
        self.store.enqueue(owner, version, "index", {}, "index:" + version)
        Worker(self.store).once()

    def test_quality_quarantine_idempotency_freeze_reload_and_exact_baseline(self):
        corpus = self.store.create_corpus("alice", "Quality")
        rows = [record(), record("duplicate", title="Document a"), record("bad", license="unknown"),
                record("empty", text=""), record("owner", owner_id="mallory")]
        job = self.store.enqueue_import("alice", corpus["id"], rows, SOURCE, "same")
        self.assertEqual(job["id"], self.store.enqueue_import("alice", corpus["id"], rows, SOURCE, "same")["id"])
        with self.assertRaises(LabError):
            self.store.enqueue_import("alice", corpus["id"], [record()], SOURCE, "same")
        Worker(self.store, batch_size=2).once()
        status = self.store.job("alice", job["id"])
        self.assertEqual((1, 4, 5), (status["accepted"], status["rejected"], status["offset"]))
        manifest = self.store.freeze("alice", job["version_id"])
        self.assertEqual(1, manifest["retained_records"])
        self.assertEqual(manifest, self.store.freeze("alice", job["version_id"]))
        self.index("alice", job["version_id"])
        reloaded = LabStore(self.path)
        hits = retrieve(reloaded, "alice", job["version_id"], "scientific evidence")["hits"]
        self.assertEqual("a", hits[0]["document_id"])
        self.assertIsNone(hits[0]["page"])
        # Lab build does not write to the legacy shared scratch file.
        from research_lab.retrieval import build_engine
        engine = build_engine(reloaded.records("alice", job["version_id"]))
        self.assertEqual(engine.search("scientific evidence")[0][1], hits[0]["distance"])

    def test_resume_checkpoint_after_worker_crash_has_no_duplicates(self):
        corpus = self.store.create_corpus("alice", "Crash")
        original = self.store.enqueue_import("alice", corpus["id"], [record("a"), record("b"), record("c")], SOURCE, "resume")
        worker = Worker(self.store, batch_size=1)
        job = worker.claim()
        guard = worker.guard
        count = 0

        def interrupt(conn, claimed):
            nonlocal count
            count += 1
            if count == 2:
                raise RuntimeError("simulated process interruption")
            return guard(conn, claimed)

        with patch.object(worker, "guard", side_effect=interrupt):
            with self.assertRaises(RuntimeError):
                worker.import_records(job, json.loads(job["payload_json"]))
        self.assertEqual(1, self.store.job("alice", job["id"])["offset"])
        with self.store.connection() as conn:
            conn.execute("UPDATE lab_jobs SET heartbeat=? WHERE id=?", (time.time() - 1000, job["id"]))
        Worker(LabStore(self.path), batch_size=1).once()
        finished = self.store.job("alice", original["id"])
        self.assertEqual("succeeded", finished["status"])
        self.assertEqual(3, finished["accepted"])
        self.assertEqual(3, len(self.store.records("alice", original["version_id"])))

    def test_two_owners_cannot_access_versions_jobs_runs_or_retrieval(self):
        _, version, job = self.prepare()
        self.index("alice", version)
        for action in (lambda: self.store.version("bob", version), lambda: self.store.job("bob", job),
                       lambda: retrieve(self.store, "bob", version, "evidence"), lambda: self.store.freeze("bob", version),
                       lambda: self.store.cancel("bob", job), lambda: self.store.runs("bob", "missing")):
            with self.assertRaises(LabError) as caught:
                action()
            self.assertEqual(404, caught.exception.status)
        _, other, _ = self.prepare("bob", [record("b", text="Microscopes image cells.")])
        self.index("bob", other)
        self.assertEqual("a", retrieve(self.store, "alice", version, "evidence")["hits"][0]["document_id"])
        self.assertEqual("b", retrieve(self.store, "bob", other, "cells")["hits"][0]["document_id"])

    def test_frozen_index_cache_reuses_only_matching_owner_version_and_checksums(self):
        import research_lab.retrieval as retrieval_module

        retrieval_module.clear_engine_cache()
        original_build = retrieval_module.build_engine
        with patch.object(retrieval_module, "build_engine", wraps=original_build) as build:
            _, alice_version, _ = self.prepare("alice", [record("alice")])
            self.index("alice", alice_version)
            _, bob_version, _ = self.prepare("bob", [record("bob", text="Cells and microscopy.")])
            self.index("bob", bob_version)
            self.assertEqual(2, build.call_count)
            first = retrieve(self.store, "alice", alice_version, "evidence")
            second = retrieve(self.store, "alice", alice_version, "evidence")
            bob = retrieve(self.store, "bob", bob_version, "cells")
            self.assertEqual(first["hits"], second["hits"])
            self.assertEqual("bob", bob["hits"][0]["document_id"])
            self.assertEqual(2, build.call_count)
        retrieval_module.clear_engine_cache()

    def test_evaluation_persists_actual_rankings_and_cannot_replace_result(self):
        _, version, _ = self.prepare()
        self.index("alice", version)
        payload = {"queries": [{"query_id": "q", "text": "scientific evidence", "judgments": {"a": 1}}],
                   "kind": "fixture", "split": "dev", "hypothesis": "Validate baseline plumbing."}
        job = self.store.enqueue("alice", version, "evaluate", payload, "eval")
        Worker(self.store).once()
        result = LabStore(self.path).runs("alice", job["id"])
        self.assertEqual(1.0, result["metrics"]["ndcg@10"]["value"])
        self.assertEqual(1, result["metrics"]["ndcg@10"]["denominator"])
        self.assertEqual(["a"], result["per_query"][0]["ranking"])
        self.assertGreaterEqual(result["latency_ms"]["p95"], 0)
        self.assertEqual("fixture", result["kind"])
        self.assertIsNone(result["metrics"]["ndcg@10"]["ci95"])
        self.assertFalse(Worker(self.store).once())
        self.assertEqual(result, self.store.runs("alice", job["id"]))

    def test_migration_retains_legacy_records_and_foreign_keys_reject_cross_owner(self):
        self.db.save_document("old", "retained.pdf", "", {"summary": {}}, owner_id="alice", full_text="Keep private data.")
        LabStore(self.path)
        self.assertEqual("retained.pdf", self.db.get_document("old", "alice")["filename"])
        self.assertIsNone(self.db.get_document("old", "bob"))
        corpus = self.store.create_corpus("alice", "FK")
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.connection() as conn:
                conn.execute("INSERT INTO dataset_versions VALUES('bad','bob',?,'draft','{}',NULL,0)", (corpus["id"],))
        with self.store.connection() as conn:
            self.assertEqual("ok", conn.execute("PRAGMA integrity_check").fetchone()[0])
            self.assertEqual([], list(conn.execute("PRAGMA foreign_key_check")))

    def test_canceled_import_cannot_freeze_and_unfrozen_cannot_index(self):
        corpus = self.store.create_corpus("alice", "Cancel")
        job = self.store.enqueue_import("alice", corpus["id"], [record()], SOURCE, "cancel")
        self.store.cancel("alice", job["id"])
        self.assertFalse(Worker(self.store).once())
        for action in (lambda: self.store.freeze("alice", job["version_id"]),
                       lambda: self.store.enqueue("alice", job["version_id"], "index", {}, "index")):
            with self.assertRaises(LabError):
                action()

    def test_metric_known_values_and_paired_bootstrap(self):
        values = query_metrics(["negative", "positive"], {"positive": 1})
        self.assertAlmostEqual(.6309297535714575, values["ndcg@10"])
        self.assertEqual(.5, values["mrr@10"])
        self.assertEqual(.5, values["map"])
        self.assertEqual(1, values["recall@10"])
        self.assertEqual([0, 0], bootstrap_difference([.2, .8], [.2, .8])["ci95"])
        with self.assertRaises(ValueError):
            query_metrics(["a", "a"], {"a": 1})

    def test_authenticated_api_ignores_no_client_owner_and_protects_downloads(self):
        with patch.object(module, "db", self.db), patch.object(module.auth_service, "database", self.db):
            module.auth_rate_limiter._hits.clear()
            client = TestClient(module.app)
            self.assertEqual(401, client.get("/api/v2/lab/corpora").status_code)
            account = client.post("/api/auth/register", json={"email": "lab@example.test", "password": "research-password-42"}).json()
            client.headers["Authorization"] = "Bearer " + account["token"]
            self.assertEqual(200, client.get("/api/v2/lab/capabilities").status_code)
            self.assertEqual(400, client.post("/api/v2/lab/corpora", json={"name": "Bad", "owner_id": "bob"}).status_code)
            response = client.post("/api/v2/lab/corpora", json={"name": "API corpus"})
            self.assertEqual(201, response.status_code)
            corpus = response.json()["corpus"]["id"]
            imported = client.post(f"/api/v2/lab/corpora/{corpus}/imports", json={"records": [record()], "source": SOURCE, "idempotency_key": "api"})
            self.assertEqual(202, imported.status_code)
            job = imported.json()["job"]
            Worker(self.store).once()
            self.assertEqual("succeeded", client.get("/api/v2/lab/jobs/" + job["id"]).json()["job"]["status"])
            self.assertEqual(404, client.get("/api/v2/lab/runs/nope/artifacts/result").status_code)
            self.assertEqual(400, client.post("/api/v2/lab/retrieve", json={"variant": "invented"}).status_code)
            with patch.dict("os.environ", {"LAB_RESEARCH_ENABLED": "0"}):
                response = client.post("/api/v2/lab/runs", json={"dataset_version_id": job["version_id"], "kind": "fixture", "split": "dev", "hypothesis": "Test explicit disabled state", "queries": [{"query_id":"q", "text":"evidence", "judgments":{"a":1}}], "variants":["dense"], "idempotency_key":"disabled"})
                self.assertEqual(503, response.status_code)
