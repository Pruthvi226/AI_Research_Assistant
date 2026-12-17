import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from retrieval_baselines import OkapiBM25, TfidfCosine  # noqa: E402


class SparseBaselineEquivalenceTest(unittest.TestCase):
    def setUp(self):
        self.ids = ["d3", "d1", "d2", "d4"]
        self.tokens = [
            ["cancer", "risk", "nutrition", "evidence"],
            ["cancer", "treatment", "clinical", "trial"],
            ["vitamin", "nutrition", "diet", "risk"],
            ["coast", "rainfall", "river", "flood"],
        ]
        self.bm25 = OkapiBM25(self.ids, self.tokens)

    def test_postings_scores_and_order_match_okapi_full_scan(self):
        for query in (["cancer", "risk"], ["nutrition", "vitamin"], ["unseen"], []):
            with self.subTest(query=query):
                reference = self.bm25.score_all_reference(query)
                expected = sorted(reference, key=lambda item: (-item[1], item[0]))
                actual_ids, actual_scores = self.bm25.rank(query, top_k=len(self.ids))
                self.assertEqual([doc for doc, _ in expected], actual_ids)
                expected_scores = dict(reference)
                for doc, score in zip(actual_ids, actual_scores):
                    self.assertTrue(math.isclose(expected_scores[doc], score, rel_tol=1e-12, abs_tol=1e-12))

    def test_top_k_is_exact_prefix_and_tfidf_ties_are_stable(self):
        full, _ = self.bm25.rank(["cancer", "risk"], top_k=len(self.ids))
        top, _ = self.bm25.rank(["cancer", "risk"], top_k=2)
        self.assertEqual(full[:2], top)
        tfidf = TfidfCosine(self.ids, self.tokens)
        zero_ids, zero_scores = tfidf.rank(["unseen"], top_k=3)
        self.assertEqual(["d1", "d2", "d3"], zero_ids)
        self.assertEqual([0.0, 0.0, 0.0], zero_scores)


if __name__ == "__main__":
    unittest.main()
