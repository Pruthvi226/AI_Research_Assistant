"""Bounded local image-region extraction with native-caption provenance."""
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from threading import Lock

import fitz

from research_lab.schemas import checksum


_FIGURE_LOCKS = [Lock() for _ in range(32)]


def figure_lock(owner, document):
    return _FIGURE_LOCKS[int(checksum([owner, document])[:8], 16) % len(_FIGURE_LOCKS)]


def remove_figure_assets(output):
    if output.exists():
        shutil.rmtree(output)
    for pattern in (output.name[:4] + ".p-*", output.name + ".pending-*"):
        for abandoned in output.parent.glob(pattern):
            if abandoned.is_dir():
                shutil.rmtree(abandoned)


def extract_figures(pdf_path, output, max_pages=12):
    output = Path(output)
    if output.exists():
        return json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    output.parent.mkdir(parents=True, exist_ok=True)
    # Keep the temporary path short: output and image names are SHA-256 hashes,
    # and the previous full-name prefix exceeded Windows' default MAX_PATH.
    with TemporaryDirectory(prefix=output.name[:4] + ".p-", dir=output.parent) as directory:
        staging = Path(directory) / "figures"
        staging.mkdir()
        return _extract_to_staging(pdf_path, output, staging, max_pages)


def _extract_to_staging(pdf_path, output, staging, max_pages):
    figures = []
    with fitz.open(pdf_path) as document:
        if document.is_encrypted:
            raise ValueError("Encrypted PDFs are unsupported.")
        for page_number in range(min(len(document), max_pages)):
            page = document[page_number]
            captions = []
            for block in page.get_text("blocks"):
                if len(block) >= 5 and isinstance(block[4], str) and re.match(r"\s*(?:fig(?:ure)?\.?)[ \t]*\d", block[4], re.I):
                    captions.append({"bbox": list(block[:4]), "text": block[4].strip()[:4000]})
            seen = set()
            for image in page.get_image_info():
                rect = fitz.Rect(image["bbox"])
                if rect.is_empty or rect.is_infinite or rect.width * rect.height < 400:
                    continue
                geometry = tuple(round(value, 3) for value in rect)
                if geometry in seen:
                    continue
                seen.add(geometry)
                rotated = rect * page.rotation_matrix
                rotated &= page.rect
                if rotated.is_empty:
                    continue
                scale = min(1.5, (2000000 / (rotated.width * rotated.height)) ** .5)
                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=rotated, alpha=False)
                content = pixmap.tobytes("png")
                if len(content) > 8 * 1024 * 1024:
                    continue
                image_checksum = hashlib.sha256(content).hexdigest()
                element_id = checksum([page_number + 1, geometry, image_checksum])
                matches = [caption for caption in captions if 0 <= caption["bbox"][1] - rect.y1 <= 150
                           and min(rect.x1, caption["bbox"][2]) > max(rect.x0, caption["bbox"][0])]
                caption = min(matches, key=lambda value: value["bbox"][1] - rect.y1) if matches else None
                (staging / (element_id + ".png")).write_bytes(content)
                figures.append({"element_id": element_id, "type": "figure", "page": page_number + 1,
                                "bbox": list(rect), "coordinate_system": "unrotated_pdf_points",
                                "rotation": page.rotation, "checksum": image_checksum, "width": pixmap.width,
                                "height": pixmap.height, "caption": caption["text"] if caption else None,
                                "caption_bbox": caption["bbox"] if caption else None, "caption_source": "native_pdf_text" if caption else None,
                                "association": "nearest_below_heuristic" if caption else "missing",
                                "verification_status": "needs_review", "parser_version": "pymupdf-image-regions-v1"})
            if len(figures) > 200:
                raise ValueError("Figure count exceeds per-document budget.")
        result = {"schema_version": 1, "pages_examined": min(len(document), max_pages),
                  "total_pages": len(document), "figures": figures,
                  "limitations": ["Embedded image regions only; vector plot grouping/table extraction not implemented.",
                                   "Caption proximity is heuristic and requires manual review."]}
    (staging / "manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    try:
        staging.rename(output)
    except OSError:
        if not (output / "manifest.json").is_file():
            raise
        return json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    return result


def figure_folder(root, owner, document):
    root = Path(root) / "lab_figures"
    owner_hash, document_hash = checksum(owner), checksum(document)
    # Keep nested PNG paths below Windows' default MAX_PATH while retaining
    # access to full-hash directories created by earlier releases.
    legacy = root / owner_hash / document_hash
    compact = root / owner_hash[:32] / document_hash[:32]
    if legacy.exists() and not compact.exists():
        return legacy
    return compact
