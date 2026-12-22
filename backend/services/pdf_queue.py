"""Shared status and queue for PDF jobs. Lab jobs retain their local executor."""
import time
from contextvars import ContextVar
from pathlib import Path

from sqlalchemy import text
from services import distributed as cluster
from services.job_service import JobManager, JobQueueFull

lease = ContextVar('pdf_lease', default=None)


class PDFQueue(JobManager):
    def recover_pdfs(self, root, process):
        cluster.setup()

    def submit(self, name, fn, *args, **kwargs):
        if name != 'pdf_upload':
            return super().submit(name, fn, *args, **kwargs)
        _, filename, saved = args
        now = time.time()
        fields = dict(name=name, progress=0, message='Queued', created_at=now, updated_at=now,
                      _pdf=[filename, saved], _session=Path(saved).stem)
        key = cluster.enqueue(kwargs['owner_id'], fields, self.max_in_flight)
        if not key:
            raise JobQueueFull('PDF queue full')
        return key

    def update(self, job_id, **fields):
        current = lease.get()
        if current and job_id == current[0]:
            if not cluster.update(job_id, current[1], dict(fields, updated_at=time.time())):
                raise RuntimeError('Lost job lease')
        else:
            super().update(job_id, **fields)

    def _read(self, owner, limit, key=None):
        if not owner:
            return []
        sql = "SELECT id,data FROM pdf_jobs WHERE user_id=:owner"
        if key:
            sql += " AND id=:key"
        sql += " ORDER BY created_at DESC LIMIT :limit"
        with cluster.engine().connect() as conn:
            rows = conn.execute(text(sql), dict(owner=owner, key=key, limit=limit))
            return [self._public_job(dict(data, id=identifier)) for identifier, data in rows]

    def get(self, job_id, owner_id=None):
        jobs = self._read(owner_id, 1, job_id)
        return jobs[0] if jobs else super().get(job_id, owner_id)

    def list(self, limit=50, owner_id=None):
        jobs = super().list(limit, owner_id) + self._read(owner_id, limit)
        return sorted(jobs, key=lambda job: job['created_at'], reverse=True)[:limit]

    def forget_pdf(self, owner, session):
        with cluster.engine().begin() as db:
            db.execute(text("DELETE FROM pdf_jobs WHERE user_id=:owner AND data->>'_session'=:doc"),
                       dict(owner=owner, doc=session))

    def stats(self):
        result = super().stats()
        with cluster.engine().connect() as db:
            for status, count in db.exec_driver_sql("SELECT data->>'status',count(*) FROM pdf_jobs GROUP BY 1"):
                counts = result['status_counts']
                counts[status] = counts.get(status, 0) + count
                result['retained_jobs'] += count
                if status in ('queued', 'processing'):
                    result['in_flight'] += count
        return result
