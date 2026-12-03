"""Render the whitepaper. Run with uv run --with reportlab python scripts/render-whitepaper.py."""

from datetime import datetime, timezone
from os import environ
from pathlib import Path
from re import sub
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.colors import black
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import registerFont, registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output/pdf/agentic-governance-protocol-whitepaper.pdf"
REGULAR = "TimesNewRoman"
BOLD = "TimesNewRoman-Bold"

BODY = ParagraphStyle(
    "Body", fontName=REGULAR, fontSize=12, leading=16, textColor=black,
    spaceAfter=8, allowWidows=False, allowOrphans=False,
)
TITLE = ParagraphStyle(
    "Title", parent=BODY, fontName=BOLD, fontSize=18, leading=22,
    spaceAfter=10, keepWithNext=True,
)
HEADING = ParagraphStyle(
    "Heading", parent=BODY, fontName=BOLD, fontSize=14, leading=18,
    spaceBefore=10, spaceAfter=5, keepWithNext=True,
)
SUBHEADING = ParagraphStyle(
    "Subheading", parent=HEADING, fontSize=12, leading=16,
)


def register_times_new_roman():
    # Installed font files are used only for PDF embedding and are not part of the repository.
    default_dir = "/System/Library/Fonts/Supplemental"
    directory = Path(environ.get("AGP_TIMES_NEW_ROMAN_DIR", default_dir))
    registerFont(TTFont(REGULAR, str(directory / "Times New Roman.ttf")))
    registerFont(TTFont(BOLD, str(directory / "Times New Roman Bold.ttf")))
    registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD)


def rich_text(value):
    def link(match):
        label, url = match.groups()
        return f'<link href={quoteattr(url)}>{label}</link>'

    text = escape(value)
    text = sub(r"\[([^\]]+)\]\((https://[^ )]+)\)", link, text)
    return sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def elements(markdown):
    first_heading = True
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            yield Paragraph(rich_text(line[2:]), TITLE if first_heading else HEADING)
            first_heading = False
        elif line.startswith("## "):
            yield Paragraph(rich_text(line[3:]), SUBHEADING)
        else:
            yield Paragraph(rich_text(line.removeprefix("- ")), BODY)


def main():
    register_times_new_roman()
    draft_date = datetime(2026, 12, 3, tzinfo=timezone.utc)
    environ.setdefault("SOURCE_DATE_EPOCH", str(int(draft_date.timestamp())))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(
        str(OUTPUT), pagesize=A4, leftMargin=66, rightMargin=66,
        topMargin=63, bottomMargin=63, invariant=True, initialFontName=REGULAR,
        title="Agentic Governance Protocol", author="Durin", subject="Public draft 0.2.0",
        lang="en",
    )
    markdown = (ROOT / "docs/whitepaper.md").read_text(encoding="utf-8")
    document.build(list(elements(markdown)))


if __name__ == "__main__":
    main()
