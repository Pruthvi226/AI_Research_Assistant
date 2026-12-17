"""Exploratory dense caption retrieval on the frozen MuLMS association population."""

import argparse
import json
from pathlib import Path
import time

from benchmark_mulms_annotations import checksum, prepare


def benchmark(annotations, freeze_path, baseline_path, device):
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    from research_lab.evaluation import bootstrap_difference
    from research_lab.neural import ENCODER, ENCODER_LOCAL, ENCODER_REVISION

    frozen, candidates, targets = prepare(annotations)
    baseline = json.loads(baseline_path.read_text())
    if frozen != json.loads(freeze_path.read_text()) or frozen != baseline["freeze"]:
        raise ValueError("Caption and baseline populations must match the frozen manifest.")
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    torch.set_num_threads(4)
    start = time.perf_counter()
    model = SentenceTransformer(str(ENCODER_LOCAL), device=device, local_files_only=True, trust_remote_code=False,
                                model_kwargs={"use_safetensors": True})
    model.max_seq_length = 256
    load_ms = (time.perf_counter() - start) * 1000
    keys = sorted(candidates)
    start = time.perf_counter()
    matrix = model.encode([candidates[key]["caption"] for key in keys], batch_size=8,
                          normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
    index_ms = (time.perf_counter() - start) * 1000
    reference = {row["query_id"]: row["caption"] for row in baseline["per_query"]}
    results = []
    for query, positives in sorted(targets.items()):
        start = time.perf_counter()
        vector = model.encode(query, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        values = matrix @ vector
        if not np.isfinite(values).all():
            raise ValueError("Dense ranking produced a nonfinite similarity.")
        order = sorted(range(len(keys)), key=lambda i: (-values[i], keys[i]))[:10]
        ranking = [keys[i] for i in order]
        rank = next((i for i, key in enumerate(ranking, 1) if key in positives), None)
        metrics = {f"known_hit@{k}": int(rank is not None and rank <= k) for k in (1, 5, 10)}
        metrics["known_mrr@10"] = 1 / rank if rank else 0
        results.append({"query_id": checksum(query), "ranking": ranking, "known_targets": sorted(positives),
                        "known_rank": rank, "metrics": metrics, "elapsed_ms": (time.perf_counter() - start) * 1000})
    summaries = {}
    for metric in results[0]["metrics"]:
        candidate = [row["metrics"][metric] for row in results]
        lexical = [reference[row["query_id"]][metric] for row in results]
        summaries[metric] = {"dense": sum(candidate) / len(candidate), "lexical": sum(lexical) / len(lexical),
                             "exploratory_dense_minus_lexical": bootstrap_difference(lexical, candidate)}
    return {"scope": "exploratory known-target caption-only comparison; unlisted pairs are unjudged",
            "encoder": ENCODER, "revision": ENCODER_REVISION, "device": device, "max_tokens": 256,
            "model_load_ms": load_ms, "caption_index_ms": index_ms, "population": frozen,
            "peak_gpu_allocated_bytes": torch.cuda.max_memory_allocated() if device == "cuda" else None,
            "metrics": summaries, "per_query": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("freeze", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", choices=("cpu", "cuda"), required=True)
    args = parser.parse_args()
    report = benchmark(args.annotations, args.freeze, args.baseline, args.device)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
