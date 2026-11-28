"""Freeze and score positive-only MuLMS-Img caption and transcription diagnostics."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

REVISION = "22b093f1981a68a2ddbc531f5076549071f02441"


def checksum(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def prepare(root):
    candidates, targets, files = {}, defaultdict(set), {}
    papers = defaultdict(set)
    for split in ("train", "dev", "test"):
        directory = root / split
        annotations = sorted(directory.glob("*.json"))
        if not annotations:
            raise ValueError(f"Official split {split} was empty.")
        for path in annotations:
            raw = path.read_bytes()
            files[f"{split}/{path.name}"] = hashlib.sha256(raw).hexdigest()
            paper = re.split(r"-figure", path.stem, flags=re.I)[0]
            papers[paper].add(split)
            if split != "test":
                continue
            row = json.loads(raw)
            published = row["task3"]["output"]
            blocks = (row["task2"] or {}).get("output", {}).get("text_blocks", [])
            transcription = " ".join(block["text"].strip() for block in blocks if block["text"].strip())
            caption = published.get("caption", "").strip()
            if not caption or not transcription:
                continue
            candidates[path.stem] = {"caption": caption, "transcription": transcription}
            for query in published["queries"]:
                normalized = " ".join(query.casefold().split())
                if normalized:
                    targets[normalized].add(path.stem)
    if not candidates or not targets:
        raise ValueError("No paired test annotations.")
    overlap = {paper: sorted(groups) for paper, groups in papers.items() if len(groups) > 1}
    metadata = {
        "revision": REVISION,
        "annotation_files_sha256": checksum(files),
        "split_file_counts": {split: sum(p.startswith(split + "/") for p in files) for split in ("train", "dev", "test")},
        "paper_prefix_overlap": overlap,
        "candidate_ids": sorted(candidates),
        "paired_payload_sha256": checksum([candidates, {query: sorted(ids) for query, ids in targets.items()}]),
        "query_count": len(targets),
    }
    return metadata, candidates, targets


def score(candidates, targets):
    from research_lab.evaluation import bootstrap_difference
    from research_lab.retrieval import build_engine

    rows = [{"query_id": checksum(query), "known_targets": sorted(targets[query])} for query in sorted(targets)]
    for method in ("caption", "transcription"):
        texts = defaultdict(list)
        for identifier in sorted(candidates):
            texts["\n" + candidates[identifier][method]].append(identifier)
        engine = build_engine([{"title": "", "elements": [{"text": text[1:]}]} for text in texts])
        for query, row in zip(sorted(targets), rows):
            ranking = [identifier for chunk, _ in engine.search(query, top_k=10) for identifier in texts[chunk]][:10]
            rank = next((index for index, identifier in enumerate(ranking, 1) if identifier in targets[query]), None)
            row[method] = {"ranking": ranking, **{f"known_hit@{k}": int(rank is not None and rank <= k) for k in (1, 5, 10)},
                           "known_mrr@10": 1 / rank if rank else 0}
    metrics = {}
    for metric in ("known_hit@1", "known_hit@5", "known_hit@10", "known_mrr@10"):
        left, right = ([row[method][metric] for row in rows] for method in ("caption", "transcription"))
        metrics[metric] = {"caption_bm25": sum(left) / len(left), "human_transcription_bm25": sum(right) / len(right),
                           "exploratory_transcription_minus_caption": bootstrap_difference(left, right)}
    return {"metrics": metrics, "per_query": rows,
            "scope": "positive-only association diagnostic; all unlisted pairs are unjudged"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "score"))
    parser.add_argument("annotations", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        metadata, candidates, targets = prepare(args.annotations)
        if args.action == "freeze":
            with args.manifest.open("x", encoding="utf-8") as out:
                json.dump(metadata, out, indent=2)
        else:
            if args.output is None or json.loads(args.manifest.read_text()) != metadata:
                raise ValueError("Scoring requires a matching frozen manifest and a fresh output path.")
            report = {"freeze": metadata, **score(candidates, targets)}
            with args.output.open("x", encoding="utf-8") as out:
                json.dump(report, out, indent=2)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
