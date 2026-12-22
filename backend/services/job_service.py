import threading
import time
import json
import os
from pathlib import Path
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Optional


class JobQueueFull(RuntimeError):
    """Raised when the in-process job manager reaches its configured capacity."""


class JobManager:
    """Bounded in-process job runner for local/Docker deployments.

    This keeps the default app dependency-light while making the queue behavior
    explicit. For multi-instance production, swap this boundary for Redis/Celery
    or a managed queue without changing route-level contracts.
    """

    TERMINAL_STATUSES = {"done", "failed"}

    def __init__(self, max_workers: int = 3, max_retained_jobs: int = 500, max_in_flight: int = 50, journal=None):
        self.max_workers = max(1, int(max_workers))
        self.max_retained_jobs = max(1, int(max_retained_jobs))
        self.max_in_flight = max(1, int(max_in_flight))
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._submitted_count = 0
        self._completed_count = 0
        self._failed_count = 0
        self._rejected_count = 0
        self._lock = threading.Lock()
        self.journal = Path(journal) if journal else None
        self.recovered = 0

    def _write(self, job):
        if not self.journal or "_pdf" not in job:
            return
        self.journal.mkdir(mode=0o700, parents=True, exist_ok=True)
        destination = self.journal / (job["id"] + ".json")
        with tempfile.NamedTemporaryFile("w", dir=self.journal, delete=False) as stream:
            try:
                json.dump(job, stream, default=str)
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                os.replace(stream.name, destination)
                if os.name == "posix":
                    directory = os.open(self.journal, os.O_RDONLY)
                    try:
                        os.fsync(directory)
                    finally:
                        os.close(directory)
            finally:
                Path(stream.name).unlink(missing_ok=True)

    def recover_pdfs(self, root, process):
        """Called once at startup by the single worker owning this volume."""
        if not self.journal:
            return
        root = Path(root).resolve()
        pending = []
        with self._lock:
            for path in self.journal.glob("*.json"):
                job = json.loads(path.read_text(encoding="utf8"))
                key = str(uuid.UUID(job["id"]))
                if key != path.stem or not job.get("user_id"):
                    raise ValueError("Invalid PDF job identity")
                self._jobs[key] = job
                if job["status"] in self.TERMINAL_STATUSES:
                    continue
                filename, saved = job["_pdf"]
                source = root / saved
                if (not source.is_file() or source.is_symlink() or source.name != saved
                        or source.suffix.lower() != ".pdf" or job["_attempts"] >= 3):
                    job.update(status="failed", error="Missing PDF or retry limit reached",
                               message="Please upload again", finished_at=time.time(), progress=100)
                    self._failed_count += 1
                else:
                    job.update(status="queued", progress=0, message="Resuming upload")
                    job["_attempts"] += 1
                    self.recovered += 1
                    pending.append((key, source, filename, saved, job["user_id"]))
                self._write(job)
            self._prune_locked()
        for key, source, filename, saved, owner in pending:
            self.executor.submit(self._run, key, process, source, filename, saved, owner_id=owner)

    def _remove(self, key):
        if self.journal and "_pdf" in self._jobs[key]:
            (self.journal / (key + ".json")).unlink(missing_ok=True)
        self._jobs.pop(key)

    def forget_pdf(self, owner, session):
        with self._lock:
            for key, job in list(self._jobs.items()):
                if ("_pdf" in job and job["user_id"] == owner
                        and Path(job["_pdf"][1]).stem == session):
                    self._remove(key)

    def submit(self, name: str, fn: Callable[..., Any], *args, **kwargs) -> str:
        job_id = str(uuid.uuid4())
        now = time.time()
        owner_id = kwargs.get("owner_id")
        with self._lock:
            in_flight = self._count_in_flight_locked()
            if in_flight >= self.max_in_flight:
                self._rejected_count += 1
                raise JobQueueFull(f"Job queue is full ({in_flight}/{self.max_in_flight} in flight).")

            self._jobs[job_id] = {
                "id": job_id,
                "name": name,
                "user_id": owner_id,
                "status": "queued",
                "progress": 0,
                "message": "Queued",
                "result": None,
                "error": None,
                "traceback": None,
                "created_at": now,
                "updated_at": now,
                "started_at": None,
                "finished_at": None,
            }
            if self.journal and name == "pdf_upload":
                job = self._jobs[job_id]
                try:
                    job.update(_pdf=[args[1], args[2]], _attempts=1)
                    self._write(job)
                except Exception:
                    self._jobs.pop(job_id)
                    raise
            self._submitted_count += 1
            self._prune_locked()
        self.executor.submit(self._run, job_id, fn, *args, **kwargs)
        return job_id

    def _run(self, job_id: str, fn: Callable[..., Any], *args, **kwargs) -> None:
        self.update(job_id, status="processing", progress=5, message="Processing", started_at=time.time())
        try:
            result = fn(*args, job_id=job_id, **kwargs)
            self.update(
                job_id,
                status="done",
                progress=100,
                message="Complete",
                result=result,
                finished_at=time.time(),
            )
            with self._lock:
                self._completed_count += 1
        except Exception as exc:
            self.update(
                job_id,
                status="failed",
                progress=100,
                message="Failed",
                error=str(exc) if isinstance(exc, ValueError) else "Processing failed. Retry the request.",
                traceback=None,
                finished_at=time.time(),
            )
            with self._lock:
                self._failed_count += 1

    def update(self, job_id: str, **fields) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            updated = dict(job, **fields, updated_at=time.time())
            if fields.get("status") in self.TERMINAL_STATUSES:
                self._write(updated)
            self._jobs[job_id] = updated
            self._prune_locked()

    def get(self, job_id: str, owner_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or (owner_id is not None and job.get("user_id") != owner_id):
                return None
            return self._public_job(job)

    def list(self, limit: int = 50, owner_id: Optional[str] = None) -> list:
        with self._lock:
            jobs = (
                job for job in self._jobs.values()
                if owner_id is None or job.get("user_id") == owner_id
            )
            sorted_jobs = sorted(jobs, key=lambda item: item["created_at"], reverse=True)
            return [self._public_job(job) for job in sorted_jobs[:limit]]

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            status_counts: Dict[str, int] = {}
            for job in self._jobs.values():
                status = job.get("status", "unknown")
                status_counts[status] = status_counts.get(status, 0) + 1
            in_flight = sum(status_counts.get(status, 0) for status in ("queued", "processing"))
            return {
                "max_workers": self.max_workers,
                "max_in_flight": self.max_in_flight,
                "max_retained_jobs": self.max_retained_jobs,
                "retained_jobs": len(self._jobs),
                "in_flight": in_flight,
                "status_counts": status_counts,
                "submitted": self._submitted_count,
                "recovered": self.recovered,
                "completed": self._completed_count,
                "failed": self._failed_count,
                "rejected": self._rejected_count,
            }

    def shutdown(self, wait: bool = True) -> None:
        """Stop worker threads cleanly during tests or graceful shutdown."""
        self.executor.shutdown(wait=wait, cancel_futures=False)

    def _count_in_flight_locked(self) -> int:
        return sum(1 for job in self._jobs.values() if job.get("status") in {"queued", "processing"})

    def _prune_locked(self) -> None:
        if len(self._jobs) <= self.max_retained_jobs:
            return
        terminal_jobs = [
            job for job in self._jobs.values()
            if job.get("status") in self.TERMINAL_STATUSES
        ]
        terminal_jobs.sort(key=lambda item: item.get("finished_at") or item.get("updated_at") or 0)
        removable = len(self._jobs) - self.max_retained_jobs
        for job in terminal_jobs[:removable]:
            self._remove(job["id"])

    @staticmethod
    def _public_job(job: Dict[str, Any]) -> Dict[str, Any]:
        public = {k: v for k, v in job.items() if not k.startswith("_") and k != "traceback"}
        public.pop("user_id", None)
        return public
