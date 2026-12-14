"""Measure full-corpus lexical actions on every BEIR SciFact train query.

No test qrels are accepted. The saved gzip JSONL contains full rankings for
reproduction and paired, per-query retrieval outcomes plus warm query costs.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import heapq
import json
import math
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from embeddings_engine import EmbeddingEngine  # noqa: E402


def metrics(ranking, judgments):
    relevant = {doc for doc, grade in judgments.items() if grade > 0}
    if not relevant:
        return {"ndcg@10": 0.0, "mrr@10": 0.0, "map@100": 0.0,
                "recall@5": 0.0, "recall@10": 0.0, "recall@20": 0.0, "recall@100": 0.0}
    ranked_rels = [int(doc in relevant) for doc in ranking]
    dcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(ranked_rels[:10]))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(10, len(relevant))))
    reciprocal = next((1 / (i + 1) for i, rel in enumerate(ranked_rels[:10]) if rel), 0.0)
    precisions, found = [], 0
    for i, rel in enumerate(ranked_rels[:100], 1):
        if rel:
            found += 1
            precisions.append(found / i)
    return {
        "ndcg@10": dcg / ideal if ideal else 0.0,
        "mrr@10": reciprocal,
        "map@100": sum(precisions) / len(relevant),
        **{f"recall@{k}": len(set(ranking[:k]) & relevant) / len(relevant) for k in (5, 10, 20, 100)},
    }


class TfidfIndex:
    def __init__(self, document_ids, vectors):
        self.document_ids = document_ids
        self.vectors = vectors
        self.n = len(document_ids)
        self.df = Counter()
        self.postings = defaultdict(list)
        for index, vector in enumerate(vectors):
            for token, frequency in vector.items():
                self.df[token] += 1
                self.postings[token].append((index, frequency))
        self.idf = {token: math.log((self.n + 1) / (df + 1)) + 1.0 for token, df in self.df.items()}
        self.norms = []
        for vector in vectors:
            self.norms.append(math.sqrt(sum((1.0 + math.log(tf)) ** 2 * self.idf[token] ** 2 for token, tf in vector.items())))

    def query_vector(self, tokens):
        tf = Counter(tokens)
        return {token: (1.0 + math.log(freq)) * self.idf[token]
                for token, freq in tf.items() if token in self.idf}

    def score_candidates(self, query, candidate_ids):
        q = self.query_vector(query)
        qnorm = math.sqrt(sum(value * value for value in q.values()))
        positions = {doc: i for i, doc in enumerate(self.document_ids)}
        scores = []
        for doc_id in candidate_ids:
            index = positions[doc_id]
            doc = self.vectors[index]
            dot = sum(weight * (1.0 + math.log(doc[token])) * self.idf[token]
                      for token, weight in q.items() if token in doc)
            denom = qnorm * self.norms[index]
            scores.append((doc_id, dot / denom if denom > 0 else 0.0))
        return scores

    def rank(self, tokens, top_k=None):
        q = self.query_vector(tokens)
        qnorm = math.sqrt(sum(value * value for value in q.values()))
        if qnorm <= 0:
            ids = list(self.document_ids if top_k is None else self.document_ids[:top_k])
            return ids, [0.0] * len(ids)
        dots = defaultdict(float)
        for token, weight in q.items():
            for index, frequency in self.postings.get(token, ()):
                dots[index] += weight * (1.0 + math.log(frequency)) * self.idf[token]
        scored = [(i, dots.get(i, 0.0) / (qnorm * self.norms[i]) if self.norms[i] else 0.0)
                  for i in range(self.n)]
        if top_k is None or top_k >= self.n:
            scored.sort(key=lambda row: (-row[1], self.document_ids[row[0]]))
        else:
            scored = heapq.nsmallest(top_k, scored, key=lambda row: (-row[1], self.document_ids[row[0]]))
        return [self.document_ids[i] for i, _ in scored], [score for _, score in scored]


def rrf(rankings, constant=60, candidate_depth=50):
    scores = defaultdict(float)
    for ranking in rankings:
        for rank, document_id in enumerate(ranking[:candidate_depth], 1):
            scores[document_id] += 1.0 / (constant + rank)
    return sorted(scores, key=lambda document_id: (-scores[document_id], document_id))


def query_features(query, idf):
    tokens = EmbeddingEngine._tokenize(query)
    unique = set(tokens)
    mean_idf = statistics.mean(idf[token] for token in unique if token in idf) if unique & idf.keys() else 0.0
    raw_tokens = query.casefold().split()
    science = {"assay", "cohort", "protein", "gene", "cell", "clinical", "trial", "dataset", "method", "model", "evidence", "result", "treatment", "cancer"}
    return {
        "query_token_count": float(len(tokens)),
        "query_unique_ratio": len(unique) / max(len(tokens), 1),
        "query_mean_token_length": statistics.mean(map(len, unique)) if unique else 0.0,
        "query_mean_idf": mean_idf,
        "query_max_idf": max((idf[token] for token in unique if token in idf), default=0.0),
        "query_digit_fraction": sum(any(c.isdigit() for c in token) for token in tokens) / max(len(tokens), 1),
        "query_scientific_terms": float(len(unique & science)),
        "query_acronym_fraction": sum(token.isupper() and len(token) > 1 for token in raw_tokens) / max(len(raw_tokens), 1),
        "query_has_question_mark": float("?" in query),
        "query_negation_count": float(sum(token in {"no", "not", "neither", "without", "lack"} for token in tokens)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--train-qrels", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    corpus = pq.read_table(args.corpus).to_pylist()
    query_rows = pq.read_table(args.queries).to_pylist()
    query_text = {str(row.get("_id", row.get("id"))): row.get("text", row.get("title", "")) for row in query_rows}
    document_ids = [str(row.get("_id", row.get("id"))) for row in corpus]
    documents = [str(row.get("title", "")) + "\n" + str(row.get("text", "")) for row in corpus]
    labels = defaultdict(dict)
    with args.train_qrels.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            labels[row["query-id"]][row["corpus-id"]] = int(row["score"])
    manifest = json.loads(args.split_manifest.read_text(encoding="utf-8"))
    split_by_query = {query_id: split for split, block in manifest["splits"].items() for query_id in block["query_ids"]}
    if set(labels) != set(split_by_query):
        raise ValueError("Frozen split and training qrels do not have identical query IDs.")

    engine = EmbeddingEngine(SimpleNamespace(USE_SEMANTIC_EMBEDDINGS=False, TOP_K_RESULTS=10, MODEL_NAME="unused"))
    build_started = time.perf_counter()
    engine.create_index(documents, persist_chunks=False)
    bm25_build_ms = (time.perf_counter() - build_started) * 1000
    tfidf_started = time.perf_counter()
    tfidf = TfidfIndex(document_ids, engine._lexical_vectors)
    tfidf_build_ms = (time.perf_counter() - tfidf_started) * 1000
    chunks_to_ids = defaultdict(list)
    for index, chunk in enumerate(engine._chunks):
        chunks_to_ids[chunk].append(document_ids[index])

    query_ids = sorted(labels, key=lambda value: (int(value) if value.isdigit() else 10**30, value))
    warm_ids = query_ids[:5]
    for query_id in warm_ids:
        engine.search(query_text[query_id], top_k=100)
        tfidf.rank(EmbeddingEngine._tokenize(query_text[query_id]))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    metrics_by_split = defaultdict(lambda: defaultdict(list))
    costs_by_split = defaultdict(lambda: defaultdict(list))
    bm25_states = {}
    with gzip.open(args.output, "wt", encoding="utf-8", newline="\n", compresslevel=6) as output:
        for offset, query_id in enumerate(query_ids):
            query = query_text[query_id]
            labels_for_query = labels[query_id]
            tokens = EmbeddingEngine._tokenize(query)
            stage0_started = time.perf_counter()
            features = query_features(query, tfidf.idf)
            stage0_ms = (time.perf_counter() - stage0_started) * 1000

            order = ["bm25", "tfidf"]
            shift = offset % len(order)
            order = order[shift:] + order[:shift]
            component_costs, ranks, extras = {}, {}, {}
            bm25_hits = None
            tfidf_rank = None
            tfidf_scores = None
            for action in order:
                start = time.perf_counter()
                if action == "bm25":
                    bm25_hits = engine.search(query, top_k=100)
                    used = Counter()
                    ranks[action] = []
                    for chunk, _ in bm25_hits:
                        doc_ids = chunks_to_ids[chunk]
                        rank = used[chunk]
                        ranks[action].append(doc_ids[rank])
                        used[chunk] += 1
                    extras["bm25_top_distances"] = [distance for _, distance in bm25_hits[:100]]
                elif action == "tfidf":
                    tfidf_rank, tfidf_scores = tfidf.rank(tokens, top_k=100)
                    ranks[action] = tfidf_rank
                component_costs[action] = (time.perf_counter() - start) * 1000

            fusion_started = time.perf_counter()
            ranks["rrf"] = rrf([ranks["bm25"], ranks["tfidf"]])
            component_costs["rrf_fusion"] = (time.perf_counter() - fusion_started) * 1000
            rerank_started = time.perf_counter()
            candidate_ids = ranks["bm25"][:100]
            candidate_scores = tfidf.score_candidates(tokens, candidate_ids)
            candidate_scores.sort(key=lambda row: (-row[1], row[0]))
            ranks["bm25_tfidf_rerank100"] = [doc for doc, _ in candidate_scores] + ranks["bm25"][100:]
            component_costs["tfidf_rerank100"] = (time.perf_counter() - rerank_started) * 1000
            component_samples = defaultdict(list)
            for name, elapsed in component_costs.items():
                component_samples[name].append(elapsed)
            for repeat in range(2):
                repeat_order = ["bm25", "tfidf"]
                if (offset + repeat) % 2:
                    repeat_order.reverse()
                repeat_rankings = {}
                for action in repeat_order:
                    start = time.perf_counter()
                    if action == "bm25":
                        hits = engine.search(query, top_k=100)
                        used = Counter()
                        bm25_ids = []
                        for chunk, _ in hits:
                            doc_ids = chunks_to_ids[chunk]
                            rank = used[chunk]
                            bm25_ids.append(doc_ids[rank])
                            used[chunk] += 1
                        repeat_rankings[action] = bm25_ids
                    else:
                        repeat_rankings[action] = tfidf.rank(tokens, top_k=100)[0]
                    component_samples[action].append((time.perf_counter() - start) * 1000)
                start = time.perf_counter()
                rrf([repeat_rankings["bm25"], repeat_rankings["tfidf"]])
                component_samples["rrf_fusion"].append((time.perf_counter() - start) * 1000)
                start = time.perf_counter()
                repeat_candidates = tfidf.score_candidates(tokens, repeat_rankings["bm25"][:100])
                repeat_candidates.sort(key=lambda row: (-row[1], row[0]))
                component_samples["tfidf_rerank100"].append((time.perf_counter() - start) * 1000)
            component_costs = {name: statistics.median(values) for name, values in component_samples.items()}
            costs = {
                "bm25": component_costs["bm25"],
                "tfidf": component_costs["tfidf"],
                "rrf": component_costs["bm25"] + component_costs["tfidf"] + component_costs["rrf_fusion"],
                "bm25_tfidf_rerank100": component_costs["bm25"] + component_costs["tfidf_rerank100"],
            }

            # Preserve full base rankings for reproducibility. Timing above is
            # for the serving top-100 depth, not an offline full-corpus sort.
            full_bm25_hits = engine.search(query, top_k=len(document_ids))
            used = Counter()
            ranks["bm25"] = []
            for chunk, _ in full_bm25_hits:
                doc_ids = chunks_to_ids[chunk]
                rank = used[chunk]
                ranks["bm25"].append(doc_ids[rank])
                used[chunk] += 1
            ranks["tfidf"] = tfidf.rank(tokens)[0]
            candidate_scores = tfidf.score_candidates(tokens, ranks["bm25"][:100])
            candidate_scores.sort(key=lambda row: (-row[1], row[0]))
            ranks["bm25_tfidf_rerank100"] = [doc for doc, _ in candidate_scores] + ranks["bm25"][100:]

            # BM25 state features are computed only after the initial action.
            bm25_rank = ranks["bm25"]
            distances = extras["bm25_top_distances"]
            lexical_scores = [max(0.0, 1.0 - distance) for distance in distances[:10]]
            padded = lexical_scores + [0.0] * (10 - len(lexical_scores))
            mass = sum(padded)
            entropy = (-sum((score / mass) * math.log(score / mass) for score in padded if score > 0) / math.log(10)) if mass > 0 else 0.0
            stage_features = dict(features)
            stage_features.update({
                "bm25_top_score": lexical_scores[0] if lexical_scores else 0.0,
                "bm25_score_margin": max(0.0, lexical_scores[0] - lexical_scores[1]) if len(lexical_scores) > 1 else 0.0,
                "bm25_score_entropy": entropy,
                "bm25_positive_top10": float(sum(score > 0 for score in lexical_scores)),
                "bm25_top1_to_top10_gap": lexical_scores[0] - lexical_scores[-1] if lexical_scores else 0.0,
            })
            action_metrics = {action: metrics(ranking, labels_for_query) for action, ranking in ranks.items()}
            split = split_by_query[query_id]
            for action, values in action_metrics.items():
                for metric, value in values.items():
                    metrics_by_split[split][action, metric].append(value)
                costs_by_split[split][action].append(costs[action])
            # Include full rankings in gzip JSONL; no query or corpus text is copied.
            output.write(json.dumps({
                "query_id": query_id, "split": split,
                "group_id": manifest["query_group_id"][query_id],
                "judgments": labels_for_query, "features_stage0": features,
                "features_after_bm25": stage_features,
                "stage0_feature_cost_ms": stage0_ms,
                "cost_components_ms": component_costs,
                "costs_ms": costs, "metrics": action_metrics,
                "rankings": ranks,
            }, separators=(",", ":"), ensure_ascii=False) + "\n")

    summary = {
        "schema_version": 1,
        "dataset": "BEIR SciFact",
        "split_manifest_sha256": manifest.get("manifest_sha256") or hashlib.sha256(
            json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest(),
        "corpus_size": len(document_ids),
        "development_query_count": len(query_ids),
        "actions": ["bm25", "tfidf", "rrf", "bm25_tfidf_rerank100"],
        "index_build_ms": {"bm25": bm25_build_ms, "tfidf": tfidf_build_ms},
        "corpus_vector_count": sum(len(vector) for vector in engine._lexical_vectors),
        "postings_count": sum(len(postings) for postings in tfidf.postings.values()),
        "runtime": {"python": sys.version, "platform": sys.platform},
        "timing_method": "warm in-memory index; per-query median wall-clock over three repeats; deterministic rotated BM25/TF-IDF order; index builds reported separately; no GPU models were available",
        "metrics": {split: {f"{action}.{metric}": statistics.mean(values)
                             for (action, metric), values in value_map.items()}
                    for split, value_map in metrics_by_split.items()},
        "costs_ms": {split: {action: {
            "mean": statistics.mean(values), "p50": sorted(values)[int(.5 * (len(values) - 1))],
            "p95": sorted(values)[int(.95 * (len(values) - 1))], "n": len(values)}
            for action, values in action_map.items()}
            for split, action_map in costs_by_split.items()},
        "raw_query_runs_gzip_jsonl": str(args.output),
    }
    summary["raw_sha256"] = hashlib.sha256(args.output.read_bytes()).hexdigest()
    summary_path = args.output.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"raw": str(args.output), "summary": str(summary_path),
                      "queries": len(query_ids), "corpus": len(document_ids),
                      "bm25_build_ms": bm25_build_ms, "tfidf_build_ms": tfidf_build_ms,
                      "raw_sha256": summary["raw_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
