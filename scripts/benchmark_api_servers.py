"""Measure isolated Flask/Waitress and FastAPI/Uvicorn loopback servers on Linux."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request

def call(path, data=None, token=None):
    headers = {"Authorization": "Bearer " + token} if token else {}
    if data:
        headers["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(base + path, data, headers), timeout=10) as r:
        return json.load(r)

def proc_values(pid):
    lines = Path(f"/proc/{pid}/status").read_text().splitlines()
    rss = int(next(s for s in lines if s.startswith("VmRSS:")).split()[1])
    peak = int(next(s for s in lines if s.startswith("VmHWM:")).split()[1])
    ticks = Path(f"/proc/{pid}/stat").read_text().split()
    return rss, peak, sum(map(int, ticks[13:15]))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("flask_tree", type=Path)
    parser.add_argument("fastapi_tree", type=Path)
    args = parser.parse_args()
    global base
    for framework, repo, port, entry in [
        ("Flask", args.flask_tree, 5761, "from waitress import serve; from app import app; serve(app,host='127.0.0.1',port=5761,threads=4)"),
        ("FastAPI", args.fastapi_tree, 5762, "import uvicorn; from app import app; uvicorn.run(app,host='127.0.0.1',port=5762,access_log=False)"),
    ]:
        base = f"http://127.0.0.1:{port}"
        with tempfile.TemporaryDirectory(prefix="scientia-bench-") as data_dir:
            env = os.environ.copy()
            env.update(DATA_FOLDER=data_dir, DATABASE_URL="sqlite:///" + data_dir + "/scientia.db", DATABASE_URI=data_dir + "/scientia.db",
                       UPLOAD_FOLDER=data_dir + "/uploads", INDEX_FOLDER=data_dir + "/index", AUDIO_FOLDER=data_dir + "/audio",
                       GENERATED_CODE_FOLDER=data_dir + "/code", GENERATED_MARKDOWN_FOLDER=data_dir + "/markdown", API_MAX_CONCURRENT_REQUESTS="4", OPENBLAS_NUM_THREADS="1", RATE_LIMIT_PER_MINUTE="5000",
                       GEMINI_API_KEY="", GOOGLE_API_KEY="", USE_SEMANTIC_EMBEDDINGS="false", USE_TRANSFORMER_FALLBACK="false")
            with tempfile.TemporaryFile() as log:
                start = time.perf_counter()
                worker = subprocess.Popen([sys.executable, "-c", entry], cwd=repo / "backend", env=env, stdout=log, stderr=log)
                try:
                    while True:
                        try:
                            call("/api/system/readiness")
                            break
                        except OSError:
                            if worker.poll() is not None or time.perf_counter() - start > 20:
                                log.seek(0)
                                raise RuntimeError(log.read().decode())
                            time.sleep(.02)
                    startup = (time.perf_counter() - start) * 1000
                    idle, _, _ = proc_values(worker.pid)
                    token = call("/api/auth/register", b'{"email":"bench@example.test","password":"isolated-bench-password"}')["token"]
                    results = []
                    for endpoint in ("/api/system/readiness", "/api/documents"):
                        auth = token if endpoint == "/api/documents" else None
                        cold_start = time.perf_counter()
                        cold_result = call(endpoint, token=auth)
                        cold = (time.perf_counter() - cold_start) * 1000
                        for concurrency in (1, 4):
                            def timed(_):
                                start = time.perf_counter()
                                try:
                                    call(endpoint, token=auth)
                                except (ValueError, OSError) as exc:
                                    return (type(exc).__name__, None)
                                return ("ok", (time.perf_counter() - start) * 1000)
                            _, _, cpu_start = proc_values(worker.pid)
                            start = time.perf_counter()
                            with concurrent.futures.ThreadPoolExecutor(concurrency) as pool:
                                batch = list(pool.map(timed, range(150)))
                            elapsed = time.perf_counter() - start
                            _, peak, cpu_end = proc_values(worker.pid)
                            timings = sorted(value for status, value in batch if status == "ok")
                            results.append(dict(endpoint=endpoint, concurrency=concurrency, cold_ms=round(cold,2),
                                p50=round(statistics.median(timings),2),p95=round(timings[int(.95*len(timings))-1],2),
                                p99=round(timings[int(.99*len(timings))-1],2),rps=round(len(timings)/elapsed,1),
                                failures=len(batch)-len(timings),timeouts=sum(status=="TimeoutError" for status,_ in batch),
                                peak_rss_kib=peak,cpu_pct=round(100*(cpu_end-cpu_start)/os.sysconf("SC_CLK_TCK")/elapsed,1)))
                    print(json.dumps(dict(framework=framework,startup_ms=round(startup,1),idle_rss_kib=idle,results=results)), flush=True)
                finally:
                    worker.terminate()
                    worker.wait(timeout=15)


if __name__ == "__main__":
    main()
