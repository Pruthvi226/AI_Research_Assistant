"""Optional offline CPU neural experiments; imported only by explicit research CLI."""
from __future__ import annotations

import hashlib
import copy
import importlib.metadata
import json
from pathlib import Path
import random
import statistics
import sys
import tempfile
import time
import uuid

from research_lab.evaluation import bootstrap_difference, percentile, query_metrics
from research_lab.retrieval import handle, ranked_hits
from research_lab.schemas import canonical_json, checksum
from research_lab.storage import LabStore
from research_lab.worker import validate_queries

ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
ENCODER_REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
RERANKER = "cross-encoder/ms-marco-MiniLM-L6-v2"
RERANKER_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
RERANKER_LOCAL = Path(__file__).resolve().parents[2] / ".codex-test/research/reranker"
ENCODER_LOCAL = Path(__file__).resolve().parents[2] / ".codex-test/research/encoder"


def reciprocal_rank_fusion(rankings, constant=60):
    scores = {}
    for ranking in rankings:
        if len(ranking) != len(set(ranking)):
            raise ValueError("RRF rankings must contain unique document IDs.")
        for rank, document in enumerate(ranking, 1):
            scores[document] = scores.get(document, 0.0) + 1 / (constant + rank)
    return sorted(scores, key=lambda document: (-scores[document], document)), scores


def load_encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(str(ENCODER_LOCAL) if (ENCODER_LOCAL / "model.safetensors").is_file() else ENCODER,
                               revision=ENCODER_REVISION, device="cpu", local_files_only=True,
                               trust_remote_code=False, token=False, model_kwargs={"use_safetensors": True})


def runtime():
    import torch
    dependencies = {}
    for name in ("torch", "sentence-transformers", "transformers", "faiss-cpu", "safetensors", "numpy"):
        try:
            dependencies[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            dependencies[name] = None
    return {"python": sys.version.split()[0], "device": "cpu", "threads": torch.get_num_threads(),
            "dependencies": dependencies}


def train(config):
    """Actual shared-encoder contrastive updates and safe checkpoint/reload check."""
    import numpy as np
    import torch
    import torch.nn.functional as functional
    from sentence_transformers import SentenceTransformer
    if set(config) - {"pairs", "steps", "seed", "kind", "checkpoint_output", "output", "hard_negatives", "resume_from", "validation_pairs", "early_stopping_patience"}:
        raise ValueError("Unknown training configuration field; CPU pilot hyperparameters are fixed.")
    output = Path(config["checkpoint_output"]).resolve()
    if output.exists():
        raise ValueError("Checkpoint output must be a fresh directory.")
    seed = config.get("seed", 42)
    steps = config.get("steps", 1)
    if type(seed) is not int or type(steps) is not int or not 1 <= steps <= 20:
        raise ValueError("Seed must be an integer; CPU pilot supports 1–20 steps.")
    pairs = json.loads(Path(config["pairs"]).read_text(encoding="utf-8"))
    if not isinstance(pairs, list) or not 2 <= len(pairs) <= 128:
        raise ValueError("Training needs 2–128 explicit positive pairs.")
    for pair in pairs:
        if pair.get("split") != "train" or pair.get("license") not in {"synthetic", "CC-BY-SA-4.0", "CC-BY-4.0"}:
            raise ValueError("Training requires licensed train-only pairs.")
        if any(not isinstance(pair.get(k), str) or not 1 <= len(pair[k]) <= 20000 for k in ("query", "positive")):
            raise ValueError("Invalid training pair.")
    if len({pair["positive"] for pair in pairs}) != len(pairs):
        raise ValueError("Duplicate positives would introduce false in-batch negatives.")
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    torch.set_num_threads(4)
    resume = Path(config["resume_from"]).resolve() if config.get("resume_from") else None
    start_step = 0
    if resume:
        approved_root = (Path(__file__).resolve().parents[2] / ".codex-test/research").resolve()
        if not resume.is_relative_to(approved_root):
            raise ValueError("Resume requires a local research checkpoint.")
        resume_manifest = json.loads((resume / "training-manifest.json").read_text(encoding="utf-8"))
        if resume_manifest["pairs_checksum"] != checksum(pairs) or resume_manifest["base_revision"] != ENCODER_REVISION:
            raise ValueError("Resume dataset/model revision mismatch.")
        for name, expected in resume_manifest["files"].items():
            path = (resume / name).resolve()
            if not path.is_relative_to(resume) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("Resume checkpoint checksum mismatch.")
        model = SentenceTransformer(str(resume), device="cpu", local_files_only=True, trust_remote_code=False,
                                    model_kwargs={"use_safetensors": True})
        start_step = resume_manifest["checkpoint_step"]
    else:
        model = load_encoder()
    model.max_seq_length = 128
    parameter = next(model.parameters())
    before = parameter.detach().clone()
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
    if resume:
        from safetensors.torch import load_file
        tensors = load_file(str(resume / "optimizer.safetensors"))
        metadata = json.loads((resume / "optimizer.json").read_text(encoding="utf-8"))
        state = {int(index): value for index, value in metadata["scalars"].items()}
        for key, value in tensors.items():
            if key == "rng_state":
                continue
            _, index, name = key.split(".", 2)
            state.setdefault(int(index), {})[name] = value
        optimizer.load_state_dict({"state": state, "param_groups": metadata["param_groups"]})
        torch.set_rng_state(tensors["rng_state"])
    validation = []
    if config.get("validation_pairs"):
        validation = json.loads(Path(config["validation_pairs"]).read_text(encoding="utf-8"))
        if not isinstance(validation, list) or not 2 <= len(validation) <= 32 or any(pair.get("split") != "dev" for pair in validation):
            raise ValueError("Validation requires 2–32 dev-only pairs.")
        if {p["positive"] for p in pairs} & {p["positive"] for p in validation} or {p["query"] for p in pairs} & {p["query"] for p in validation}:
            raise ValueError("Exact train/dev leakage.")
    patience = config.get("early_stopping_patience", 3)
    if type(patience) is not int or not 1 <= patience <= 10:
        raise ValueError("Invalid early stopping patience.")
    negative_engine = None
    if config.get("hard_negatives"):
        from research_lab.retrieval import build_engine
        negative_engine = build_engine([{"title": "", "elements": [{"text": pair["positive"]}]} for pair in pairs])
    best, stale, validation_scores, checkpoint_step = None, 0, [], start_step
    mined_negative_count = 0
    losses = []
    start = time.perf_counter()
    model.train()
    for step in range(start_step, start_step + steps):
        batch = [pairs[(step * 4 + i) % len(pairs)] for i in range(min(4, len(pairs)))]
        optimizer.zero_grad(set_to_none=True)
        query_embeddings = functional.normalize(model(model.tokenize([pair["query"] for pair in batch]))["sentence_embedding"], p=2, dim=1)
        candidate_texts = [pair["positive"] for pair in batch]
        if negative_engine:
            for pair in batch:
                for negative, _ in negative_engine.search(pair["query"], top_k=len(pairs)):
                    negative = negative.lstrip("\n")
                    if negative not in candidate_texts and negative != pair["positive"]:
                        candidate_texts.append(negative)
                        mined_negative_count += 1
                        break
        positives = functional.normalize(model(model.tokenize(candidate_texts))["sentence_embedding"], p=2, dim=1)
        logits = query_embeddings @ positives.T / .05
        loss = functional.cross_entropy(logits, torch.arange(len(batch)))
        if not torch.isfinite(loss):
            raise ValueError("Nonfinite training loss.")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        losses.append(float(loss.detach()))
        checkpoint_step = step + 1
        if validation:
            model.eval()
            query_vectors = model.encode([p["query"] for p in validation], normalize_embeddings=True, show_progress_bar=False)
            doc_vectors = model.encode([p["positive"] for p in validation], normalize_embeddings=True, show_progress_bar=False)
            similarities = query_vectors @ doc_vectors.T
            mrr = statistics.mean(1 / (np.where(np.argsort(-row, kind="stable") == index)[0][0] + 1) for index, row in enumerate(similarities))
            validation_scores.append(float(mrr))
            if best is None or mrr > best[0] + 1e-9:
                best = (mrr, {key: value.detach().clone() for key, value in model.state_dict().items()}, copy.deepcopy(optimizer.state_dict()), torch.get_rng_state().clone(), checkpoint_step)
                stale = 0
            else:
                stale += 1
            model.train()
            if stale >= patience:
                break
    if best:
        _, weights, optimizer_state, rng_state, checkpoint_step = best
        model.load_state_dict(weights)
        optimizer.load_state_dict(optimizer_state)
        torch.set_rng_state(rng_state)
    delta = float((parameter.detach() - before).abs().max())
    if delta <= 0:
        raise ValueError("Training did not update weights.")
    model.eval()
    probe = [pairs[0]["query"], pairs[0]["positive"]]
    prediction = model.encode(probe, normalize_embeddings=True, show_progress_bar=False)
    # Publish only after training succeeds. Never save optimizer pickle.
    destination = output
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        output = Path(directory) / "checkpoint"
        output.mkdir()
        model.save_pretrained(str(output), safe_serialization=True)
        from safetensors.torch import save_file
        optimizer_state = optimizer.state_dict()
        optimizer_tensors = {"rng_state": torch.get_rng_state()}
        scalars = {}
        for index, values in optimizer_state["state"].items():
            scalars[str(index)] = {}
            for name, value in values.items():
                if torch.is_tensor(value):
                    optimizer_tensors[f"state.{index}.{name}"] = value.detach().cpu().contiguous()
                else:
                    scalars[str(index)][name] = value
        save_file(optimizer_tensors, str(output / "optimizer.safetensors"))
        (output / "optimizer.json").write_text(canonical_json({"param_groups": optimizer_state["param_groups"], "scalars": scalars}), encoding="utf-8")
        reloaded = SentenceTransformer(str(output), device="cpu", local_files_only=True, trust_remote_code=False,
                                       model_kwargs={"use_safetensors": True})
        reloaded_prediction = reloaded.encode(probe, normalize_embeddings=True, show_progress_bar=False)
        error = float(np.max(np.abs(prediction - reloaded_prediction)))
        if error > 1e-5:
            raise ValueError("Reloaded checkpoint prediction differs beyond tolerance.")
        files = {}
        for path in sorted(output.rglob("*")):
            if path.is_file():
                with path.open("rb") as stream:
                    files[path.relative_to(output).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
        result = {"kind": config.get("kind", "training_smoke"), "base_model": ENCODER, "base_revision": ENCODER_REVISION,
                  "model_license": "Apache-2.0", "pairs_checksum": checksum(pairs), "config_hash": checksum(config),
                  "pair_count": len(pairs), "steps": len(losses), "checkpoint_step": checkpoint_step,
                  "resumed_from_step": start_step, "hard_negatives": bool(negative_engine), "validation_mrr": validation_scores,
                  "mined_negative_count": mined_negative_count,
                  "early_stopped": len(losses) < steps, "seed": seed, "batch_size": min(4, len(pairs)),
                  "max_length": 128, "learning_rate": 2e-5, "temperature": .05, "losses": losses,
                  "max_parameter_delta": delta, "reload_max_abs_error": error, "reload_tolerance": 1e-5,
                  "training_seconds": time.perf_counter() - start, "runtime": runtime(), "files": files,
                  "limitations": ["CPU smoke/pilot; no convergence, quality gain or held-out model selection claimed.",
                                   "Single seed; mined negatives can contain unlabeled relevant evidence."]}
        (output / "training-manifest.json").write_text(canonical_json(result), encoding="utf-8")
        output.rename(destination)
    return result


def compare(config):
    if set(config) - {"database", "owner", "dataset_manifest", "queries", "split", "variants", "checkpoint", "output"}:
        raise ValueError("Unknown comparison configuration field.")
    store = LabStore(Path(config["database"]).resolve())
    version = json.loads(Path(config["dataset_manifest"]).read_text(encoding="utf-8"))["dataset_version_id"]
    queries = validate_queries(json.loads(Path(config["queries"]).read_text(encoding="utf-8")))
    return compare_dataset(store, config["owner"], version, queries, config)


def compare_dataset(store, owner, version, queries, config, progress=None):
    import faiss
    import numpy as np
    import torch
    from sentence_transformers import CrossEncoder, SentenceTransformer
    torch.set_num_threads(4)
    engine, records, index_manifest = handle(store, owner, version)
    queries = validate_queries(queries)
    ids = [record["record_id"] for record in records]
    if any(set(query["judgments"]) - set(ids) for query in queries):
        raise ValueError("Judgments reference documents outside the frozen corpus.")
    texts = [record["title"] + "\n" + record["elements"][0]["text"] for record in records]
    model = load_encoder()
    model.max_seq_length = 256
    started = time.perf_counter()
    vectors = model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False).astype("float32")
    dense_index = faiss.IndexFlatIP(vectors.shape[1])
    dense_index.add(vectors)
    build_seconds = time.perf_counter() - started
    reranker = None
    variants = config.get("variants", ["legacy_bm25", "dense", "rrf"])
    if any(variant not in {"legacy_bm25", "dense", "rrf", "rrf_rerank", "rrf_finetuned"} for variant in variants):
        raise ValueError("Unsupported comparison variant.")
    trained_model, trained_index, trained_manifest = None, None, None
    if "rrf_finetuned" in variants:
        checkpoint = Path(config["checkpoint"]).resolve()
        if not checkpoint.is_relative_to((Path(__file__).resolve().parents[2] / ".codex-test/research").resolve()):
            raise ValueError("Only a local research checkpoint is allowed.")
        trained_manifest = json.loads((checkpoint / "training-manifest.json").read_text(encoding="utf-8"))
        if trained_manifest["base_revision"] != ENCODER_REVISION:
            raise ValueError("Incompatible checkpoint base revision.")
        for name, expected_hash in trained_manifest["files"].items():
            path = (checkpoint / name).resolve()
            if not path.is_relative_to(checkpoint):
                raise ValueError("Unsafe checkpoint path.")
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected_hash:
                    raise ValueError("Checkpoint checksum mismatch.")
        trained_model = SentenceTransformer(str(checkpoint), device="cpu", local_files_only=True, trust_remote_code=False,
                                           model_kwargs={"use_safetensors": True})
        trained_model.max_seq_length = 256
        trained_vectors = trained_model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False).astype("float32")
        trained_index = faiss.IndexFlatIP(trained_vectors.shape[1])
        trained_index.add(trained_vectors)
    if "rrf_rerank" in variants:
        if not (RERANKER_LOCAL / "model.safetensors").is_file():
            raise ValueError("Pinned optional reranker is not downloaded; use scripts/download_research_models.py.")
        reranker = CrossEncoder(str(RERANKER_LOCAL), device="cpu", local_files_only=True,
                               trust_remote_code=False, model_kwargs={"use_safetensors": True}, max_length=256)
    all_rows = {variant: [] for variant in variants}
    text_by_id = dict(zip(ids, texts))
    for query in queries:
        if progress:
            progress()
        start = time.perf_counter()
        lexical = [hit["document_id"] for hit in ranked_hits(engine, records, query["text"], len(records))]
        lexical_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        vector = model.encode([query["text"]], normalize_embeddings=True, show_progress_bar=False).astype("float32")
        scores, positions = dense_index.search(vector, len(records))
        dense = [ids[position] for _, position in sorted(zip(scores[0].tolist(), positions[0].tolist()), key=lambda pair: (-pair[0], ids[pair[1]]))]
        dense_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        fused, _ = reciprocal_rank_fusion([lexical[:50], dense[:50]])
        fusion_ms = (time.perf_counter() - start) * 1000
        rankings = {"legacy_bm25": lexical, "dense": dense, "rrf": fused}
        times = {"legacy_bm25": lexical_ms, "dense": dense_ms, "rrf": lexical_ms + dense_ms + fusion_ms}
        if trained_model is not None:
            start = time.perf_counter()
            trained_vector = trained_model.encode([query["text"]], normalize_embeddings=True, show_progress_bar=False).astype("float32")
            trained_scores, trained_positions = trained_index.search(trained_vector, len(records))
            trained_dense = [ids[position] for _, position in sorted(zip(trained_scores[0].tolist(), trained_positions[0].tolist()), key=lambda pair: (-pair[0], ids[pair[1]]))]
            rankings["rrf_finetuned"], _ = reciprocal_rank_fusion([lexical[:50], trained_dense[:50]])
            times["rrf_finetuned"] = lexical_ms + (time.perf_counter() - start) * 1000
        if reranker:
            start = time.perf_counter()
            candidates = fused[:20]
            scores = reranker.predict([(query["text"], text_by_id[doc]) for doc in candidates], batch_size=8, show_progress_bar=False)
            reranked = [doc for _, doc in sorted(zip(scores.tolist(), candidates), key=lambda pair: (-pair[0], pair[1]))]
            rankings["rrf_rerank"] = reranked + fused[20:]
            times["rrf_rerank"] = times["rrf"] + (time.perf_counter() - start) * 1000
        for variant in variants:
            ranking = rankings[variant]
            all_rows[variant].append({"query_id": query["query_id"], "ranking": ranking,
                                      "metrics": query_metrics(ranking, query["judgments"]), "latency_ms": times[variant]})
    result = {"dataset_version_id": version, "dataset_checksum": index_manifest["dataset_checksum"],
              "query_checksum": checksum(queries), "config_hash": checksum(config), "split": config["split"],
              "kind": config.get("kind", "pilot"), "corpus_records": len(records), "query_count": len(queries),
              "encoder": {"name": ENCODER, "revision": ENCODER_REVISION, "dimension": vectors.shape[1], "normalization": "L2", "metric": "inner_product"},
              "reranker": {"name": RERANKER, "revision": RERANKER_REVISION} if reranker else None,
              "dense_build_seconds": build_seconds, "dense_vector_bytes": vectors.nbytes,
              "candidate_depth": 50, "rerank_depth": 20, "rrf_constant": 60,
              "runtime": runtime(), "variants": {}, "comparisons": {},
              "trained_checkpoint": checksum(trained_manifest) if trained_manifest else None,
              "source_code_hash": checksum(Path(__file__).read_text(encoding="utf-8")),
              "limitations": ["Training-partition convenience pilot; no official held-out scores or promotion evidence.",
                               "MAP for fusion is truncated to the union of two top-50 lists; compare nDCG@10 and Recall@10/50.",
                               "Latency excludes model/index loading; stages executed sequentially at concurrency one.",
                               "Single run, no training seeds or significance p-values. Secondary comparisons exploratory."]}
    for variant, rows in all_rows.items():
        metrics = {key: statistics.mean(row["metrics"][key] for row in rows) for key in rows[0]["metrics"]}
        times = [row["latency_ms"] for row in rows]
        result["variants"][variant] = {"metrics": metrics, "p50_ms": percentile(times, .5), "p95_ms": percentile(times, .95), "per_query": rows}
        if variant != "legacy_bm25" and "legacy_bm25" in all_rows:
            result["comparisons"][variant] = bootstrap_difference(
                [row["metrics"]["ndcg@10"] for row in all_rows["legacy_bm25"]], [row["metrics"]["ndcg@10"] for row in rows])
    result["checksum"] = checksum(result)
    return result
