"""Versioned lab endpoints; existing authentication supplies every owner ID."""
from functools import wraps
import os

from flask import g, jsonify, request

from research_lab.retrieval import retrieve
from research_lab.schemas import LabError, integer, text
from research_lab.storage import LabStore
from research_lab.worker import validate_queries
from utils.api import api_error


def register_research_lab_routes(app, database_provider):
    stores = {}

    def store():
        path = database_provider().db_path
        if path not in stores:
            stores.clear()  # DB changes in tests cannot reuse a stale owner/index handle.
            stores[path] = LabStore(path)
        return stores[path]

    def body():
        if request.content_length and request.content_length > 4 * 1024 * 1024:
            raise LabError("Lab input is limited to 4 MiB.")
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise LabError("Provide a JSON object.")
        if "owner_id" in data or "user_id" in data:
            raise LabError("Owner is assigned from the authenticated session.")
        return data

    def endpoint(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except LabError as exc:
                return api_error(str(exc), exc.status, exc.code)
        return wrapped

    prefix = "/api/v2/lab"

    @app.get(prefix + "/capabilities")
    @endpoint
    def lab_capabilities():
        return jsonify(profile="demo", variants=["legacy_bm25"], training_available=False,
                       training_reason="Neural training is not implemented in M1.",
                       worker="separate_local_process", worker_command="python scripts/lab.py worker",
                       storage_durability=os.environ.get("STORAGE_MODE", "local_files_not_managed_backups"),
                       limits={"records_per_version": 1000, "queries_per_run": 100, "input_bytes": 4194304},
                       provider_transmission=False, milestone="M1")

    @app.route(prefix + "/corpora", methods=["GET", "POST"])
    @endpoint
    def lab_corpora():
        if request.method == "POST":
            return jsonify(corpus=store().create_corpus(g.user_id, body().get("name"))), 201
        try:
            limit, offset = int(request.args.get("limit", 20)), int(request.args.get("offset", 0))
        except ValueError:
            raise LabError("Invalid pagination.")
        integer(limit, "limit", 1, 50)
        integer(offset, "offset", 0, 100000)
        return jsonify(corpora=store().list_corpora(g.user_id, limit, offset), limit=limit, offset=offset)

    @app.post(prefix + "/corpora/<corpus>/imports")
    @endpoint
    def lab_import(corpus):
        data = body()
        job = store().enqueue_import(g.user_id, corpus, data.get("records"), data.get("source"), data.get("idempotency_key"))
        return jsonify(job=job, job_id=job["id"], dataset_version_id=job["version_id"], status=job["status"]), 202

    @app.get(prefix + "/corpora/<corpus>/versions/<version>")
    @endpoint
    def lab_version(corpus, version):
        return jsonify(version=store().version(g.user_id, version, corpus))

    @app.post(prefix + "/corpora/<corpus>/versions/<version>/freeze")
    @endpoint
    def lab_freeze(corpus, version):
        store().version(g.user_id, version, corpus)
        return jsonify(manifest=store().freeze(g.user_id, version))

    @app.post(prefix + "/corpora/<corpus>/versions/<version>/index")
    @endpoint
    def lab_index(corpus, version):
        store().version(g.user_id, version, corpus)
        job = store().enqueue(g.user_id, version, "index", {}, "index:" + version)
        return jsonify(job=job, job_id=job["id"], status=job["status"]), 202

    @app.get(prefix + "/jobs/<job>")
    @endpoint
    def lab_job(job):
        return jsonify(job=store().job(g.user_id, job))

    @app.post(prefix + "/jobs/<job>/cancel")
    @endpoint
    def lab_cancel(job):
        return jsonify(job=store().cancel(g.user_id, job))

    @app.post(prefix + "/retrieve")
    @endpoint
    def lab_retrieve():
        data = body()
        if data.get("variant", "legacy_bm25") != "legacy_bm25" or data.get("filters"):
            raise LabError("Only legacy_bm25 without filters is supported in M1.")
        return jsonify(retrieve(store(), g.user_id, text(data.get("dataset_version_id"), "dataset_version_id", 100),
                                text(data.get("query"), "query", 4000), integer(data.get("top_k", 10), "top_k", 1, 50)))

    @app.route(prefix + "/runs", methods=["GET", "POST"])
    @endpoint
    def lab_runs():
        if request.method == "GET":
            return jsonify(runs=store().runs(g.user_id))
        data = body()
        if data.get("variant", "legacy_bm25") != "legacy_bm25":
            raise LabError("Only legacy_bm25 is implemented.")
        if data.get("split") not in {"train", "dev", "test"} or data.get("kind") not in {"fixture", "pilot"}:
            raise LabError("Specify split=train/dev/test and kind=fixture/pilot.")
        payload = {"queries": validate_queries(data.get("queries")), "split": data["split"], "kind": data["kind"],
                   "hypothesis": text(data.get("hypothesis"), "hypothesis", 2000)}
        job = store().enqueue(g.user_id, text(data.get("dataset_version_id"), "dataset_version_id", 100), "evaluate", payload, data.get("idempotency_key"))
        return jsonify(run_id=job["id"], job_id=job["id"], job=job, status=job["status"], request_id=g.request_id), 202

    @app.get(prefix + "/runs/<run>")
    @endpoint
    def lab_run(run):
        return jsonify(run=store().runs(g.user_id, run))

    @app.get(prefix + "/runs/<run>/artifacts/result")
    @endpoint
    def lab_run_artifact(run):
        result = store().runs(g.user_id, run)
        response = jsonify(result)
        response.headers["Content-Disposition"] = 'attachment; filename="research-run.json"'
        response.headers["X-Artifact-Checksum"] = result["checksum"]
        return response
