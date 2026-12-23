"""Run only on disposable local Postgres. Exercises two API processes and two consumers."""
import concurrent.futures
import os
import secrets
import statistics
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import httpx
from sqlalchemy import text

SCI = Path('backend/pdf_worker.py').exists()
if SCI:
    from services import distributed as queue
else:
    from backend.app.services import distributed as queue


def launch(stack, cmd, **env):
    process = subprocess.Popen([sys.executable, *cmd], env={**os.environ, **env},
                               cwd='backend' if SCI else '.', stdout=subprocess.DEVNULL)

    def stop():
        process.terminate()
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    stack.callback(stop)
    return process


def wait_for(fn, timeout=90):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            result = fn()
            if result:
                return result
        except httpx.TransportError:
            pass
        time.sleep(.3)
    raise AssertionError('Timed out awaiting isolated service')


def capture_spans(stack):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

    spans = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            request = ExportTraceServiceRequest.FromString(self.rfile.read(int(self.headers['Content-Length'])))
            for group in request.resource_spans:
                for scope in group.scope_spans:
                    spans.extend(scope.spans)
            self.send_response(200)
            self.send_header('Content-Type', 'application/x-protobuf')
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
    stack.callback(server.server_close)
    stack.callback(server.shutdown)
    Thread(target=server.serve_forever, daemon=True).start()
    os.environ['OTEL_EXPORTER_OTLP_ENDPOINT'] = f'http://127.0.0.1:{server.server_port}'
    os.environ['OTEL_BSP_SCHEDULE_DELAY'] = '200'
    os.environ['OTEL_TRACES_SAMPLER'] = 'always_on'
    os.environ['OTEL_EXPORTER_OTLP_TRACES_ENDPOINT'] = os.environ['OTEL_EXPORTER_OTLP_ENDPOINT'] + '/v1/traces'
    os.environ['OTEL_EXPORTER_OTLP_COMPRESSION'] = 'none'
    return spans


def linked(spans, trace_id):
    selected = [s for s in spans if s.trace_id.hex() == trace_id]
    # Frameworks may insert handler spans between the ASGI span and enqueue.
    by_id = {s.span_id: s for s in selected}
    for item in selected:
        if item.name != 'document.process':
            continue
        for _ in range(len(selected)):
            item = by_id.get(item.parent_span_id)
            if item is None:
                break
            if item.name == 'api.request':
                return True
    return False


def trial(stack):
    spans = capture_spans(stack)
    assert '@127.0.0.1:5432/cluster_test' in os.environ['DATABASE_URL']
    assert not os.getenv('GEMINI_API_KEY') and not os.getenv('GOOGLE_API_KEY')
    ready = '/api/system/readiness' if SCI else '/health/live'
    port = 18200
    clients = []
    for index in range(2):
        launch(stack, ['start.py'] if SCI else ['-m', 'backend.serve'],
               PORT=str(port+index), RUN_DB_MIGRATIONS='true' if index == 0 else 'false')
        client = stack.enter_context(httpx.Client(base_url=f'http://127.0.0.1:{port+index}', timeout=15))
        clients.append(client)
        wait_for(lambda: client.get(ready).status_code == 200)
    first, second = clients
    account = first.post('/api/auth/register' if SCI else '/api/v1/auth/signup',
                         json={'email': 'trial@example.com', 'password': secrets.token_urlsafe(20)})
    assert account.status_code == 201, account.status_code
    token = account.json()['token' if SCI else 'access_token']
    for client in clients:
        client.headers['Authorization'] = 'Bearer ' + token
    path = '/api/documents' if SCI else '/api/v1/history'
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        def read(i):
            start = time.monotonic()
            response = clients[i % 2].get(path)
            return response.status_code, (time.monotonic()-start)*1000
        results = list(pool.map(read, range(100)))
    durations = sorted(ms for status, ms in results)
    failures = sum(status != 200 for status, _ in results)
    print(f'Isolated HTTP reads n=100 concurrency=4 failed={failures} median={statistics.median(durations):.2f}ms '
          f'p95={durations[94]:.2f}ms p99={durations[98]:.2f}ms')
    assert failures == 0 and durations[94] < 300

    # Trace continuity across HTTP, persisted metadata and the worker boundary.
    trace_id = secrets.token_hex(16)
    headers = {'traceparent': f'00-{trace_id}-0123456789abcdef-01'}
    if SCI:
        import pymupdf
        with pymupdf.open() as doc:
            doc.new_page().insert_textbox((40, 40, 550, 720), 'Document retrieval indexes relevant evidence. ' * 30)
            fixture = ('paper.pdf', doc.tobytes(), 'application/pdf')
        response = first.post('/api/upload/pdf?async=true', files={'file': fixture}, headers=headers)
    else:
        fixture = ('paper.txt', b'Hello', 'text/plain')
        response = first.post('/api/v1/documents', files={'file': fixture}, headers=headers)
    assert response.status_code == 202, response.status_code
    key = response.json()['job_id' if SCI else 'id']
    job_path = ('/api/jobs/' if SCI else '/api/v1/documents/') + key
    status = second.get(job_path)
    assert status.status_code == 200 and '_lease' not in status.text and trace_id not in status.text
    old = queue.claim()
    assert old[0] == key and trace_id in old[3]['_trace']['traceparent']
    assert queue.claim() is None
    with queue.engine().begin() as db:
        db.execute(text(f"UPDATE {queue.TABLE} SET data=CAST(data AS jsonb) || "
                        "jsonb_build_object('_until',0) WHERE id=:key"), {'key': key})
    new = queue.claim()
    assert new[0] == key and not queue.update(key, old[2], {'status': 'done'}, True)
    assert queue.update(key, new[2], {'status': 'queued'})
    cmd = ['pdf_worker.py'] if SCI else ['-m', 'backend.document_worker']
    workers = [launch(stack, cmd) for _ in range(2)]

    def finished():
        result = second.get(job_path).raise_for_status().json()
        job = result.get('job', result)
        return job if job['status'] in (queue.DONE, 'failed') else None

    job = wait_for(finished)
    # The provider-free FluentFlow environment must return a safe terminal failure.
    assert job['status'] == ('done' if SCI else 'failed'), job.get('error')
    assert all(worker.poll() is None for worker in workers)
    try:
        wait_for(lambda: linked(spans, trace_id), 15)
    finally:
        print('OTLP count', len(spans), 'matched', [(s.name, s.span_id.hex(), s.parent_span_id.hex())
              for s in spans if s.trace_id.hex() == trace_id], 'job context', old[3]['_trace']['traceparent'])
    print('PASS verified exported OTLP API and consumer span IDs')
    assert 'request' not in job
    if SCI:
        assert len(first.get(path).json()['documents']) == 1
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        allowed = list(pool.map(lambda _: queue.allow('trial', 'shared', 10), range(40)))
    assert sum(allowed) == 10
    print('PASS shared limits 10/40, claim exclusion, expired lease recovery, stale writer rejection and private job state')


if __name__ == '__main__':
    with ExitStack() as resources:
        trial(resources)
