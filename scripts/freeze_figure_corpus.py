"""Freeze an explicitly rights-reviewed PMC figure corpus before evaluation."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unicodedata

from PIL import Image

SPLITS = {"train", "validation", "test"}
REUSE_LICENSES = {
    "https://creativecommons.org/licenses/by/4.0/",
    "https://creativecommons.org/publicdomain/zero/1.0/",
}
FIELDS = {
    "paper_id", "figure_id", "split", "caption", "asset", "asset_sha256",
    "article_license", "figure_license", "rights_evidence", "attribution",
}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def file_checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def freeze(index, assets):
    root = assets.resolve(strict=True)
    paper_splits = {}
    counts = dict.fromkeys(sorted(SPLITS), 0)
    identities, images, captions = set(), set(), set()
    records = []
    source = index.read_bytes()
    for number, line in enumerate(source.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict) or row.keys() != FIELDS:
                raise ValueError("Unexpected record fields")
            if any(not isinstance(value, str) or not value.strip() for value in row.values()):
                raise ValueError("Fields must be nonempty strings")
            paper, figure, split = row["paper_id"], row["figure_id"], row["split"]
            if not re.fullmatch(r"PMC[1-9][0-9]*", paper) or split not in SPLITS:
                raise ValueError("Invalid PMC ID or partition")
            if (paper, figure) in identities:
                raise ValueError("Duplicate figure ID")
            if paper_splits.setdefault(paper, split) != split:
                raise ValueError("Paper appears in more than one partition")
            if any(row[field] not in REUSE_LICENSES for field in ("article_license", "figure_license")):
                raise ValueError("Both article and figure require an allowlisted reuse license")
            if not re.fullmatch(rf"https://pmc\.ncbi\.nlm\.nih\.gov/articles/{paper}/(?:#[^\s]+)?", row["rights_evidence"]):
                raise ValueError("Rights evidence must link to the source PMC article")
            relative = Path(row["asset"])
            if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() not in IMAGE_SUFFIXES:
                raise ValueError("Invalid relative image path")
            asset = (root / relative).resolve(strict=True)
            if not asset.is_relative_to(root) or not asset.is_file():
                raise ValueError("Asset must be a file within the corpus")
            image_hash = file_checksum(asset)
            if image_hash != row["asset_sha256"]:
                raise ValueError("Image checksum mismatch")
            with Image.open(asset) as image:
                if image.format not in {"JPEG", "PNG", "TIFF", "WEBP"}:
                    raise ValueError("Unsupported image format")
                image.verify()
            caption = " ".join(unicodedata.normalize("NFKC", row["caption"]).casefold().split())
            caption_hash = hashlib.sha256(caption.encode()).hexdigest()
            if image_hash in images or caption_hash in captions:
                raise ValueError("Duplicate image or normalized caption")
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise ValueError(f"Line {number}: {exc}") from exc

        identities.add((paper, figure))
        images.add(image_hash)
        captions.add(caption_hash)
        counts[split] += 1
        records.append({key: row[key] for key in sorted(FIELDS - {"caption", "asset"})} | {"caption_sha256": caption_hash})

    if not all(counts.values()):
        raise ValueError("All three partitions must contain at least one figure")
    return {
        "schema_version": 1,
        "source_index_sha256": hashlib.sha256(source).hexdigest(),
        "figure_counts": counts,
        "paper_counts": {split: sum(value == split for value in paper_splits.values()) for split in sorted(SPLITS)},
        "figures": sorted(records, key=lambda row: (row["paper_id"], row["figure_id"])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="Rights-reviewed JSONL index")
    parser.add_argument("assets", type=Path, help="Directory containing reviewed image files")
    parser.add_argument("output", type=Path, help="New manifest path")
    args = parser.parse_args()
    try:
        manifest = freeze(args.index, args.assets)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
            staged = Path(folder) / "manifest.json"
            staged.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            # Link only a complete manifest and preserve an earlier freeze.
            args.output.hardlink_to(staged)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
