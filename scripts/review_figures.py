"""Create blinded reviewer packets, collect labels, and compare independent exports."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import uuid

from freeze_figure_corpus import file_checksum

CATEGORIES = {
    "relevance": ["irrelevant", "related", "relevant", "directly_relevant"],
    "caption_link": ["wrong", "ambiguous", "correct"],
    "caption_correctness": ["incorrect", "minor_error", "correct"],
    "factual_consistency": ["contradicted", "unclear", "consistent"],
    "claim": ["contradicted", "insufficient", "supported"],
    "negative_page": ["no_figure", "figure_present", "unclear"],
}


def write_new(path, payload):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def valid_label(task, label):
    if task != "bbox":
        return isinstance(label, str) and label in CATEGORIES[task]
    return (isinstance(label, list) and len(label) == 4
            and all(type(n) in (int, float) and math.isfinite(n) and 0 <= n <= 1 for n in label)
            and label[0] < label[2] and label[1] < label[3])


def assign(items, reviewers, seed):
    if len(reviewers) < 2 or len(reviewers) != len(set(reviewers)) or any(not name.strip() for name in reviewers):
        raise ValueError("Specify at least two distinct reviewer codes.")
    if not isinstance(items, list) or not items:
        raise ValueError("Provide a nonempty list of assigned review items.")
    if any(not isinstance(row, dict) or set(row) != {"id", "task", "prompt", "asset"}
           or any(not isinstance(value, str) or not value.strip() for value in row.values())
           or row["task"] not in CATEGORIES.keys() | {"bbox"} for row in items):
        raise ValueError("Each item needs id, task, prompt and asset strings and a supported task.")
    if len({row["id"] for row in items}) != len(items):
        raise ValueError("Review item IDs must be unique.")
    rng = random.Random(seed)
    assignment = {}
    packets = {}
    for reviewer in reviewers:
        rows = []
        mapping = {}
        shuffled = list(items)
        rng.shuffle(shuffled)
        for row in shuffled:
            token = uuid.uuid4().hex
            mapping[token] = row["id"]
            rows.append({**row, "id": token})
        packets[reviewer] = {"reviewer": reviewer, "items": rows}
        assignment[reviewer] = {
            "items": mapping,
            "packet_sha256": sha256(packet_bytes(packets[reviewer])).hexdigest(),
        }
    return {"schema_version": 1, "tasks": {row["id"]: row["task"] for row in items},
            "reviewers": assignment}, packets


def packet_bytes(packet):
    return (json.dumps(packet, indent=2, ensure_ascii=False) + "\n").encode()


def collect(packet, packet_sha256):
    print(f"Reviewer {packet['reviewer']}. Enter one label per item. Use caption-free evidence for relevance.")
    entries = {}
    for item in packet["items"]:
        task = item["task"]
        print(f"\n{task}: {item['prompt']}\nAsset: {item['asset']}")
        if task == "bbox":
            print("Enter a JSON array [left, top, right, bottom] normalized to the displayed page.")
        else:
            print(" | ".join(CATEGORIES[task]))
        while True:
            value = input("> ").strip()
            try:
                label = json.loads(value) if task == "bbox" else value
            except ValueError:
                label = None
            if valid_label(task, label):
                entries[item["id"]] = label
                break
            print("Enter a valid label.")
    return {"reviewer": packet["reviewer"], "packet_sha256": packet_sha256, "entries": entries}


def box_iou(left, right):
    width = max(0, min(left[2], right[2]) - max(left[0], right[0]))
    height = max(0, min(left[3], right[3]) - max(left[1], right[1]))
    area = lambda box: (box[2] - box[0]) * (box[3] - box[1])
    intersection = width * height
    return intersection / (area(left) + area(right) - intersection)


def compare(assignment, exports):
    labels = {}
    for report in exports:
        reviewer = report["reviewer"]
        slot = assignment["reviewers"][reviewer]
        records = report["entries"]
        if reviewer in labels or report["packet_sha256"] != slot["packet_sha256"]:
            raise ValueError("Duplicate export or incorrect reviewer packet hash.")
        if records.keys() != slot["items"].keys():
            raise ValueError("Export must label every assigned item exactly once.")
        labels[reviewer] = {}
        for pseudonym, value in records.items():
            item = slot["items"][pseudonym]
            if not valid_label(assignment["tasks"][item], value):
                raise ValueError(f"Invalid {assignment['tasks'][item]} label.")
            labels[reviewer][item] = value

    if len(labels) != 2:
        raise ValueError("Compare exactly two independent exports at a time.")
    left, right = labels.values()
    disagreements, summary = [], {}
    for task in sorted(set(assignment["tasks"].values())):
        items = [item for item, kind in assignment["tasks"].items() if kind == task]
        a, b = [left[item] for item in items], [right[item] for item in items]
        if task == "bbox":
            overlaps = [box_iou(x, y) for x, y in zip(a, b)]
            summary[task] = {"count": len(items), "mean_iou": sum(overlaps) / len(items)}
            disagreements.extend(item for item, overlap in zip(items, overlaps) if overlap < 0.5)
        else:
            observed = sum(x == y for x, y in zip(a, b)) / len(items)
            expected = sum(a.count(label) * b.count(label) for label in CATEGORIES[task]) / len(items) ** 2
            summary[task] = {"count": len(items), "agreement": observed,
                             "cohen_kappa": (observed - expected) / (1 - expected) if expected < 1 else None}
            disagreements.extend(item for item in items if left[item] != right[item])
    return {"reviewers": list(labels), "agreement": summary,
            "adjudication_queue": [{"item": item, "task": assignment["tasks"][item],
                                    "labels": {reviewer: values[item] for reviewer, values in labels.items()}}
                                   for item in disagreements]}


def adjudicate(queue, decisions):
    outstanding = {row["item"]: row["task"] for row in queue["adjudication_queue"]}
    if not isinstance(decisions, list) or len(decisions) != len(outstanding):
        raise ValueError("Supply one adjudication per disagreement.")
    seen = set()
    for row in decisions:
        item = row["item"]
        if item in seen or item not in outstanding or not valid_label(outstanding[item], row["label"]):
            raise ValueError("Unexpected item or invalid adjudication label.")
        if not isinstance(row["reason"], str) or not row["reason"].strip():
            raise ValueError("Each adjudication needs a rationale.")
        seen.add(item)
    return {"schema_version": 1, "decisions": decisions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    packets = sub.add_parser("assign")
    packets.add_argument("items", type=Path)
    packets.add_argument("output", type=Path)
    packets.add_argument("--reviewers", nargs="+", required=True)
    packets.add_argument("--seed", type=int, default=42)
    collect_parser = sub.add_parser("review")
    collect_parser.add_argument("packet", type=Path)
    collect_parser.add_argument("output", type=Path)
    comparison = sub.add_parser("compare")
    comparison.add_argument("assignment", type=Path)
    comparison.add_argument("exports", type=Path, nargs=2)
    comparison.add_argument("output", type=Path)
    decision = sub.add_parser("adjudicate")
    decision.add_argument("comparison", type=Path)
    decision.add_argument("decisions", type=Path)
    decision.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "assign":
            if any(not name.isascii() or not name.replace("-", "").isalnum() for name in args.reviewers):
                raise ValueError("Reviewer codes use only ASCII letters, digits or hyphens.")
            key, assigned = assign(read(args.items), args.reviewers, args.seed)
            args.output.mkdir()
            write_new(args.output / "coordinator.json", key)
            for reviewer, packet in assigned.items():
                write_new(args.output / f"review-{reviewer}.json", packet)
        elif args.command == "review":
            write_new(args.output, collect(read(args.packet), file_checksum(args.packet)))
        elif args.command == "compare":
            write_new(args.output, compare(read(args.assignment), [read(path) for path in args.exports]))
        else:
            write_new(args.output, adjudicate(read(args.comparison), read(args.decisions)))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
