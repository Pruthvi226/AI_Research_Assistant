"""Create a small real document for local/browser workflow verification."""
from io import BytesIO
from pathlib import Path

import fitz
from PIL import Image


def main():
    target = Path(__file__).resolve().parents[1] / '.codex-test' / 'workflow-fixture.pdf'
    target.parent.mkdir(parents=True, exist_ok=True)
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_textbox(fitz.Rect(40, 40, 550, 800), '\n'.join([
        'Retrieval Study', 'Abstract',
        'We propose a lexical retrieval approach for research assistants. The method ranks document sentences by token overlap.',
        'Methodology', 'Our algorithm indexes paragraphs and retrieves relevant passages. The dataset contains 120 public papers.',
        'Results', 'The evaluation reports precision of 0.82 on the dataset. Retrieval improves evidence selection.',
        'Limitations', 'A limitation is the small evaluation dataset. Future work should evaluate multilingual papers.',
    ]), fontsize=11)
    for number, (color, caption) in enumerate([
        ("navy", "Blue validation region"),
        ("green", "Green training region"),
    ], start=1):
        page = pdf.new_page()
        with BytesIO() as image_bytes:
            Image.new("RGB", (200, 100), color).save(image_bytes, format="PNG")
            page.insert_image(fitz.Rect(40, 60, 240, 160), stream=image_bytes.getvalue())
        page.insert_text((40, 180), f"Figure {number}: {caption}.")
    pdf.save(target)
    pdf.close()
    print(target)


if __name__ == '__main__':
    main()
