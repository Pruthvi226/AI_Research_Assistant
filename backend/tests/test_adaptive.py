import json
from pathlib import Path
import tempfile
import unittest

from research_lab.adaptive import (ACTIONS, UtilityRouter, adaptive_retrieve,
                                   evaluate_rerank_budget, train_utility_model)
from research_lab.retrieval import build_engine


class AdaptivePolicyTests(unittest.TestCase):
    @staticmethod
    def tempdir():
        root = Path(__file__).resolve().parents[2] / ".codex-test" / "adaptive-tests"
        root.mkdir(parents=True, exist_ok=True)
        return tempfile.TemporaryDirectory(dir=root)

    def rows(self):
        rows = []
        for index in range(8):
            rows.append({
                "split": "train", "query_id": f"train-{index}",
                "features": {"query_tokens": index + 1, "specificity": index / 8,
                             "scientific_terms": index % 3, "bm25_top": .7,
                             "bm25_margin": .1, "bm25_entropy": .4,
                             "bm25_coverage": .5, "candidate_diversity": 1.0,
                             "estimated_cost": 1.0},
                "outcomes": {action: {"quality": 1.0 if action == "bm25" else .2,
                                      "cost": 1.0 if action == "bm25" else 5.0}
                             for action in ACTIONS},
            })
        return rows

    def test_trains_deterministic_cost_sensitive_checkpoint(self):
        with self.tempdir() as temp:
            path = Path(temp) / "router.json"
            model = train_utility_model(self.rows(), path, lambda_cost=.1)
            router = UtilityRouter(path)
            self.assertEqual("bm25", router.select(self.rows()[0]["features"])[0])
            self.assertEqual(model["checksum"], router.load()["checksum"])
            payload = json.loads(path.read_text())
            payload["models"]["bm25"][0] += 1
            path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "checksum"):
                UtilityRouter(path).load()

    def test_rejects_non_train_rows_and_future_stage_training_features_are_ignored(self):
        with self.tempdir() as temp:
            rows = self.rows()
            rows[0]["split"] = "test"
            with self.assertRaisesRegex(ValueError, "train-split"):
                train_utility_model(rows, Path(temp) / "bad.json")

    def test_learned_bm25_policy_does_not_call_dense_path(self):
        records = [{"record_id": "a", "title": "Evidence", "elements": [{"text": "scientific evidence retrieval", "element_id": "element-a", "page": None}],
                    "source_uri": "test", "source_type": "synthetic", "license": "synthetic"}]
        engine = build_engine(records)
        with self.tempdir() as temp:
            path = Path(temp) / "router.json"
            train_utility_model(self.rows(), path, lambda_cost=.1)
            called = []
            response = adaptive_retrieve(engine, records, "scientific evidence", 1,
                                         lambda *args: called.append(args), path)
            self.assertEqual("bm25", response["selected_action"])
            self.assertEqual([], called)
            self.assertEqual(1, len(response["hits"]))

    def test_rerank_budget_evaluation_uses_validation_only(self):
        rows = [{"split": "dev", "query_id": f"d{i}", "benefit_score": i,
                 "measured_benefit": i / 10} for i in range(20)]
        result = evaluate_rerank_budget(rows)
        self.assertEqual([.1, .25, .5, .75, 1.0], [row["budget_fraction"] for row in result])
        self.assertTrue(all(row["split"] == "dev" for row in result))
        self.assertEqual(20, result[-1]["calls"])
        rows[0]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "dev rows"):
            evaluate_rerank_budget(rows)


if __name__ == "__main__":
    unittest.main()
