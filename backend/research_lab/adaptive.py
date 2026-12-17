"""Cost-aware, stagewise retrieval policies and a dependency-light trainer.

The policy consumes only features available before its selected action. Offline
training rows must contain measured action outcomes on train queries; validation
rows may select a budget threshold but never fit model parameters.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from research_lab.schemas import canonical_json, checksum

FEATURES = ("query_tokens", "specificity", "scientific_terms", "bm25_top",
            "bm25_margin", "bm25_entropy", "bm25_coverage", "candidate_diversity",
            "dense_top", "dense_margin", "retrieval_disagreement", "estimated_cost")
PRE_DENSE = FEATURES[:8] + ("estimated_cost",)
ACTIONS = ("bm25", "dense", "hybrid", "hybrid_rerank")
SCIENCE_TERMS = frozenset("assay cohort protein gene cell clinical trial dataset benchmark method model evidence result".split())
TOKEN = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", re.I)


def _entropy(scores):
    values = [max(0.0, float(value)) for value in scores]
    total = sum(values)
    if not values or total <= 1e-12:
        return 0.0
    probs = [value / total for value in values]
    return -sum(p * math.log(p) for p in probs if p > 0) / math.log(len(probs)) if len(probs) > 1 else 0.0


def lexical_features(query, hits, records):
    """Features computed after lexical retrieval and before any neural call."""
    tokens = [token.lower() for token in TOKEN.findall(query)]
    unique = set(tokens)
    scores = [max(0.0, 1.0 - float(hit.get("distance", 1.0))) for hit in hits[:10]]
    scores += [0.0] * max(0, 10 - len(scores))
    record_ids = {row.get("record_id") for row in records}
    result = {name: 0.0 for name in FEATURES}
    result.update(query_tokens=float(len(tokens)),
                  specificity=float(min(len(unique), 20) / 20),
                  scientific_terms=float(sum(token in SCIENCE_TERMS for token in unique)),
                  bm25_top=scores[0] if hits else 0.0,
                  bm25_margin=max(0.0, scores[0] - scores[1]),
                  bm25_entropy=_entropy(scores),
                  bm25_coverage=float(sum(score > 0 for score in scores) / min(10, max(1, len(records)))),
                  candidate_diversity=float(len({hit.get("document_id") for hit in hits[:10]}) / max(1, len(hits[:10]))),
                  estimated_cost=1.0)
    return result


def add_dense_features(features, lexical_ids, dense_hits):
    result = dict(features)
    scores = [max(0.0, 1.0 - float(hit.get("distance", 1.0))) for hit in dense_hits[:10]]
    result["dense_top"] = scores[0] if scores else 0.0
    result["dense_margin"] = max(0.0, scores[0] - scores[1]) if len(scores) > 1 else 0.0
    dense_ids = [hit.get("document_id") for hit in dense_hits[:10]]
    result["retrieval_disagreement"] = 1.0 - len(set(lexical_ids[:10]) & set(dense_ids)) / max(1, len(set(lexical_ids[:10]) | set(dense_ids)))
    return result


def vector(features, names=FEATURES):
    # Scaling is fixed and published, so runtime and trainer share exact semantics.
    scales = {"query_tokens": 20, "specificity": 1, "scientific_terms": 5,
              "bm25_top": 1, "bm25_margin": 1, "bm25_entropy": 1,
              "bm25_coverage": 1, "candidate_diversity": 1, "dense_top": 1,
              "dense_margin": 1, "retrieval_disagreement": 1, "estimated_cost": 10}
    return [max(-5.0, min(5.0, float(features.get(name, 0.0)) / scales[name])) for name in names]


def _solve(matrix, target, ridge=1e-3):
    """Small deterministic ridge regression via pivoted Gauss-Jordan elimination."""
    width = len(matrix[0])
    aug = [[sum(row[i] * row[j] for row in matrix) + (ridge if i == j else 0.0)
            for j in range(width)] + [sum(row[i] * y for row, y in zip(matrix, target))]
           for i in range(width)]
    for col in range(width):
        pivot = max(range(col, width), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            continue
        aug[col], aug[pivot] = aug[pivot], aug[col]
        scale = aug[col][col]
        aug[col] = [value / scale for value in aug[col]]
        for row in range(width):
            if row == col:
                continue
            factor = aug[row][col]
            aug[row] = [a - factor * b for a, b in zip(aug[row], aug[col])]
    return [row[-1] for row in aug]


def train_utility_model(rows, output, lambda_cost=0.0):
    """Fit quality-minus-cost utility from actual train-only action outcomes."""
    if not isinstance(rows, list) or len(rows) < 4:
        raise ValueError("At least four measured train rows are required.")
    if type(lambda_cost) not in (int, float) or not math.isfinite(lambda_cost) or lambda_cost < 0:
        raise ValueError("lambda_cost must be finite and non-negative.")
    ids, matrix = set(), []
    targets = {action: [] for action in ACTIONS}
    for row in rows:
        if row.get("split") != "train" or not isinstance(row.get("query_id"), str):
            raise ValueError("Router fitting accepts train-split rows only.")
        if row["query_id"] in ids:
            raise ValueError("Duplicate query IDs are not independent training observations.")
        ids.add(row["query_id"])
        features = row.get("features")
        outcomes = row.get("outcomes")
        if not isinstance(features, dict) or not isinstance(outcomes, dict):
            raise ValueError("Each row requires stage-available features and measured outcomes.")
        # Routing occurs after lexical features only; post-dense features are
        # intentionally excluded to prevent future-stage information leakage.
        matrix.append([1.0] + vector(features, PRE_DENSE))
        for action in ACTIONS:
            outcome = outcomes.get(action)
            if not isinstance(outcome, dict) or not all(k in outcome for k in ("quality", "cost")):
                raise ValueError(f"Missing measured quality/cost for {action}.")
            quality, cost = float(outcome["quality"]), float(outcome["cost"])
            if not math.isfinite(quality) or not math.isfinite(cost) or cost < 0:
                raise ValueError("Action outcomes must be finite, with non-negative cost.")
            targets[action].append(quality - lambda_cost * cost)
    models = {action: _solve(matrix, values) for action, values in targets.items()}
    payload = {"schema_version": 1, "algorithm": "ridge_utility_regression", "features": list(PRE_DENSE),
               "actions": list(ACTIONS), "lambda_cost": float(lambda_cost), "training_rows": len(rows),
               "training_query_ids_checksum": checksum(sorted(ids)), "models": models,
               "source_rows_checksum": checksum(rows)}
    payload["checksum"] = checksum(payload)
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(canonical_json(payload) + "\n", encoding="utf-8")
    return payload


class UtilityRouter:
    def __init__(self, path):
        self.path = Path(path)
        self.model = None

    def load(self):
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        claimed = payload.pop("checksum", None)
        if claimed != checksum(payload) or payload.get("schema_version") != 1:
            raise ValueError("Router checkpoint checksum or schema mismatch.")
        if payload.get("features") != list(PRE_DENSE) or payload.get("actions") != list(ACTIONS):
            raise ValueError("Router checkpoint feature/action schema mismatch.")
        if set(payload.get("models", {})) != set(ACTIONS):
            raise ValueError("Router checkpoint is missing an action model.")
        for weights in payload["models"].values():
            if len(weights) != len(PRE_DENSE) + 1 or any(not math.isfinite(float(w)) for w in weights):
                raise ValueError("Router weights are invalid.")
        payload["checksum"] = claimed
        self.model = payload
        return payload

    def select(self, features, available=ACTIONS):
        if self.model is None:
            self.load()
        scores = {}
        for action in available:
            if action not in self.model["models"]:
                continue
            scores[action] = sum(w * x for w, x in zip(self.model["models"][action], [1.0] + vector(features, PRE_DENSE)))
        if not scores:
            raise ValueError("No available policy action has a trained utility model.")
        selected = max(scores, key=lambda action: (scores[action], -ACTIONS.index(action)))
        return selected, scores


def select_budget_threshold(validation_rows, budget_fraction):
    """Choose a score threshold on validation data at a requested call budget."""
    if not isinstance(validation_rows, list) or not validation_rows:
        raise ValueError("Validation rows are required for threshold selection.")
    if type(budget_fraction) not in (int, float) or not 0 <= budget_fraction <= 1:
        raise ValueError("budget_fraction must be in [0,1].")
    if any(row.get("split") != "dev" for row in validation_rows):
        raise ValueError("Threshold selection accepts dev rows only.")
    ordered = sorted(float(row["benefit_score"]) for row in validation_rows)
    index = min(len(ordered) - 1, max(0, math.floor((1.0 - budget_fraction) * len(ordered))))
    return {"split": "dev", "budget_fraction": float(budget_fraction), "threshold": ordered[index],
            "validation_count": len(ordered), "validation_checksum": checksum(validation_rows)}


def evaluate_rerank_budget(rows, budgets=(0.10, 0.25, 0.50, 0.75, 1.0)):
    """Validation-only operating points; reports realized quality and call rate."""
    result = []
    for budget in budgets:
        selected = select_budget_threshold(rows, budget)
        threshold = selected["threshold"]
        reranked = [row for row in rows if float(row["benefit_score"]) >= threshold]
        result.append({**selected, "calls": len(reranked), "realized_budget": len(reranked) / len(rows),
                       "mean_measured_benefit": (sum(float(row["measured_benefit"]) for row in reranked) / len(rows)
                                                 if reranked else 0.0)})
    return result


def adaptive_retrieve(engine, records, query, top_k, dense_retrieve, model_path, reranker_path=None,
                      request_started=None, index_build_ms=0.0):
    """Run lexical first, then only the learned policy's selected expensive stage."""
    from research_lab.retrieval import ranked_hits
    started = request_started or __import__("time").perf_counter()
    lexical_started = __import__("time").perf_counter()
    lexical_hits = ranked_hits(engine, records, query, max(top_k, 10))
    lexical_elapsed = (__import__("time").perf_counter() - lexical_started) * 1000
    features = lexical_features(query, lexical_hits, records)
    result = {"hits": lexical_hits[:top_k], "mode": "legacy_bm25", "generation": False,
              "selected_action": "bm25", "reranking_decision": "not_selected",
              "fallback_reason": None, "evidence_sufficiency": "unvalidated",
              "router_features": {key: round(value, 6) for key, value in features.items()},
              "latency_ms": {"total": 0.0, "stages": {"index_validation_build": index_build_ms,
                                                         "lexical": lexical_elapsed}}}
    try:
        router = UtilityRouter(model_path)
        action, utilities = router.select(features)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result["fallback_reason"] = "router_model_unavailable"
        result["router_error"] = type(exc).__name__
        result["latency_ms"]["total"] = (__import__("time").perf_counter()-started)*1000
        return result
    result["selected_action"] = action
    result["requested_action"] = action
    result["predicted_utilities"] = {name: round(value, 6) for name, value in utilities.items()}
    if action == "bm25":
        result["hits"] = lexical_hits[:top_k]
        result["latency_ms"]["total"] = (__import__("time").perf_counter()-started)*1000
        return result

    dense_started = __import__("time").perf_counter()
    dense_result, dense_reason = dense_retrieve(query, records, max(top_k, 10))
    result["latency_ms"]["stages"]["dense"] = (__import__("time").perf_counter()-dense_started)*1000
    if not dense_result:
        result["selected_action"] = "bm25"
        result["fallback_reason"] = dense_reason or "dense_unavailable"
        result["hits"] = lexical_hits[:top_k]
        result["latency_ms"]["total"] = (__import__("time").perf_counter()-started)*1000
        return result
    dense_hits, dense_identity = dense_result
    result["dense_model"] = dense_identity
    enriched = add_dense_features(features, [hit["document_id"] for hit in lexical_hits], dense_hits)
    result["router_features"].update({key: round(enriched[key], 6) for key in ("dense_top", "dense_margin", "retrieval_disagreement")})
    if action == "dense":
        result["hits"] = dense_hits[:top_k]
        result["mode"] = "experimental_dense"
    else:
        fused_ids = _rrf([ [hit["document_id"] for hit in lexical_hits], [hit["document_id"] for hit in dense_hits] ])
        by_id = {hit["document_id"]: hit for hit in lexical_hits + dense_hits}
        result["hits"] = [dict(by_id[key], rank=rank, component_scores={"rrf_rank": rank})
                           for rank, key in enumerate(fused_ids[:top_k], 1)]
        result["mode"] = "adaptive_hybrid"
    if action == "hybrid_rerank":
        try:
            reranker = _load_reranker(reranker_path)
            candidates = fused_ids[:min(20, len(fused_ids))]
            by_id = {hit["document_id"]: hit for hit in lexical_hits + dense_hits}
            pairs = [(query, (by_id[key].get("title", "") + "\n" + by_id[key].get("text", ""))[:4000]) for key in candidates]
            rerank_started = __import__("time").perf_counter()
            scores = reranker.predict(pairs, batch_size=8, show_progress_bar=False)
            reranked = [key for _, key in sorted(zip(scores.tolist(), candidates), key=lambda row: (-float(row[0]), row[1]))]
            result["hits"] = [dict(by_id[key], rank=rank, component_scores={"cross_encoder": float(scores[candidates.index(key)])})
                               for rank, key in enumerate((reranked + fused_ids[len(candidates):])[:top_k], 1)]
            result["mode"] = "adaptive_hybrid_rerank"
            result["reranking_decision"] = "executed"
            result["latency_ms"]["stages"]["cross_encoder"] = (__import__("time").perf_counter()-rerank_started)*1000
        except Exception as exc:
            result["reranking_decision"] = "fallback"
            result["fallback_reason"] = "cross_encoder_unavailable"
            result["reranker_error"] = type(exc).__name__
    result["router_features"] = {key: round(value, 6) for key, value in enriched.items()}
    result["evidence_sufficiency"] = "unvalidated"
    result["latency_ms"]["total"] = (__import__("time").perf_counter()-started)*1000
    return result


def _rrf(rankings, constant=60):
    scores = {}
    for ranking in rankings:
        for rank, identifier in enumerate(ranking, 1):
            scores[identifier] = scores.get(identifier, 0.0) + 1 / (constant + rank)
    return sorted(scores, key=lambda identifier: (-scores[identifier], identifier))


_RERANKER = None


def _load_reranker(path=None):
    global _RERANKER
    if _RERANKER is not None:
        return _RERANKER
    from pathlib import Path
    from sentence_transformers import CrossEncoder
    target = Path(path) if path else Path(__file__).resolve().parents[2] / ".codex-test/research/reranker"
    if not (target / "model.safetensors").is_file():
        raise FileNotFoundError("Pinned local cross-encoder checkpoint is absent.")
    _RERANKER = CrossEncoder(str(target), device="cpu", local_files_only=True,
                             trust_remote_code=False, model_kwargs={"use_safetensors": True}, max_length=256)
    return _RERANKER
