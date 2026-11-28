"""Measure real Tesseract processing on the existing rights-reviewed PMC seed."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

from freeze_figure_corpus import freeze


def run(corpus):
    index = corpus / "reviewed.jsonl"
    assets = corpus / "images"
    if freeze(index, assets) != json.loads((corpus / "frozen.json").read_text()):
        raise ValueError("The pilot does not match its frozen manifest.")
    version = subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0]
    results = []
    for line in index.read_text().splitlines():
        row = json.loads(line)
        start = time.perf_counter()
        process = subprocess.run(["tesseract", str(assets / row["asset"]), "stdout", "-l", "eng", "--psm", "11"],
                                 capture_output=True, check=True, timeout=30)
        output = " ".join(process.stdout.decode("utf-8").split())
        results.append({"figure_id": row["paper_id"] + "/" + row["figure_id"],
                        "split": row["split"], "asset_sha256": row["asset_sha256"],
                        "text_sha256": sha256(output.encode()).hexdigest(), "characters": len(output),
                        "elapsed_ms": (time.perf_counter() - start) * 1000})
    return {"engine": version, "language": "eng", "page_segmentation_mode": 11,
            "scope": "rights-reviewed PMC acquisition seed; no retrieval or transcription ground truth",
            "figure_count": len(results), "nonempty": sum(bool(row["characters"]) for row in results),
            "figures": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(args.corpus)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
