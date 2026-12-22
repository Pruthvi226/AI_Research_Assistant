import threading
import time
import unittest

from services.job_service import JobManager, JobQueueFull


class JobManagerTest(unittest.TestCase):
    def test_queue_full_raises_before_accepting_more_work(self):
        started = threading.Event()
        release = threading.Event()
        manager = JobManager(max_workers=1, max_retained_jobs=5, max_in_flight=1)

        def blocking_job(job_id=None):
            started.set()
            release.wait(timeout=2)
            return {"job_id": job_id}

        try:
            job_id = manager.submit("blocking", blocking_job)
            self.assertTrue(started.wait(timeout=1))

            with self.assertRaises(JobQueueFull):
                manager.submit("overflow", lambda job_id=None: None)

            stats = manager.stats()
            self.assertEqual(1, stats["rejected"])
            self.assertEqual(1, stats["in_flight"])
        finally:
            release.set()
            deadline = time.time() + 2
            while time.time() < deadline:
                job = manager.get(job_id)
                if job and job["status"] == "done":
                    break
                time.sleep(0.02)
            manager.shutdown(wait=True)


if __name__ == "__main__":
    unittest.main()


class RecoveryTest(unittest.TestCase):
    def test_recover_accepted_upload_and_forget_on_delete(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import Mock

        with TemporaryDirectory() as path:
            root = Path(path)
            pdf = root / "paper.pdf"
            pdf.write_bytes(b"%PDF-test")
            journal = root / "queue"
            first = JobManager(journal=journal)
            first.executor.submit = Mock()  # death immediately after acceptance
            key = first.submit("pdf_upload", None, pdf, "paper.pdf", pdf.name, owner_id="alice")
            first.shutdown()
            process = Mock(return_value={"session_id": "paper"})
            for _ in range(2):
                worker = JobManager(journal=journal)
                worker.recover_pdfs(root, process)
                worker.shutdown()
                self.assertIsNone(worker.get(key, "bob"))
                job = worker.get(key, "alice")
                self.assertEqual(job["status"], "done")
                self.assertNotIn("_pdf", job)
            process.assert_called_once()
            worker.forget_pdf("alice", "paper")
            self.assertEqual(list(journal.iterdir()), [])

    def test_missing_input_is_terminal(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import Mock

        with TemporaryDirectory() as path:
            worker = JobManager(journal=path)
            worker.executor.submit = Mock()
            key = worker.submit("pdf_upload", None, Path("a.pdf"), "a.pdf", "a.pdf", owner_id="a")
            worker.shutdown()
            worker = JobManager(journal=path)
            worker.recover_pdfs(path, None)
            self.assertEqual(worker.get(key, "a")["status"], "failed")
            worker.shutdown()
