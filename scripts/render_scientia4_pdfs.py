"""Render the Scientia 4 report and eight-slide outline to print-ready PDFs."""
from __future__ import annotations

from html import escape
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, PageBreak,
                                Paragraph, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf"
TMP = ROOT / "tmp" / "pdfs"
GREEN = colors.HexColor("#1F5A45")
INK = colors.HexColor("#18231E")
MUTED = colors.HexColor("#58665F")
PALE = colors.HexColor("#EEF4F0")


def register_fonts():
    candidates = [Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\segoeui.ttf")]
    regular = next((path for path in candidates if path.is_file()), None)
    if regular is None:
        raise RuntimeError("Arial or Segoe UI TrueType font was not found.")
    bold_candidates = [regular.with_name("arialbd.ttf"), regular.with_name("seguisb.ttf")]
    bold = next((path for path in bold_candidates if path.is_file()), regular)
    pdfmetrics.registerFont(TTFont("Scientia", str(regular)))
    pdfmetrics.registerFont(TTFont("Scientia-Bold", str(bold)))


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("ScientiaTitle", parent=base["Title"], fontName="Scientia-Bold",
                                fontSize=23, leading=28, textColor=GREEN, alignment=TA_LEFT, spaceAfter=12),
        "h1": ParagraphStyle("ScientiaH1", parent=base["Heading1"], fontName="Scientia-Bold",
                             fontSize=16, leading=20, textColor=GREEN, spaceBefore=12, spaceAfter=6, keepWithNext=True),
        "h2": ParagraphStyle("ScientiaH2", parent=base["Heading2"], fontName="Scientia-Bold",
                             fontSize=12, leading=16, textColor=INK, spaceBefore=8, spaceAfter=4, keepWithNext=True),
        "body": ParagraphStyle("ScientiaBody", parent=base["BodyText"], fontName="Scientia",
                                fontSize=9.4, leading=13.2, textColor=INK, spaceAfter=5),
        "bullet": ParagraphStyle("ScientiaBullet", parent=base["BodyText"], fontName="Scientia",
                                 fontSize=9.2, leading=12.6, textColor=INK, leftIndent=15, firstLineIndent=-9, spaceAfter=3),
        "small": ParagraphStyle("ScientiaSmall", parent=base["BodyText"], fontName="Scientia",
                                fontSize=7.2, leading=9, textColor=INK),
        "slide_title": ParagraphStyle("SlideTitle", parent=base["Heading1"], fontName="Scientia-Bold",
                                       fontSize=27, leading=32, textColor=GREEN, spaceAfter=20),
        "slide_body": ParagraphStyle("SlideBody", parent=base["BodyText"], fontName="Scientia",
                                      fontSize=17, leading=24, textColor=INK, spaceAfter=14),
        "slide_bullet": ParagraphStyle("SlideBullet", parent=base["BodyText"], fontName="Scientia",
                                        fontSize=15, leading=21, textColor=INK, leftIndent=22, firstLineIndent=-13, spaceAfter=10),
    }


def markdown_inline(value: str) -> str:
    value = value.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-").replace("\u2011", "-")
    value = value.replace("\\[", "").replace("\\]", "")
    value = escape(value, quote=False)
    def link(match):
        label, target = match.group(1), match.group(2)
        if target.startswith(("https://", "http://")):
            return f'<link href="{target}" color="#1F5A45">{label}</link>'
        return label
    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, value)
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", value)
    value = re.sub(r"`([^`]+)`", r'<font name="Courier">\1</font>', value)
    return value


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_report(markdown_path: Path, st) -> list:
    lines = markdown_path.read_text(encoding="utf-8").splitlines()
    story = []
    paragraph_lines: list[str] = []
    i = 0

    def flush_paragraph():
        nonlocal paragraph_lines
        if paragraph_lines:
            text = " ".join(part.strip() for part in paragraph_lines)
            story.append(Paragraph(markdown_inline(text), st["body"]))
            paragraph_lines = []

    while i < len(lines):
        line = lines[i].strip()
        if not line:
            flush_paragraph(); i += 1; continue
        if line.startswith("```"):
            flush_paragraph()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i].rstrip()); i += 1
            code_text = "<br/>".join(escape(row) for row in code)
            story.append(Paragraph(f'<font name="Courier">{code_text}</font>', st["small"]))
            story.append(Spacer(1, 6)); i += 1; continue
        if line.startswith("|"):
            flush_paragraph()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = split_table_row(lines[i].strip())
                if not row or all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in row):
                    i += 1; continue
                rows.append(row); i += 1
            if rows:
                width = min(6.6 * inch / len(rows[0]), 2.2 * inch)
                table_data = [[Paragraph(markdown_inline(cell), st["small"]) for cell in row] for row in rows]
                table = Table(table_data, colWidths=[width] * len(rows[0]), repeatRows=1, hAlign="LEFT")
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), GREEN),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Scientia-Bold"),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D5DED8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]))
                story.extend([table, Spacer(1, 7)])
            continue
        if line.startswith("#"):
            flush_paragraph()
            level = len(line) - len(line.lstrip("#"))
            heading = line[level:].strip()
            if level == 1:
                story.append(Paragraph(markdown_inline(heading), st["title"]))
            elif level == 2:
                story.append(Paragraph(markdown_inline(heading), st["h1"]))
            else:
                story.append(Paragraph(markdown_inline(heading), st["h2"]))
            i += 1; continue
        if line.startswith("- "):
            flush_paragraph()
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:].strip()); i += 1
            for item in items:
                story.append(Paragraph("&#8226; " + markdown_inline(item), st["bullet"]))
            story.append(Spacer(1, 3)); continue
        if re.match(r"^\d+\.\s", line):
            flush_paragraph()
            story.append(Paragraph(markdown_inline(line), st["body"]))
            i += 1; continue
        paragraph_lines.append(line)
        i += 1
    flush_paragraph()
    return story


def page_chrome(canvas, document):
    canvas.saveState()
    page_w, _ = letter
    canvas.setStrokeColor(colors.HexColor("#D5DED8"))
    canvas.line(0.72 * inch, 0.62 * inch, page_w - 0.72 * inch, 0.62 * inch)
    canvas.setFillColor(MUTED)
    canvas.setFont("Scientia", 7.5)
    canvas.drawString(0.72 * inch, 0.43 * inch, "Scientia AI 4.0 | Research and engineering report")
    canvas.drawRightString(page_w - 0.72 * inch, 0.43 * inch, str(document.page))
    canvas.restoreState()


def write_report(st):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / "SCIENTIA_4_RESEARCH_REPORT.pdf"
    doc = BaseDocTemplate(str(path), pagesize=letter, rightMargin=0.72*inch, leftMargin=0.72*inch,
                          topMargin=0.68*inch, bottomMargin=0.82*inch, title="Scientia AI 4.0 Research Report",
                          author="Scientia AI project")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([PageTemplate(id="report", frames=frame, onPage=page_chrome)])
    story = parse_report(ROOT / "docs" / "SCIENTIA_4_RESEARCH_REPORT.md", st)
    doc.build(story)
    return path


def parse_slides(path: Path):
    slides = []
    title = None
    body = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("## Slide "):
            if title:
                slides.append((title, body))
            title = re.sub(r"^## Slide \d+\s*[-—]\s*", "", stripped)
            body = []
        elif title and stripped and not stripped.startswith("#"):
            body.append(stripped)
    if title:
        slides.append((title, body))
    return slides


def write_presentation(st):
    path = OUTPUT / "SCIENTIA_4_TECHNICAL_PRESENTATION.pdf"
    size = (13.333 * inch, 7.5 * inch)
    doc = BaseDocTemplate(str(path), pagesize=size, rightMargin=0.85*inch, leftMargin=0.85*inch,
                          topMargin=0.55*inch, bottomMargin=0.68*inch, title="Scientia AI 4.0 Technical Presentation",
                          author="Scientia AI project")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="slide")
    doc.addPageTemplates([PageTemplate(id="slides", frames=frame, onPage=slide_chrome)])
    story = []
    for index, (title, body) in enumerate(parse_slides(ROOT / "docs" / "SCIENTIA_4_TECHNICAL_PRESENTATION.md")):
        story.append(Paragraph(markdown_inline(title), st["slide_title"]))
        story.append(Spacer(1, 0.2*inch))
        for item in body:
            if item.startswith("-"):
                story.append(Paragraph("&#8226; " + markdown_inline(item[1:].strip()), st["slide_bullet"]))
            else:
                story.append(Paragraph(markdown_inline(item), st["slide_body"]))
        if index < len(parse_slides(ROOT / "docs" / "SCIENTIA_4_TECHNICAL_PRESENTATION.md")) - 1:
            story.append(PageBreak())
    doc.build(story)
    return path


def slide_chrome(canvas, document):
    canvas.saveState()
    page_w, page_h = document.pagesize
    canvas.setFillColor(PALE)
    canvas.rect(0, page_h - 0.18*inch, page_w, 0.18*inch, stroke=0, fill=1)
    canvas.setStrokeColor(colors.HexColor("#D5DED8"))
    canvas.line(0.85*inch, 0.48*inch, page_w - 0.85*inch, 0.48*inch)
    canvas.setFillColor(MUTED)
    canvas.setFont("Scientia", 8)
    canvas.drawString(0.85*inch, 0.28*inch, "Scientia AI 4.0 | Technical presentation")
    canvas.drawRightString(page_w - 0.85*inch, 0.28*inch, str(document.page))
    canvas.restoreState()


def main():
    register_fonts()
    st = styles()
    report = write_report(st)
    slides = write_presentation(st)
    print(f"Created {report}")
    print(f"Created {slides}")


if __name__ == "__main__":
    main()
