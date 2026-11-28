"""Exercise the experimental inference API over loopback using an isolated database."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from upgrade_baseline import ROOT, isolated_environment


def verify(registry, cpu, gpu):
    with TemporaryDirectory() as run:
        os.environ.update(isolated_environment(Path(run)))
        os.environ.update(LAB_MODEL_REGISTRY=str(registry.resolve()), LAB_LIVE_INFERENCE="0")
        sys.path.insert(0, str(ROOT / "backend"))
        from app import app, db
        from research_lab.storage import LabStore
        from research_lab.worker import Worker
        from werkzeug.serving import make_server

        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def request(path, data, token=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            url = f"http://127.0.0.1:{server.server_port}{path}"
            start = perf_counter()
            try:
                response = urlopen(Request(url, json.dumps(data).encode(), headers), timeout=30)
            except HTTPError as error:
                response = error
            with response:
                return response.status, json.load(response), (perf_counter() - start) * 1000

        endpoint = "/api/v2/lab/retrieve/experimental"
        try:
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
            assert send()[0] == 503
            os.environ["LAB_LIVE_INFERENCE"] = "1"
            assert request(endpoint, payload, other["token"])[0] == 404
            assert request(endpoint, {**payload, "top_k": 40}, owner["token"])[0] == 400
            measurements = {}
            for profile, selection in (("cpu", cpu), ("gpu", gpu), ("rollback_cpu", cpu)):
                if selection is None:
                    continue
                model, version = selection.split("/", 1)
                os.environ.update(LAB_LIVE_MODEL_ID=model, LAB_LIVE_MODEL_VERSION=version)
                cold = send()
                assert cold[0] == 200 and cold[1]["mode"] == "experimental_dense", cold
                assert cold[1]["model"]["id"] == model
                assert cold[1]["hits"][0]["element_id"] and cold[1]["hits"][0]["text"]
                warm = [send() for _ in range(5)]
                assert all(item[0] == 200 and item[1]["mode"] == "experimental_dense" for item in warm)
                with ThreadPoolExecutor(max_workers=4) as executor:
                    concurrent = list(executor.map(lambda _: send(), range(4)))
                assert all(item[0] == 200 for item in concurrent)
                measurements[profile] = {"cold_http_ms": cold[2], "warm_http_ms": [item[2] for item in warm],
                                         "concurrent_http_ms": [item[2] for item in concurrent],
                                         "concurrent_modes": [item[1]["mode"] for item in concurrent],
                                         "model": cold[1]["model"]}
            os.environ["LAB_LIVE_MODEL_VERSION"] = "missing"
            status, fallback, _ = send()
            assert status == 200 and fallback["mode"] == "legacy_bm25" and fallback["hits"]
            return {"scope": "authenticated loopback Flask smoke, two authored documents", "profiles": measurements,
                    "anonymous_denied": True, "other_owner_denied": True, "disabled_denied": True,
                    "invalid_input_denied": True, "fallback": fallback["fallback_reason"]}
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", required=True)
    parser.add_argument("--gpu")
    args = parser.parse_args()
    result = verify(args.registry, args.cpu, args.gpu)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
