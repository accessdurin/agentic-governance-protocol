"""Render the whitepaper. Run with uv run --with reportlab python scripts/render-whitepaper.py."""

from datetime import datetime, timezone
from os import environ
from pathlib import Path
from re import sub
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output/pdf/agentic-governance-protocol-whitepaper.pdf"
WIDTH, HEIGHT = A4
MARGIN = 56
INK = HexColor("#162522")
DEEP = HexColor("#143d33")
SUBTLE = HexColor("#3d5b54")
RULE = HexColor("#b9c8bf")
PAPER = HexColor("#f9faf6")


def style(name, font, size, leading, **settings):
    return ParagraphStyle(
        name, fontName=font, fontSize=size, leading=leading, textColor=INK,
        alignment=TA_LEFT, **settings
    )


STYLES = {
    "cover": style("cover", "Times-Roman", 48, 50, spaceAfter=20),
    "subtitle": style("subtitle", "Helvetica", 17, 23, spaceAfter=17),
    "meta": style("meta", "Helvetica", 9.5, 13, spaceAfter=25),
    "title": style("title", "Times-Roman", 32, 35, spaceAfter=22, keepWithNext=True),
    "section": style("section", "Helvetica-Bold", 13, 18, spaceBefore=10, spaceAfter=7, keepWithNext=True),
    "body": style("body", "Helvetica", 11, 16, spaceAfter=11),
    "bullet": style("bullet", "Helvetica", 10.7, 15.5, spaceAfter=8, leftIndent=14, bulletIndent=1),
}


class ApprovalFlow(Flowable):
    def __init__(self):
        super().__init__()
        self.width = WIDTH - 2 * MARGIN - 12
        self.height = 99

    def draw(self):
        canvas = self.canv
        stages = [("Request", "Freeze the action"), ("Review", "Record the decision"),
                  ("Redeem", "Claim execution"), ("Report", "Verify the outcome")]
        gap = 11
        cell = (self.width - 3 * gap) / 4
        for index, (name, detail) in enumerate(stages):
            x = index * (cell + gap)
            canvas.setFillColor(HexColor("#e4ede5") if index < 3 else HexColor("#d6e7db"))
            canvas.roundRect(x, 14, cell, 60, 7, stroke=0, fill=1)
            canvas.setFillColor(DEEP)
            canvas.setFont("Helvetica-Bold", 10.2)
            canvas.drawString(x + 9, 51, name)
            canvas.setFillColor(SUBTLE)
            canvas.setFont("Helvetica", 8)
            canvas.drawString(x + 9, 33, detail)
            if index < 3:
                canvas.setStrokeColor(SUBTLE)
                canvas.line(x + cell + 2, 44, x + cell + gap - 2, 44)


def rich_text(value):
    def link(match):
        label, url = match.groups()
        return f'<link href={quoteattr(url)} color="#235c49"><u>{label}</u></link>'

    text = escape(value)
    text = sub(r"\[([^\]]+)\]\((https://[^ )]+)\)", link, text)
    return sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def first_page(canvas, document):
    canvas.setTitle("Agentic Governance Protocol")
    canvas.setAuthor("Durin")
    canvas.setSubject("Public draft 0.1.0")
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    canvas.setFillColor(DEEP)
    canvas.rect(0, HEIGHT - 13, WIDTH, 13, fill=1, stroke=0)
    footer(canvas, document)


def footer(canvas, document):
    canvas.setStrokeColor(RULE)
    canvas.line(MARGIN + 6, 45, WIDTH - MARGIN - 6, 45)
    canvas.setFillColor(SUBTLE)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(MARGIN + 6, 30, "Agentic Governance Protocol  /  Public draft 0.1.0")
    canvas.drawRightString(WIDTH - MARGIN - 6, 30, str(document.page))


def elements(markdown):
    cover = True
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line == "<!-- page -->":
            cover = False
            yield PageBreak()
        elif line == "<!-- flow -->":
            yield ApprovalFlow()
            yield Spacer(1, 12)
        elif line.startswith("# "):
            if cover:
                yield Spacer(1, 48)
            yield Paragraph(rich_text(line[2:]), STYLES["cover" if cover else "title"])
        elif line.startswith("## "):
            yield Paragraph(rich_text(line[3:]), STYLES["subtitle" if cover else "section"])
        elif line.startswith("- "):
            yield Paragraph(rich_text(line[2:]), STYLES["bullet"], bulletText="•")
        else:
            style_name = "meta" if line.startswith("Public draft") else "body"
            yield Paragraph(rich_text(line), STYLES[style_name])


def main():
    draft_date = datetime(2026, 12, 3, tzinfo=timezone.utc)
    environ.setdefault("SOURCE_DATE_EPOCH", str(int(draft_date.timestamp())))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(
        str(OUTPUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=59, bottomMargin=62, invariant=True,
    )
    markdown = (ROOT / "docs/whitepaper.md").read_text(encoding="utf-8")
    document.build(list(elements(markdown)), onFirstPage=first_page, onLaterPages=footer)


if __name__ == "__main__":
    main()
