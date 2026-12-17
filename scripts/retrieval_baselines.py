"""Small, deterministic sparse retrieval baselines for research runs."""
from __future__ import annotations

import heapq
import math
from collections import Counter, defaultdict


class OkapiBM25:
    """BM25Okapi-compatible sparse postings scorer with deterministic top-k."""

    def __init__(self, document_ids, tokenized_documents, k1=1.5, b=0.75, epsilon=0.25):
        if len(document_ids) != len(tokenized_documents):
            raise ValueError("document IDs and token rows must have equal length")
        self.document_ids = list(map(str, document_ids))
        self.tokens = [list(row) for row in tokenized_documents]
        self.k1, self.b, self.epsilon = float(k1), float(b), float(epsilon)
        self.n = len(self.document_ids)
        self.lengths = [len(row) for row in self.tokens]
        self.average_length = sum(self.lengths) / max(self.n, 1)
        self.postings = defaultdict(list)
        self.document_frequency = Counter()
        for index, row in enumerate(self.tokens):
            counts = Counter(row)
            self.document_frequency.update(counts.keys())
            for token, frequency in counts.items():
                self.postings[token].append((index, frequency))

        raw_idf = {
            token: math.log(self.n - frequency + 0.5) - math.log(frequency + 0.5)
            for token, frequency in self.document_frequency.items()
        }
        average_idf = sum(raw_idf.values()) / max(len(raw_idf), 1)
        floor = self.epsilon * average_idf
        self.idf = {token: max(value, floor) if value < 0 else value
                    for token, value in raw_idf.items()}

    def score_all_reference(self, query_tokens):
        """Deliberately slow reference loop for score-equivalence checks."""
        counts = Counter(query_tokens)
        result = []
        for index, document in enumerate(self.tokens):
            doc_counts = Counter(document)
            score = 0.0
            for token, query_frequency in counts.items():
                frequency = doc_counts.get(token, 0)
                if not frequency:
                    continue
                norm = self.k1 * (1 - self.b + self.b * self.lengths[index] /
                                  max(self.average_length, 1e-12))
                score += self.idf.get(token, 0.0) * frequency * (self.k1 + 1) / (frequency + norm)
            result.append((self.document_ids[index], score))
        return result

    def score_candidates(self, query_tokens):
        counts = Counter(query_tokens)
        scores = defaultdict(float)
        for token in counts:
            idf = self.idf.get(token, 0.0)
            if not idf:
                continue
            for index, frequency in self.postings.get(token, ()):
                norm = self.k1 * (1 - self.b + self.b * self.lengths[index] /
                                  max(self.average_length, 1e-12))
                scores[index] += idf * frequency * (self.k1 + 1) / (frequency + norm)
        return scores

    def rank(self, query_tokens, top_k=100):
        k = min(max(int(top_k), 0), self.n)
        if not k:
            return [], []
        scores = self.score_candidates(query_tokens)
        if not scores:
            # Match the reference scorer's deterministic zero-score tie order.
            indices = sorted(range(self.n), key=lambda i: self.document_ids[i])[:k]
        else:
            pairs = [(index, score) for index, score in scores.items()]
            if len(pairs) < k:
                candidate = set(scores)
                pairs.extend((i, 0.0) for i in range(self.n) if i not in candidate)
            pairs = heapq.nsmallest(k, pairs, key=lambda item: (-item[1], self.document_ids[item[0]]))
            indices = [index for index, _ in pairs]
        ordered_scores = [scores.get(index, 0.0) for index in indices]
        return [self.document_ids[index] for index in indices], ordered_scores


class TfidfCosine:
    """BM25-preprocessed, log-TF/IDF cosine with postings and top-k."""

    def __init__(self, document_ids, tokenized_documents):
        self.document_ids = list(map(str, document_ids))
        self.vectors = [Counter(row) for row in tokenized_documents]
        self.n = len(self.document_ids)
        self.postings = defaultdict(list)
        self.df = Counter()
        for index, vector in enumerate(self.vectors):
            self.df.update(vector.keys())
            for token, frequency in vector.items():
                self.postings[token].append((index, frequency))
        self.idf = {token: math.log((self.n + 1) / (df + 1)) + 1.0 for token, df in self.df.items()}
        self.norms = [math.sqrt(sum((1 + math.log(tf)) ** 2 * self.idf[t] ** 2
                                    for t, tf in vector.items())) for vector in self.vectors]

    def rank(self, query_tokens, top_k=100):
        tf = Counter(query_tokens)
        query = {token: (1 + math.log(count)) * self.idf[token]
                 for token, count in tf.items() if token in self.idf}
        qnorm = math.sqrt(sum(value * value for value in query.values()))
        k = min(max(int(top_k), 0), self.n)
        if not k:
            return [], []
        if qnorm == 0:
            ids = sorted(self.document_ids)[:k]
            return ids, [0.0] * len(ids)
        dots = defaultdict(float)
        for token, weight in query.items():
            for index, frequency in self.postings[token]:
                dots[index] += weight * (1 + math.log(frequency)) * self.idf[token]
        pairs = [(index, dots.get(index, 0.0) / (qnorm * self.norms[index]) if self.norms[index] else 0.0)
                 for index in range(self.n)]
        pairs = heapq.nsmallest(k, pairs, key=lambda item: (-item[1], self.document_ids[item[0]]))
        return [self.document_ids[index] for index, _ in pairs], [score for _, score in pairs]
