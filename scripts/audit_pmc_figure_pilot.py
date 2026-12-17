"""Flag near-duplicate images and DOI aliases in a frozen PMC acquisition."""

import argparse
from itertools import combinations
import json
from pathlib import Path

from PIL import Image, ImageOps

from freeze_figure_corpus import freeze


def difference_hash(path):
    with Image.open(path) as source:
        gray = ImageOps.exif_transpose(source).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        pixels = gray.tobytes()
    result = 0
    for row in range(8):
        for column in range(8):
            offset = row * 9 + column
            result = (result << 1) | (pixels[offset] > pixels[offset + 1])
    return result


def audit(corpus):
    index = corpus / "reviewed.jsonl"
    assets = corpus / "images"
    manifest = freeze(index, assets)
    if manifest != json.loads((corpus / "frozen.json").read_text()):
        raise ValueError("Pilot corpus does not match the frozen manifest.")
    records = [json.loads(line) for line in index.read_text().splitlines() if line.strip()]
    articles = json.loads((corpus / "sources.json").read_text())
    by_doi = {}
    for article in articles:
        doi = article["doi"]
        if doi:
            by_doi.setdefault(doi.strip().lower(), []).append(article["version"])

    ids, hashes = [], []
    for record in records:
        ids.append((record["paper_id"] + "/" + record["figure_id"], record["split"]))
        hashes.append(difference_hash(assets / record["asset"]))
    flags = []
    for a, b in combinations(range(len(records)), 2):
        distance = (hashes[a] ^ hashes[b]).bit_count()
        if distance <= 6:
            flags.append({"left": ids[a][0], "right": ids[b][0], "across_splits": ids[a][1] != ids[b][1],
                          "hamming_distance": distance})
    return {"method": "64-bit grayscale difference hash", "flag_threshold": 6,
            "source_index_sha256": manifest["source_index_sha256"], "figure_count": len(records),
            "compared_pairs": len(records) * (len(records) - 1) // 2,
            "missing_dois": [article["version"] for article in articles if not article["doi"]],
            "doi_aliases": {doi: versions for doi, versions in by_doi.items() if len(versions) > 1},
            "flagged_pairs": flags}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.corpus)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
