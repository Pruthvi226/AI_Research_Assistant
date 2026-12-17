import tempfile
import unittest
import math
from pathlib import Path
from unittest.mock import patch

import embeddings_engine
from embeddings_engine import EmbeddingEngine
from qa_engine import QAEngine


class LightweightRetrievalTest(unittest.TestCase):
    def setUp(self):
        test_root = Path(__file__).resolve().parents[2] / ".codex-test" / "backend-tests"
        test_root.mkdir(parents=True, exist_ok=True)
        self.workspace = tempfile.TemporaryDirectory(dir=test_root)
        self.folder = Path(self.workspace.name)
        self.folder_patch = patch.object(embeddings_engine, "INDEX_FOLDER", self.folder)
        self.folder_patch.start()

        class Config:
            USE_SEMANTIC_EMBEDDINGS = False
            MODEL_NAME = "unused"
            TOP_K_RESULTS = 5

        self.engine = EmbeddingEngine(Config())

    def tearDown(self):
        self.folder_patch.stop()
        self.workspace.cleanup()

    def test_bm25_synonym_expansion_retrieves_conceptually_related_research_text(self):
        related = (
            "[Source 1 | study.pdf | page 2 | chunk 1]\n"
            "The evaluation measures precision on a benchmark dataset to assess retrieval quality."
        )
        unrelated = (
            "[Source 2 | study.pdf | page 4 | chunk 2]\n"
            "A survey describes coastal rainfall and river flood warning systems."
        )
        self.engine.create_index([unrelated, related])

        results = self.engine.search("How do they assess the benchmark?", top_k=2)

        self.assertEqual("hybrid_bm25", self.engine.mode)
        self.assertEqual(related, results[0][0])
        self.assertLess(results[0][1], results[1][1])

    def test_empty_or_unrelated_search_does_not_fall_back_to_first_chunk(self):
        self.engine.create_index([
            "The paper studies image classification and neural networks.",
            "The results describe a benchmark dataset.",
        ])
        self.assertEqual([], self.engine.search("the and was"))
        qa = QAEngine(self.engine)
        answer, sources = qa.answer("How do galaxies form?")
        self.assertEqual([], sources)
        self.assertEqual(QAEngine.ABSTENTION, answer)

    def test_inverted_index_is_score_equivalent_to_full_scan(self):
        chunks = [
            "Evaluate retrieval quality on the benchmark dataset.",
            "A method measures scientific evidence and result quality.",
            "The coastal climate report has no relevant retrieval terms.",
            "",
            "Ranking results on a dataset can assess a method.",
        ]
        self.engine.create_index(chunks)
        queries = [
            "How do they assess the benchmark?",
            "method result dataset",
            "unseen biologically unrelated tokens",
            "the and was",
        ]
        for query in queries:
            for top_k in (1, 3, 10):
                with self.subTest(query=query, top_k=top_k):
                    expected = self.reference_search(query, top_k)
                    actual = self.engine.search(query, top_k=top_k)
                    self.assertEqual([chunk for chunk, _ in expected], [chunk for chunk, _ in actual])
                    for (_, expected_distance), (_, actual_distance) in zip(expected, actual):
                        self.assertAlmostEqual(expected_distance, actual_distance, places=12)

    def test_document_normalization_and_average_length_are_precomputed_for_queries(self):
        chunks = ["First ABSTRACT repeats evidence", "Second abstract has other tokens"]
        self.engine.create_index(chunks)
        self.assertEqual(
            ["first abstract repeats evidence", "second abstract has other tokens"],
            self.engine._normalized_chunks,
        )
        self.assertAlmostEqual(sum(self.engine._doc_lengths) / len(chunks), self.engine._average_doc_length)
        tokenizer = self.engine._tokenize
        with patch.object(self.engine, "_tokenize", wraps=tokenizer) as tokenize:
            self.engine.search("First evidence", top_k=1)
        self.assertEqual(1, tokenize.call_count, "query search should tokenize only the query, not candidate documents")

    def reference_search(self, query, top_k):
        """Frozen pre-inverted-index scoring loop used as a regression oracle."""
        if not query or not self.engine._chunks:
            return []
        original_terms = set(self.engine._tokenize(query))
        query_terms = self.engine._expand_query(query)
        if not query_terms:
            return []
        count = len(self.engine._chunks)
        average_length = sum(self.engine._doc_lengths) / max(count, 1)
        scored = []
        normalized_query = " ".join(self.engine._tokenize(query))
        for idx, vector in enumerate(self.engine._lexical_vectors):
            doc_length = self.engine._doc_lengths[idx]
            score = 0.0
            for token, query_weight in query_terms.items():
                frequency = vector.get(token, 0)
                if not frequency:
                    continue
                document_frequency = self.engine._document_frequency.get(token, 0)
                inverse_frequency = math.log(
                    1 + (count - document_frequency + 0.5) / (document_frequency + 0.5)
                )
                denominator = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * doc_length / max(average_length, 1)
                )
                score += query_weight * inverse_frequency * frequency * 2.5 / denominator
            score += 1.8 * len(original_terms.intersection(vector)) / max(len(original_terms), 1)
            expansions = set(query_terms).difference(original_terms).intersection(vector)
            score += 0.8 * min(1.0, len(expansions) / max(len(original_terms), 1))
            lowered = self.engine._chunks[idx].lower()
            if normalized_query and normalized_query in " ".join(self.engine._tokenize(lowered)):
                score += 1.0
            scored.append((idx, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return [(self.engine._chunks[idx], 1 - score / (score + 1.5))
                for idx, score in scored[:top_k]]


if __name__ == "__main__":
    unittest.main()
