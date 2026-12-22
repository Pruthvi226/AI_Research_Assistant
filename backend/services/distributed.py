"""PostgreSQL coordination. All state changes use short transactions."""
import asyncio
import hashlib
import json
import logging
import os
import time
import uuid
from functools import lru_cache

SERVICE = 'scientia'
TABLE = 'pdf_jobs'
RUNNING = 'processing'
DONE = 'done'
ENABLED = os.getenv('DISTRIBUTED_MODE') == 'postgres'
log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def engine():
    from sqlalchemy import create_engine
    url = os.environ['DATABASE_URL'].replace('postgres://', 'postgresql://', 1)
    url = url.replace('postgresql://', 'postgresql+psycopg://', 1)
    if not url.startswith('postgresql+psycopg://'):
        raise ValueError('Distributed mode requires PostgreSQL')
    return create_engine(url, pool_size=3, max_overflow=2, pool_timeout=5, pool_pre_ping=True,
                         connect_args={'connect_timeout': 5}, hide_parameters=True)


def setup():
    with engine().begin() as db:
        db.exec_driver_sql("SELECT pg_advisory_xact_lock(271893)")
        db.exec_driver_sql("""CREATE TABLE IF NOT EXISTS service_limits(
            identity_hash text PRIMARY KEY, expires timestamptz NOT NULL, hits integer NOT NULL)""")
        db.exec_driver_sql("CREATE INDEX IF NOT EXISTS limits_expiry ON service_limits(expires)")
        if TABLE == 'pdf_jobs':
            db.exec_driver_sql("""CREATE TABLE IF NOT EXISTS pdf_jobs(
                id text PRIMARY KEY, user_id text NOT NULL, kind text NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now(), data jsonb NOT NULL)""")
        db.exec_driver_sql(f"""CREATE INDEX IF NOT EXISTS {SERVICE}_queue_idx ON {TABLE}
            ((data->>'status'),created_at) WHERE kind='job'""")


def allow(scope, key, limit, window=60):
    from sqlalchemy import text
    digest = hashlib.sha256(f'{SERVICE}/{scope}/{key}'.encode()).hexdigest()
    with engine().begin() as db:
        hits = db.execute(text("""
            INSERT INTO service_limits VALUES (:key, now()+:seconds*interval '1 second', 1)
            ON CONFLICT(identity_hash) DO UPDATE SET
              hits=CASE WHEN service_limits.expires<=now() THEN 1 ELSE service_limits.hits+1 END,
              expires=CASE WHEN service_limits.expires<=now() THEN excluded.expires ELSE service_limits.expires END
            RETURNING hits"""), {'key': digest, 'seconds': window}).scalar_one()
    return hits <= limit


@lru_cache(maxsize=1)
def tracing():
    from opentelemetry import trace
    if os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT'):
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        provider = TracerProvider(resource=Resource.create({'service.name': SERVICE}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(provider)
    return trace.get_tracer(SERVICE)


def carrier():
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    headers = {}
    TraceContextTextMapPropagator().inject(headers)
    return {'traceparent': headers['traceparent']} if 'traceparent' in headers else {}


def span(name, headers, kind):
    from opentelemetry.trace import SpanKind
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    context = TraceContextTextMapPropagator().extract({'traceparent': headers.get('traceparent', '')})
    return tracing().start_as_current_span(name, context=context, kind=getattr(SpanKind, kind),
                                           record_exception=False, set_status_on_exception=False)


class TraceHTTP:
    def __init__(self, app):
        self.app = app
        tracing()

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        from starlette.datastructures import Headers
        from opentelemetry.trace import StatusCode
        with span('api.request', Headers(scope=scope), 'SERVER') as current:
            async def forward(message):
                if message['type'] == 'http.response.start':
                    current.set_attribute('http.response.status_code', message['status'])
                    if message['status'] >= 500:
                        current.set_status(StatusCode.ERROR)
                await send(message)
            try:
                await self.app(scope, receive, forward)
            except Exception:
                current.set_status(StatusCode.ERROR)
                raise


def enqueue(owner, fields, limit):
    from sqlalchemy import text
    job_id = str(uuid.uuid4())
    data = dict(fields, status='queued', _trace=carrier(), _attempts=0)
    with engine().begin() as db:
        db.exec_driver_sql('SELECT pg_advisory_xact_lock(271894)')
        count = db.execute(text(f"""SELECT count(*) FROM {TABLE}
            WHERE kind='job' AND data->>'status' IN ('queued','{RUNNING}')""")).scalar_one()
        if count >= limit:
            return None
        db.execute(text(f"""INSERT INTO {TABLE}(id,user_id,kind,created_at,data)
            VALUES (:id,:owner,'job',now(),CAST(:data AS jsonb))"""),
                   {'id': job_id, 'owner': owner, 'data': json.dumps(data)})
    return job_id


def claim():
    from sqlalchemy import text
    with engine().begin() as db:
        row = db.execute(text(f"""SELECT id,user_id,data FROM {TABLE}
            WHERE kind='job' AND (data->>'status'='queued' OR
              (data->>'status'='{RUNNING}' AND
               coalesce(CAST(data->>'_until' AS double precision),0)<extract(epoch FROM now())))
            ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED""")).first()
        if not row:
            return None
        key, owner, data = row
        token = str(uuid.uuid4())
        data.update(status=RUNNING, _lease=token, _attempts=data.get('_attempts', 0)+1,
                    progress=5, message='Processing', started_at=time.time())
        db.execute(text(f"""UPDATE {TABLE} SET data=CAST(:data AS jsonb) ||
            jsonb_build_object('_until',extract(epoch FROM now())+60) WHERE id=:id"""),
                   {'data': json.dumps(data), 'id': key})
        return key, owner, token, data


def update(key, token, fields=None, terminal=False):
    from sqlalchemy import text
    patch = "CAST(:patch AS jsonb)"
    if not terminal:
        patch = ("CAST(data AS jsonb) || " + patch +
                 " || jsonb_build_object('_until',extract(epoch FROM now())+60)")
    with engine().begin() as db:
        return db.execute(text(f"""UPDATE {TABLE} SET data={patch}
            WHERE id=:id AND kind='job' AND data->>'_lease'=:token
            AND data->>'status'='{RUNNING}'"""),
            {'id': key, 'token': token, 'patch': json.dumps(fields or {}, default=str)}).rowcount == 1


async def execute(job, process):
    from opentelemetry.trace import StatusCode
    key, owner, token, data = job
    with span('document.process', data.get('_trace', {}), 'CONSUMER') as current:
        current.set_attribute('job.attempt', data['_attempts'])
        try:
            if data['_attempts'] > 3:
                raise ValueError('Retry limit')
            task = asyncio.create_task(process(key, owner, token, data))
            try:
                while not (await asyncio.wait([task], timeout=10))[0]:
                    if not await asyncio.to_thread(update, key, token):
                        return
                result = await task
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
            final = dict(result, status=DONE, progress=100, message='Complete')
        except Exception as error:
            current.set_status(StatusCode.ERROR)
            log.warning('job failed: %s', type(error).__name__)
            final = {'status': 'failed', 'error': 'Processing failed. Check input and provider.',
                     'progress': 100, 'message': 'Failed'}
        if TABLE == 'pdf_jobs':
            final.update(name='pdf_upload', created_at=data['created_at'], started_at=data['started_at'],
                         updated_at=time.time(), finished_at=time.time(), _session=data.get('_session'))
        await asyncio.to_thread(update, key, token, final, True)


async def work(process):
    if not ENABLED:
        raise RuntimeError('Set DISTRIBUTED_MODE=postgres')
    setup()
    tracing()
    cleanup = 0
    while True:
        if time.monotonic() >= cleanup:
            with engine().begin() as db:
                db.exec_driver_sql('DELETE FROM service_limits WHERE expires < now()')
                if TABLE == 'pdf_jobs':
                    db.exec_driver_sql("""DELETE FROM pdf_jobs WHERE data->>'status' IN ('done','failed')
                                       AND created_at < now()-interval '7 days'""")
            cleanup = time.monotonic()+300
        job = await asyncio.to_thread(claim)
        if job:
            await execute(job, process)
        else:
            await asyncio.sleep(1)
