"""Render the current manuscript Markdown into a print-ready research PDF."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

from scripts.render_scientia4_pdfs import parse_report, register_fonts, styles


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research" / "manuscript" / "SCIENTIA_AI.md"
OUTPUT = ROOT / "research" / "manuscript" / "SCIENTIA_AI.pdf"


def page_chrome(canvas, document):
    """Use the current manuscript edition in its page footer."""
    canvas.saveState()
    page_w, _ = letter
    canvas.setStrokeColor(colors.HexColor("#D5DED8"))
    canvas.line(0.72 * inch, 0.62 * inch, page_w - 0.72 * inch, 0.62 * inch)
    canvas.setFillColor(colors.HexColor("#52606D"))
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(0.72 * inch, 0.43 * inch, "Scientia AI 5.0 | Research and engineering report")
    canvas.drawRightString(page_w - 0.72 * inch, 0.43 * inch, str(document.page))
    canvas.restoreState()


def main():
    register_fonts()
    style_map = styles()
    doc = BaseDocTemplate(str(OUTPUT), pagesize=letter, rightMargin=.72*inch, leftMargin=.72*inch,
                          topMargin=.68*inch, bottomMargin=.82*inch,
                          title="Scientia AI 5.0: Research Manuscript", author="Scientia AI project")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="manuscript")
    doc.addPageTemplates([PageTemplate(id="manuscript", frames=frame, onPage=page_chrome)])
    doc.build(parse_report(SOURCE, style_map))
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
