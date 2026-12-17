"""Render and summarize the Scientia 4 PDFs for visual review."""
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "output" / "pdf"
RENDER_DIR = ROOT / "tmp" / "pdfs" / "rendered"
RENDER_DIR.mkdir(parents=True, exist_ok=True)

for pdf_path in sorted(PDF_DIR.glob("SCIENTIA_4_*.pdf")):
    document = pymupdf.open(pdf_path)
    pages = []
    print(f"{pdf_path.name}: pages={len(document)} chars={[len(page.get_text()) for page in document]}")
    for index, page in enumerate(document):
        image_path = RENDER_DIR / f"{pdf_path.stem}-{index + 1:02}.png"
        page.get_pixmap(matrix=pymupdf.Matrix(0.8, 0.8), alpha=False).save(image_path)
        image = Image.open(image_path).convert("RGB")
        image.thumbnail((620, 800))
        bordered = ImageOps.expand(image, border=5, fill="#CBD5CF")
        pages.append(bordered)
    columns = 2 if len(pages) > 1 else 1
    cell_w = max(page.width for page in pages)
    cell_h = max(page.height for page in pages)
    rows = (len(pages) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), "#E8EEE9")
    for index, page in enumerate(pages):
        sheet.paste(page, ((index % columns) * cell_w, (index // columns) * cell_h))
    montage_path = RENDER_DIR / f"{pdf_path.stem}-contact.png"
    sheet.save(montage_path)
    print(montage_path)
