"""Typeset the opening encounter from the campaign manuscript."""
import re
from burial_road_key import LANDMARKS
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "maps/encounters/burial-road-players.png"
BOOK = ROOT / "campaign/01-the-kings-call.md"
OUT = ROOT / "output/pdf/Svellheim-Burial-Road.pdf"
INK, BLUE, RUST = "#232c32", "#263e50", "#934d30"
for name, path in {
    "Body": "noto/NotoSerif-Regular", "BodyBold": "noto/NotoSerif-Bold",
    "Caption": "lato/Lato-Bold",
}.items():
    pdfmetrics.registerFont(TTFont(name, f"/usr/share/fonts/truetype/{path}.ttf"))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold")


def paragraph(c, text, x, y, width, size=10.3, leading=14.0, face="Body", color=INK):
    markup = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(text))
    p = Paragraph(markup, ParagraphStyle("encounter", fontName=face, fontSize=size,
                                          leading=leading, textColor=HexColor(color)))
    _, height = p.wrap(width, 800)
    p.drawOn(c, x, y - height)
    return y - height


def label(c, text, x, y, size=9, color=BLUE):
    c.setFont("Caption", size)
    c.setFillColor(HexColor(color))
    c.drawString(x, y, text)


def page(c, title, folio):
    label(c, "SVELLHEIM   /   RESTORE THE FLAME", 36, 758)
    c.setFillColor(HexColor(BLUE))
    c.setFont("BodyBold", 25)
    c.drawString(35, 721, title)
    c.setStrokeColor(HexColor("#b7c3c4"))
    c.line(36, 39, 576, 39)
    label(c, "ACT ONE     /     THE KING’S CALL", 36, 24)
    label(c, str(folio), 567, 24)


def column(c, headings, sections, x, y=701):
    for heading in headings:
        y = paragraph(c, heading, x, y, 257, 15, 20, "BodyBold", BLUE) - 5
        for block in sections[heading].strip().split("\n\n"):
            spoken = block.startswith("> ")
            start = y
            y = paragraph(c, block.removeprefix("> "), x, y, 261, size=9.9, leading=12.6,
                          color=BLUE if spoken else INK) - 5
            if spoken:
                c.setStrokeColor(HexColor(RUST))
                c.line(x-4,start,x-4,y+5)
        y -= 3
    if y < 41:
        raise ValueError(f"Text exceeds page at {headings[-1]} ({y:.1f})")


def build(path):
    excerpt = BOOK.read_text().split("### The road past the burial ground\n", 1)[1]
    excerpt = excerpt.split("\n### What Harald", 1)[0]
    # This two-page aid has its own folios and no city directory.
    excerpt = excerpt.replace("First resistance, page 13", "First resistance, at right")
    excerpt = excerpt.replace("Jora, page 16", "Jora, The Gathering, p. 16")
    excerpt = excerpt.replace("burial house yard (30)", "burial house yard (The Gathering, map p. 14, site 30)")
    intro, *parts = re.split(r"^#### (.+)$", excerpt, flags=re.M)
    sections = dict(zip(parts[::2], parts[1::2]))
    beats = [block.strip() for block in intro.strip().split("\n\n") if not block.lstrip().startswith("[")]
    c = Canvas(str(path), pagesize=letter)
    page(c, "The road past the burial ground", 1)
    # Markers are separate, typeset elements. The player art stays clean.
    x, bottom, width, height = 58.5, 365, 495, 330
    c.drawImage(str(MAP), x, bottom, width, height)
    for number, (u, v) in enumerate(LANDMARKS, 1):
        cx, cy = x + u * width, bottom + (1 - v) * height
        c.setFillColor(HexColor(BLUE))
        c.setStrokeColor(HexColor("#ffffff"))
        c.setLineWidth(1.4)
        c.circle(cx, cy, 8, fill=1)
        c.setFillColor(HexColor("#ffffff"))
        c.setFont("Caption", 10)
        c.drawCentredString(cx, cy - 3.4, str(number))
    # Ten feet is about the length of a loaded wagon bed in this local plan.
    bar_x, bar_y = x + width - 55, bottom + 9
    c.setFillColor(HexColor("#ffffff"))
    c.roundRect(bar_x - 5, bar_y - 4, 54, 17, 3, stroke=0, fill=1)
    c.setStrokeColor(HexColor(BLUE))
    c.setLineWidth(1.0)
    c.line(bar_x, bar_y, bar_x + width / 12, bar_y)
    for end in (bar_x, bar_x + width / 12):
        c.line(end, bar_y, end, bar_y + 2)
    label(c, "about 10 ft", bar_x + 4, bar_y + 4, 6.5)
    column(c, ["The ground"], sections, 36, 353)
    column(c, ["The creatures"], sections, 315, 353)
    c.showPage()
    page(c, "Running the encounter", 2)
    sections["Beside the fish sledge"] = "\n\n".join(beats)
    column(c, ["Beside the fish sledge", "What reaches the king"], sections, 36)
    column(c, ["When the Warden draws"], sections, 315)
    c.showPage()
    c.save()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        draft = Path(tmp) / "draft.pdf"
        finished = Path(tmp) / "finished.pdf"
        build(draft)
        cli = shutil.which("pdfcraft-cli") or str(Path.home() / ".local/bin/pdfcraft-cli")
        subprocess.run([cli, "edit", str(draft), "--out", str(finished),
                        "--title", "The Burial Road | Restore the Flame",
                        "--author", "Bruce A. Moser"], check=True)
        shutil.copyfile(finished, OUT)
