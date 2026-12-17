"""Verify timeout fallback and bounded staging concurrency."""
from threading import Event
from time import monotonic, sleep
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

    def test_background_warmup_is_single_flight_and_readiness_requires_probe(self):
        runner = LiveInference()
        started, release = Event(), Event()
        profile = {"id": "test", "version": "v1", "profile": "cpu"}
        config = {"LAB_LIVE_INFERENCE": "1", "LAB_MODEL_REGISTRY": "/fixture.json",
                  "LAB_LIVE_MODEL_ID": "test", "LAB_LIVE_MODEL_VERSION": "v1"}

        def load(*_):
            started.set()
            release.wait(2)
            return object(), profile, {"first_embedding_ms": 1}

        try:
            with patch.dict("os.environ", config), patch("research_lab.live_inference.load_candidate", side_effect=load) as loader:
                self.assertEqual("cold", runner.readiness()["state"])
                runner.warm_up()
                self.assertTrue(started.wait(1))
                runner.warm_up()
                self.assertEqual({"state": "warming"}, runner.readiness())
                self.assertEqual((None, "model_warming"), runner.retrieve("query", [], 1))
                release.set()
                deadline = monotonic() + 1
                while runner.readiness()["state"] == "warming" and monotonic() < deadline:
                    sleep(.01)
                self.assertEqual(profile, runner.readiness()["model"])
                self.assertEqual("ready", runner.readiness()["state"])
                loader.assert_called_once()
        finally:
            release.set()
            runner._executor.shutdown()

    def test_document_cache_is_single_entry_and_does_not_cross_owner(self):
        import numpy as np

        runner = LiveInference()
        model = unittest.mock.Mock()
        model.encode.side_effect = lambda texts, **_: np.ones((len(texts), 2))
        record = {"record_id": "a", "title": "Title", "source_type": "synthetic", "license": "synthetic",
                  "source_uri": "fixture", "elements": [{"element_id": "a1", "text": "Body", "page": None}]}
        try:
            with patch.object(runner, "_ensure", return_value=(model, {"id": "fixture"}, {})):
                runner._score(("fixture",), "first", [record], 1, ("alice", "v", "hash"))
                runner._score(("fixture",), "second", [record], 1, ("alice", "v", "hash"))
                runner._score(("fixture",), "third", [record], 1, ("bob", "v", "hash"))
                runner._score(("fixture",), "fourth", [record], 1, ("alice", "v", "hash"))
            document_encodes = sum(call.args[0] == ["Title\nBody"] for call in model.encode.call_args_list)
            self.assertEqual(3, document_encodes)
        finally:
            runner._executor.shutdown()
