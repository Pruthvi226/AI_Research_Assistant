"""Compare five retrieval modes on the frozen rights-reviewed nine-figure replay."""
import argparse
from collections import Counter
import json
from math import log
from pathlib import Path
import subprocess
import time

import numpy as np
from PIL import Image
import torch
from transformers import AutoModel, AutoProcessor, AutoTokenizer, CLIPModel

from freeze_figure_corpus import freeze
from level_b_neural_claims import file_sha
from level_b_scifact import normalize, write


def lexical(queries, texts):
    documents = [Counter(normalize(text).split()) for text in texts]
    sizes = [sum(counts.values()) for counts in documents]
    mean = np.mean(sizes)
    frequency = Counter(token for counts in documents for token in counts)
    rows = []
    for q in queries:
        scores = []
        for counts, length in zip(documents, sizes):
            score = 0.
            for term in set(normalize(q).split()):
                if counts[term]:
                    df = frequency[term]
                    idf = log(1 + (len(documents) - df + .5) / (df + .5))
                    score += idf * counts[term] * 2.5 / (counts[term] + 1.5 * (.25 + .75 * length / mean))
            scores.append(score)
        rows.append(scores)
    return np.asarray(rows)


@torch.inference_mode()
def dense(path, queries, captions):
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    model = AutoModel.from_pretrained(path, local_files_only=True, use_safetensors=True).cuda().eval()
    tokens = tokenizer(queries + captions, padding=True, truncation=True, max_length=256,
                       return_tensors="pt").to("cuda")
    mask = tokens["attention_mask"].unsqueeze(-1)
    hidden = model(**tokens).last_hidden_state
    vectors = torch.nn.functional.normalize((hidden * mask).sum(dim=1) / mask.sum(dim=1), dim=1)
    return (vectors[:len(queries)] @ vectors[len(queries):].T).cpu().numpy()


@torch.inference_mode()
def vision(path, queries, images):
    processor = AutoProcessor.from_pretrained(path, local_files_only=True)
    model = CLIPModel.from_pretrained(path, local_files_only=True, use_safetensors=True).cuda().eval()
    features = processor(text=queries, images=images, padding=True, truncation=True, max_length=77,
                         return_tensors="pt").to("cuda")
    return model(**features).logits_per_text.cpu().numpy()


def ranking(scores):
    return np.argsort(-scores, axis=1, kind="stable")


def summarize(ranks, targets):
    return np.array([np.flatnonzero(order == target)[0] + 1 for order, target in zip(ranks, targets)])


def statistics(ranks):
    return {"hit_at_1": float((ranks <= 1).mean()), "hit_at_3": float((ranks <= 3).mean()),
            "hit_at_5": float((ranks <= 5).mean()), "mrr": float((1 / ranks).mean())}


def main(args):
    index = args.corpus / "reviewed.jsonl"
    manifest = args.corpus / "frozen.json"
    if freeze(index, args.corpus / "images") != json.loads(manifest.read_text()):
        raise ValueError("Gallery differs from the rights-reviewed freeze.")
    items = sorted((json.loads(line) for line in index.read_text().splitlines()),
                   key=lambda item: (item["paper_id"], item["figure_id"]))
    gallery = [row["paper_id"] + "/" + row["figure_id"] for row in items]
    replay = json.loads(args.queries.read_text())
    queries = [row["text"] for row in replay["queries"]]
    targets = [gallery.index(row["target"]) for row in replay["queries"]]
    captions = [row["caption"] for row in items]
    assets = [args.corpus / "images" / row["asset"] for row in items]
    images = []
    for path in assets:
        with Image.open(path) as source:
            images.append(source.convert("RGB"))
    times, methods = {}, {}

    def measure(label, action):
        torch.cuda.synchronize()
        start = time.perf_counter()
        methods[label] = ranking(action())
        torch.cuda.synchronize()
        times[label] = (time.perf_counter() - start) * 1000

    def ocr():
        outputs = [subprocess.run(["tesseract", str(path), "stdout", "-l", "eng", "--psm", "11"],
                                  capture_output=True, text=True, check=True, timeout=30).stdout for path in assets]
        return lexical(queries, outputs)

    measure("caption_bm25", lambda: lexical(queries, captions))
    measure("dense_captions", lambda: dense(args.dense, queries, captions))
    measure("ocr_bm25", ocr)
    measure("visual_clip", lambda: vision(args.clip, queries, images))
    component_ranks = [np.argsort(result, axis=1) + 1 for result in methods.values()]
    measure("equal_rrf", lambda: sum(1 / (60 + ranks) for ranks in component_ranks))
    per_method = {method: summarize(ranks, targets) for method, ranks in methods.items()}
    baseline = per_method["caption_bm25"]
    paper_ids = np.array([gallery[i].split("/")[0] for i in targets])
    groups = [np.flatnonzero(paper_ids == paper) for paper in sorted(set(paper_ids))]
    rng = np.random.default_rng(42)
    pooled = [np.concatenate([groups[i] for i in sampled])
              for sampled in rng.integers(len(groups), size=(2000, len(groups)))]
    result = {}
    for method, ranks in per_method.items():
        delta = (1 / ranks - 1 / baseline)
        result[method] = {**statistics(ranks), "ranks": ranks.tolist(),
                          "mrr_delta_vs_bm25_paper_bootstrap_ci95":
                              np.quantile([delta[sample].mean() for sample in pooled], [.025, .975]).tolist(),
                          "cold_gallery_and_query_batch_ms": times[method]}
    write(args.output, {"scope": replay["scope"], "gallery": gallery, "queries_sha256": file_sha(args.queries),
          "frozen_gallery_sha256": file_sha(manifest), "hardware": torch.cuda.get_device_name(),
          "model_file_sha256": {path.name: {f.name: file_sha(f) for f in sorted(path.iterdir()) if f.is_file()}
                                for path in (args.dense, args.clip)},
          "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(),
          "ocr_version": subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0],
          "paper_clusters": len(groups), "methods": result,
          "limitations": ["Only three papers and nine author-derived queries.",
                          "Zero-score ties retain fixed gallery order; incidental known-target hits are possible.",
                          "The batch timing includes model load or OCR extraction. It is not online serving latency.",
                          "No independent OCR reference transcripts or graded relevance judgments."]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "queries", "dense", "clip", "output"):
        parser.add_argument(name, type=Path)
    main(parser.parse_args())
