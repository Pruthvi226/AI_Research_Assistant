"""Render the current manuscript Markdown into a print-ready research PDF."""
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

from scripts.render_scientia4_pdfs import page_chrome, parse_report, register_fonts, styles


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research" / "manuscript" / "SCIENTIA_AI.md"
OUTPUT = ROOT / "research" / "manuscript" / "SCIENTIA_AI.pdf"


def main():
    register_fonts()
    style_map = styles()
    doc = BaseDocTemplate(str(OUTPUT), pagesize=letter, rightMargin=.72*inch, leftMargin=.72*inch,
                          topMargin=.68*inch, bottomMargin=.82*inch,
                          title="Scientia AI: Research Manuscript", author="Scientia AI project")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="manuscript")
    doc.addPageTemplates([PageTemplate(id="manuscript", frames=frame, onPage=page_chrome)])
    doc.build(parse_report(SOURCE, style_map))
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
