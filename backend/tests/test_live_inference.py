"""Verify timeout fallback and bounded staging concurrency."""
from threading import Event
import unittest
from unittest.mock import patch

from research_lab.live_inference import LiveInference


class LiveInferenceTest(unittest.TestCase):
    def test_timed_out_worker_keeps_its_only_slot_until_work_finishes(self):
        runner = LiveInference()
        released = Event()

        def blocked(*args):
            released.wait(2)
            return [], {}

        config = {"LAB_MODEL_REGISTRY": "/fixture.json", "LAB_LIVE_MODEL_ID": "test",
                  "LAB_LIVE_MODEL_VERSION": "v1"}
        try:
            with patch.dict("os.environ", config), patch.object(runner, "_score", side_effect=blocked):
                self.assertEqual((None, "timeout"), runner.retrieve("query", [], 1, timeout=0.01))
                self.assertEqual((None, "busy"), runner.retrieve("query", [], 1))
        finally:
            released.set()
            runner._executor.shutdown()
