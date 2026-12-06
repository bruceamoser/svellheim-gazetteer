"""Build the keyed Hrafnborg city plates and directory from the campaign manuscript."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "maps/hrafnborg"
OUT = ROOT / "output/pdf/Hrafnborg-City-Guide.pdf"
PAGE = (1224, 792)
BLUE, RUST, INK = "#273f50", "#934d30", "#263137"
# Pin centers on the 1050 x 700 proof images, origin at the top left.
CITY = [(522,66),(582,206),(652,173),(749,220),(747,287),(362,274),(535,306),
        (468,280),(128,101),(908,103),(41,176),(114,452),(391,615),(514,476),
        (192,562),(303,559),(900,542),(818,528),(702,475),(383,438),(303,418),
        (213,194),(968,396),(825,431),(897,476),(567,439),(663,355),(265,113),
        (263,229),(187,157),(643,409),(340,357)]
PRECINCT = [(465,608),(540,444),(518,382),(707,271),(928,363),(797,520),(117,321),(720,124)]

for face, filename in {"Text":"noto/NotoSerif-Regular","Heading":"noto/NotoSerif-Bold",
                       "Key":"lato/Lato-Bold","Small":"lato/Lato-Regular"}.items():
    pdfmetrics.registerFont(TTFont(face, f"/usr/share/fonts/truetype/{filename}.ttf"))


def text(c, value, x, y, face, size, color=INK):
    c.setFillColor(HexColor(color))
    c.setFont(face, size)
    c.drawString(x, y, value)


def para(c, value, x, y, width, size, leading):
    p = Paragraph(escape(value), ParagraphStyle("entry", fontName="Text", fontSize=size,
                                                leading=leading, textColor=HexColor(INK)))
    _, height = p.wrap(width, PAGE[1])
    p.drawOn(c, x, y-height)
    return y-height


def frame(c, title, number):
    text(c, "SVELLHEIM   /   THE SPLINTERED FJORDS", 36, 755, "Key", 11, RUST)
    text(c, title, 34, 709, "Heading", 35, BLUE)
    c.setStrokeColor(HexColor("#a9b5b5"))
    c.line(36, 39, PAGE[0]-36, 39)
    text(c, "OMNISCIENTFORGE LLC     /     CAMPAIGN WORLD", 36, 22, "Key", 9, BLUE)
    text(c, str(number), PAGE[0]-50, 22, "Key", 10, BLUE)


def plate(c, entries, precinct=False):
    frame(c, "The grove and the Ever-Ember" if precinct else "Hrafnborg", 2 if precinct else 1)
    pins = PRECINCT if precinct else CITY
    assert len(pins) == len(entries)
    art = MAPS / ("ember-precinct.png" if precinct else "capital.png")
    with Image.open(art) as img:
        aspect = img.width / img.height
    x, top, w = 36, 678, 828
    h = w / aspect
    c.drawImage(str(art), x, top-h, w, h)
    for (mark, _, _), (px, py) in zip(entries, pins):
        cx, cy = x + px/1050*w, top - py/700*h
        c.setFillColor(HexColor(BLUE))
        c.setStrokeColor(HexColor("#ffffff"))
        c.setLineWidth(1.5)
        c.circle(cx, cy, 8.4, fill=1)
        c.setFillColor(HexColor("#ffffff"))
        c.setFont("Key", 9.6)
        c.drawCentredString(cx, cy-3.4, mark)
    side = 885
    y = top
    groups = {"01":"The upper city and the market", "09":"The walls and the working harbor",
              "20":"Food, shelter, and trades"}
    for mark, name, desc in entries:
        if mark in groups:
            text(c, groups[mark], side, y, "Heading", 13, RUST)
            y -= 20
        if precinct:
            text(c, mark, side, y, "Key", 14, RUST)
            text(c, name, side+21, y, "Heading", 13, BLUE)
            y = para(c, desc, side+21, y-6, 277, 10.9, 14.2)-15
        else:
            text(c, mark, side, y, "Key", 11, RUST)
            text(c, name, side+24, y, "Small", 12.7)
            y -= 15.5
            if mark in ("08", "19"):
                y -= 9
    assert y >= 42, f"Legend ended at {y}"
    caption = ("From the Long-Market, follow the broad stair to the shelf. The Keeper houses stand east "
               "of the cleft. The watch shelter overlooks the path on its west side." if precinct else
               "View inland from the fjord. Ships pass the Chain-Boom between the paired winch towers. "
               "The main gate at upper left serves the burial road. The gate on the right opens toward the interior.")
    para(c, caption, x, top-h-12, w, 13, 18)
    c.showPage()


def directory(c, entries, folio):
    frame(c, "Finding your way in Hrafnborg", folio)
    for i, (mark, name, desc) in enumerate(entries):
        col, row = divmod(i, 8)
        x, y = 36 + col*584, 667 - row*77
        text(c, mark, x, y, "Key", 14, RUST)
        text(c, name, x+33, y, "Heading", 15, BLUE)
        end = para(c, desc, x+33, y-7, 522, 11.7, 15.1)
        if end < y-64:
            raise ValueError(f"Entry {mark} overlaps its neighbor")
    c.showPage()


def build():
    manuscript = (ROOT/"campaign/02-hrafnborg.md").read_text()
    entries = re.findall(r"^### (\d{2}|[A-H])\. (.+)\n\n([^\n]+)", manuscript, re.M)
    assert [e[0] for e in entries] == [f"{i:02d}" for i in range(1,33)] + list("ABCDEFGH")
    with tempfile.TemporaryDirectory() as temp:
        draft = Path(temp)/"city.pdf"
        finished = Path(temp)/"final.pdf"
        c = Canvas(str(draft), pagesize=PAGE)
        plate(c, entries[:32])
        plate(c, entries[32:], True)
        directory(c, entries[:16], 3)
        directory(c, entries[16:32], 4)
        c.save()
        cli = shutil.which("pdfcraft-cli") or str(Path.home()/".local/bin/pdfcraft-cli")
        subprocess.run([cli, "edit", str(draft), "--out", str(finished), "--title",
                        "Hrafnborg | City and Shrine Maps", "--author", "Bruce A. Moser"], check=True)
        shutil.copyfile(finished, OUT)
        for page, name in [(1, "city-map"),(2, "shrine-map")]:
            subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-scale-to","2448",
                            "-singlefile","-png",str(OUT),str(MAPS/name)],check=True)


if __name__ == "__main__":
    build()
