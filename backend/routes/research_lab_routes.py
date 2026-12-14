"""Versioned lab endpoints; existing authentication supplies every owner ID."""
from functools import wraps
import os
from pathlib import Path
import json
import re
from time import perf_counter

from http_transport import g, jsonify, request, send_file
from pydantic import ValidationError

from research_lab.retrieval import handle, ranked_hits, retrieve
from research_lab.adaptive import adaptive_retrieve
from research_lab.live_inference import LiveInference, configured
from research_lab.schemas import LabError, integer, text
from research_lab.storage import LabStore
from research_lab.worker import validate_queries
from research_lab.evidence import extractive_qa
from research_lab.capabilities import research_capabilities
from research_lab.model_registry import inventory
from research_lab.figures import extract_figures, figure_folder, figure_lock
from utils.api import api_error


def register_research_lab_routes(app, database_provider, jobs_provider=None, uploads_provider=None):
    stores = {}
    live_inference = LiveInference()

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

    def owned_pdf(document, owner):
        record = database_provider().get_document(document, owner)
        if not record:
            raise LabError("Document not found.", "lab_not_found", 404)
        path = Path(record["filepath"]).resolve()
        if not uploads_provider or not path.is_relative_to(uploads_provider().resolve()) or not path.is_file() or path.suffix.lower() != ".pdf":
            raise LabError("Original PDF unavailable.", "lab_not_found", 404)
        return path

    def assets(document, owner):
        return figure_folder(database_provider().asset_root, owner, document)

    @app.route(prefix + "/documents/<document>/figures", methods=["GET", "POST"])
    @endpoint
    def lab_figures(document):
        owner = g.user_id
        path = owned_pdf(document, owner)
        folder = assets(document, owner)
        if request.method == "GET":
            if not (folder / "manifest.json").exists():
                return jsonify(figures=[], state="not_extracted")
            return jsonify(json.loads((folder / "manifest.json").read_text(encoding="utf-8")))
        if jobs_provider is None:
            raise LabError("Figure worker unavailable.", "lab_worker_unavailable", 503)
        def task(owner_id, job_id):
            try:
                with figure_lock(owner_id, document):
                    owned_pdf(document, owner_id)
                    return extract_figures(path, folder)
            except Exception:
                raise ValueError("Figure extraction failed; check the PDF and resource limits.") from None
        from services.job_service import JobQueueFull
        try:
            job = jobs_provider().submit("figure_extraction", task, owner_id=owner)
        except JobQueueFull:
            raise LabError("Job queue is full.", "lab_queue_full", 429)
        return jsonify(job_id=job, status="queued", status_url="/api/jobs/" + job), 202

    @app.get(prefix + "/documents/<document>/figures/<figure>/image")
    @endpoint
    def lab_figure_image(document, figure):
        owned_pdf(document, g.user_id)
        if not re.fullmatch(r"[a-f0-9]{64}", figure):
            raise LabError("Figure not found.", "lab_not_found", 404)
        folder = assets(document, g.user_id)
        path = folder / (figure + ".png")
        if not path.is_file() or not (folder / "manifest.json").is_file():
            raise LabError("Figure not found.", "lab_not_found", 404)
        response = send_file(path, mimetype="image/png", max_age=0)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.get(prefix + "/capabilities")
    @endpoint
    def lab_capabilities():
        capabilities = research_capabilities()
        return jsonify(profile="research" if capabilities["enabled"] else "demo", variants=capabilities["variants"], installed_models=capabilities["models"], training_available=False,
                       training_reason="Training runs through the explicit offline CLI; HTTP training is disabled.",
                       worker="separate_local_process", worker_command="python scripts/lab.py worker",
                       storage_durability=os.environ.get("STORAGE_MODE", "local_files_not_managed_backups"),
                       limits={"records_per_version": 1000, "queries_per_run": 100, "input_bytes": 4194304},
                       experimental_retrieval=configured(),
                       model_registry=inventory(os.environ.get("LAB_MODEL_REGISTRY")),
                       provider_transmission=False, milestone="M2")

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
        variant = data.get("variant", "legacy_bm25")
        if variant not in {"legacy_bm25", "adaptive"} or data.get("filters"):
            raise LabError("Supported variants are legacy_bm25 and adaptive; filters are not supported.")
        version = text(data.get("dataset_version_id"), "dataset_version_id", 100)
        query = text(data.get("query"), "query", 4000)
        top_k = integer(data.get("top_k", 10), "top_k", 1, 50)
        request_started = perf_counter()
        index_started = perf_counter()
        engine, records, manifest = handle(store(), g.user_id, version)
        index_build_ms = (perf_counter() - index_started) * 1000
        if variant == "adaptive":
            model_path = os.environ.get("SCIENTIA_ROUTER_MODEL") or str(
                Path(__file__).resolve().parents[1] / "research_lab" / "models" / "adaptive-router-v1.json")
            result = adaptive_retrieve(
                engine, records, query, top_k,
                lambda q, corpus, k: live_inference.retrieve(
                    q, corpus, k, corpus_key=(g.user_id, version, manifest["records_checksum"])),
                model_path,
                os.environ.get("SCIENTIA_RERANKER_PATH"),
                request_started=request_started,
                index_build_ms=index_build_ms,
            )
            result["index"] = manifest
            result["generation"] = False
            return jsonify(result)
        return jsonify(retrieve(store(), g.user_id, text(data.get("dataset_version_id"), "dataset_version_id", 100),
                                query, top_k))

    @app.get(prefix + "/models/readiness")
    @endpoint
    def lab_model_readiness():
        state = live_inference.readiness()
        return jsonify(state), 200 if state["state"] in {"ready", "disabled"} else 503

    @app.post(prefix + "/retrieve/experimental")
    @endpoint
    def lab_retrieve_experimental():
        if not configured():
            raise LabError("Experimental retrieval is disabled.", "lab_experimental_disabled", 503)
        data = body()
        version = text(data.get("dataset_version_id"), "dataset_version_id", 100)
        query = text(data.get("query"), "query", 2000)
        top_k = integer(data.get("top_k", 5), "top_k", 1, 10)
        engine, records, manifest = handle(store(), g.user_id, version)
        candidate, reason = live_inference.retrieve(
            query, records, top_k, corpus_key=(g.user_id, version, manifest["records_checksum"])
        )
        if not candidate:
            return jsonify(hits=ranked_hits(engine, records, query, top_k), index=manifest,
                           mode="legacy_bm25", fallback_reason=reason)
        hits, model = candidate
        return jsonify(hits=hits, mode="experimental_dense", model=model)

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
        variants = data.get("variants")
        if variants is not None:
            allowed = {"legacy_bm25", "dense", "rrf", "rrf_rerank"}
            if not isinstance(variants, list) or not variants or any(not isinstance(variant, str) or variant not in allowed for variant in variants) or len(variants) != len(set(variants)):
                raise LabError("Invalid retrieval variants.")
            if os.environ.get("LAB_RESEARCH_ENABLED") != "1":
                raise LabError("Neural comparisons require the optional research API/worker profile.", "lab_research_disabled", 503)
            if set(variants) - set(research_capabilities()["variants"]):
                raise LabError("Optional model weights or ML dependencies are missing.", "lab_model_unavailable", 503)
            payload["variants"] = variants
        job = store().enqueue(g.user_id, text(data.get("dataset_version_id"), "dataset_version_id", 100), "evaluate", payload, data.get("idempotency_key"))
        return jsonify(run_id=job["id"], job_id=job["id"], job=job, status=job["status"], request_id=g.request_id), 202

    @app.post(prefix + "/qa")
    @endpoint
    def lab_qa():
        data = body()
        question = text(data.get("question"), "question", 4000)
        result = retrieve(store(), g.user_id, text(data.get("dataset_version_id"), "dataset_version_id", 100), question, 5)
        return jsonify(extractive_qa(question, result["hits"]))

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

    def postgres_connection(semantic=False):
        database = database_provider()
        if not database.postgres or (semantic and os.environ.get("VECTOR_BACKEND", "bm25") != "pgvector"):
            raise LabError("The PostgreSQL search profile is disabled.", "lab_unavailable", 503)
        return database.get_connection()

    @app.post(prefix + "/vectors")
    @endpoint
    def save_vector():
        from research_lab.postgres_search import Embedding, put

        try:
            item = Embedding.model_validate(body())
            with postgres_connection(semantic=True) as connection:
                put(connection, g.user_id, item)
        except (ValidationError, ValueError):
            return api_error("Invalid embedding metadata or vector.", 400, "invalid_embedding")
        except LookupError:
            return api_error("Document not found.", 404, "lab_not_found")
        return jsonify(status="stored"), 201

    @app.post(prefix + "/vectors/search")
    @endpoint
    def search_vectors():
        from research_lab.postgres_search import VectorQuery, search

        try:
            query = VectorQuery.model_validate(body())
            with postgres_connection(semantic=True) as connection:
                hits = search(connection, g.user_id, query)
        except (ValidationError, ValueError):
            return api_error("Invalid vector search request.", 400, "invalid_embedding")
        return jsonify(hits=hits, mode="pgvector", method=query.method, metric=query.metric)

    @app.post(prefix + "/vectors/delete")
    @endpoint
    def delete_vector():
        from research_lab.postgres_search import EmbeddingKey, delete

        try:
            item = EmbeddingKey.model_validate(body())
            with postgres_connection(semantic=True) as connection:
                deleted = delete(connection, g.user_id, item)
        except ValidationError:
            return api_error("Invalid embedding key.", 400, "invalid_embedding")
        if not deleted:
            return api_error("Embedding not found.", 404, "lab_not_found")
        return jsonify(status="deleted")

    @app.post(prefix + "/retrieve/full-text")
    @endpoint
    def postgres_text():
        from research_lab.postgres_search import full_text

        data = body()
        query = text(data.get("query"), "query", 4000)
        top_k = integer(data.get("top_k", 5), "top_k", 1, 100)
        with postgres_connection() as connection:
            hits = full_text(connection, g.user_id, query, top_k)
        return jsonify(hits=hits, mode="postgres_full_text")

    return live_inference.warm_up
