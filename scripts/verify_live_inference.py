"""Exercise the experimental inference API over loopback using an isolated database."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import socket
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from upgrade_baseline import ROOT, isolated_environment


def verify(registry, cpu, gpu, warmup=False, load_requests=0, record_count=2):
    with TemporaryDirectory() as run:
        os.environ.update(isolated_environment(Path(run)))
        os.environ.update(LAB_MODEL_REGISTRY=str(registry.resolve()), LAB_LIVE_INFERENCE="0")
        selected = gpu or cpu
        if warmup:
            model, version = selected.split("/", 1)
            os.environ.update(LAB_LIVE_INFERENCE="1", LAB_LIVE_STARTUP_WARMUP="1",
                              LAB_LIVE_MODEL_ID=model, LAB_LIVE_MODEL_VERSION=version)
        else:
            os.environ["LAB_LIVE_STARTUP_WARMUP"] = "0"
        started = perf_counter()
        sys.path.insert(0, str(ROOT / "backend"))
        from app import app, db, rate_limiter
        if load_requests:
            rate_limiter.limit = load_requests * 4 + 100
        from research_lab.storage import LabStore
        from research_lab.worker import Worker
        import uvicorn

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()

        def request(path, data, token=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            url = f"http://127.0.0.1:{port}{path}"
            start = perf_counter()
            try:
                response = urlopen(Request(url, json.dumps(data).encode(), headers), timeout=30)
            except HTTPError as error:
                response = error
            with response:
                return response.status, json.load(response), (perf_counter() - start) * 1000

        endpoint = "/api/v2/lab/retrieve/experimental"
        try:
            deadline = perf_counter() + 60
            while not server.started and thread.is_alive() and perf_counter() < deadline:
                sleep(.02)
            if not server.started:
                raise RuntimeError("The isolated ASGI server did not start.")
            accounts = []
            for email in ("owner", "other"):
                status, account, _ = request("/api/auth/register", {
                    "email": f"{email}@example.test", "password": "isolated-live-test-2026"})
                assert status == 201, status
                accounts.append(account)
            owner, other = accounts
            store = LabStore(db.db_path)
            uid = owner["user"]["id"]
            corpus = store.create_corpus(uid, "Authored live inference smoke")
            rows = [{"record_id": key, "title": key, "text": text, "source_type": "synthetic", "license": "synthetic"}
                    for key, text in (("graph", "A graph represents nodes and edges."), ("chart", "A chart tracks temperatures over time."))]
            rows.extend({"record_id": f"paper-{i}", "title": f"Experiment {i}", "source_type": "synthetic",
                         "license": "synthetic", "text": f"Simulation {i} evaluates a different numerical signal. " * 35}
                        for i in range(record_count - 2))
            source = {"url": "authored-fixture", "revision": "1", "license": "synthetic", "retrieved_at": "2026-11-28"}
            job = store.enqueue_import(uid, corpus["id"], rows, source, "live-fixture")
            Worker(store).once()
            version = job["version_id"]
            store.freeze(uid, version)
            store.enqueue(uid, version, "index", {}, "live-index")
            Worker(store).once()
            payload = {"dataset_version_id": version, "query": "network graph nodes", "top_k": 2}
            send = lambda: request(endpoint, payload, owner["token"])
            assert request(endpoint, payload)[0] == 401
            os.environ["LAB_LIVE_INFERENCE"] = "0"
            assert send()[0] == 503
            os.environ["LAB_LIVE_INFERENCE"] = "1"
            assert request(endpoint, payload, other["token"])[0] == 404
            assert request(endpoint, {**payload, "top_k": 40}, owner["token"])[0] == 400
            measurements = {}
            first_request = None
            readiness = None
            ready_elapsed = None
            profiles = (("gpu", gpu), ("cpu", cpu), ("rollback_gpu", gpu)) if gpu else (
                ("cpu", cpu), ("gpu", gpu), ("rollback_cpu", cpu))
            if warmup:
                status, first, duration = send()
                assert status == 200, status
                first_request = {"model_or_fallback": first["mode"], "reason": first.get("fallback_reason"), "http_ms": duration}
                url = f"http://127.0.0.1:{port}/api/v2/lab/models/readiness"
                while perf_counter() - started < 60:
                    try:
                        with urlopen(Request(url, headers={"Authorization": "Bearer " + owner["token"]}), timeout=3) as response:
                            readiness = json.load(response)
                        if readiness["state"] == "ready":
                            break
                    except HTTPError as error:
                        error.close()
                    sleep(.1)
                assert readiness and readiness["state"] == "ready"
                ready_elapsed = (perf_counter() - started) * 1000
            for profile, selection in profiles:
                if selection is None:
                    continue
                model, version = selection.split("/", 1)
                os.environ.update(LAB_LIVE_MODEL_ID=model, LAB_LIVE_MODEL_VERSION=version)
                cold = send()
                assert cold[0] == 200, cold
                probe = cold
                deadline = perf_counter() + 45
                while probe[1]["mode"] != "experimental_dense" and perf_counter() < deadline:
                    sleep(.2)
                    probe = send()
                assert probe[1]["mode"] == "experimental_dense", probe
                assert probe[1]["model"]["id"] == model
                assert probe[1]["hits"][0]["element_id"] and probe[1]["hits"][0]["text"]
                warm = [send() for _ in range(5)]
                assert all(item[0] == 200 and item[1]["mode"] == "experimental_dense" for item in warm)
                with ThreadPoolExecutor(max_workers=4) as executor:
                    concurrent = list(executor.map(lambda _: send(), range(4)))
                assert all(item[0] == 200 for item in concurrent)
                measurements[profile] = {"cold_http_ms": cold[2], "warm_http_ms": [item[2] for item in warm],
                                         "concurrent_http_ms": [item[2] for item in concurrent],
                                         "concurrent_modes": [item[1]["mode"] for item in concurrent],
                                         "first_http_mode": cold[1]["mode"], "model": probe[1]["model"]}
            load = {}
            for concurrency in (1, 4, 8) if load_requests else ():
                tick = perf_counter()
                with ThreadPoolExecutor(max_workers=concurrency) as executor:
                    responses = list(executor.map(lambda _: send(), range(load_requests)))
                elapsed = perf_counter() - tick
                lengths = sorted(row[2] for row in responses)
                quantiles = {f"p{p}_ms": lengths[(p * len(lengths) + 99) // 100 - 1] for p in (50, 95, 99)}
                load[str(concurrency)] = {**quantiles, "requests": len(responses),
                                          "requests_per_second": len(responses) / elapsed,
                                          "http_errors": sum(row[0] != 200 for row in responses),
                                          "lexical_fallbacks": sum(row[1].get("mode") == "legacy_bm25" for row in responses),
                                          "timeouts": sum(row[1].get("fallback_reason") == "timeout" for row in responses)}
            os.environ["LAB_LIVE_MODEL_VERSION"] = "missing"
            status, fallback, _ = send()
            assert status == 200 and fallback["mode"] == "legacy_bm25" and fallback["hits"]
            return {"scope": "authenticated loopback FastAPI, authored documents", "records": record_count,
                    "profiles": measurements, "load": load, "startup_warmup": warmup,
                    "first_startup_request": first_request, "readiness_observed_ms": ready_elapsed,
                    "ready_model": readiness,
                    "anonymous_denied": True, "other_owner_denied": True, "disabled_denied": True,
                    "invalid_input_denied": True, "fallback": fallback["fallback_reason"]}
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            listener.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", required=True)
    parser.add_argument("--gpu")
    parser.add_argument("--warmup", action="store_true")
    parser.add_argument("--load-requests", type=int, default=0, choices=range(201), metavar="0-200")
    parser.add_argument("--records", type=int, default=2, choices=range(2, 129), metavar="2-128")
    args = parser.parse_args()
    result = verify(args.registry, args.cpu, args.gpu, args.warmup, args.load_requests, args.records)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
