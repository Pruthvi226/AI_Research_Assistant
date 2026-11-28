import unittest
from research_lab.neural import reciprocal_rank_fusion
from research_lab.evidence import extractive_qa, validate_claims
from research_lab.schemas import LabError


class FusionTest(unittest.TestCase):
    def test_independent_ranks_deduplicate_and_tie_break_by_id(self):
        ranks, scores = reciprocal_rank_fusion([["b", "a"], ["a", "b"]])
        self.assertEqual(["a", "b"], ranks)
        self.assertAlmostEqual(1 / 61 + 1 / 62, scores["a"])
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([["a", "a"]])

    def test_invalid_citation_ids_and_unsupported_quotes_are_rejected(self):
        hits = [{"element_id": "owned", "text": "BM25 retrieves scientific evidence.", "rank": 1, "distance": .1}]
        for claim in ({"evidence_ids": ["invented"], "quote": "BM25"}, {"evidence_ids": ["owned"], "quote": "Unsupported quotation"}):
            with self.assertRaises(LabError):
                validate_claims([claim], hits)
        answer = extractive_qa("What retrieves scientific evidence?", hits)
        self.assertFalse(answer["abstained"])
        self.assertTrue(validate_claims(answer["claims"], hits))
        self.assertTrue(extractive_qa("What is quantum gravity?", hits)["abstained"])
