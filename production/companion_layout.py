"""Three reference folios composed directly from the companion manuscript."""
import re
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, NextPageTemplate, PageBreak, Paragraph, Spacer, Table, TableStyle

from gazetteer_layout import FolioHeading, columns


class Timeline(Flowable):
    """Draw one continuous spine through the first baseline of every entry."""
    def __init__(self, descriptions, color):
        super().__init__()
        self.descriptions = descriptions
        self.color = HexColor(color)

    def wrap(self, available_width, available_height):
        self.width = available_width
        self.sizes = []
        for title, detail in self.descriptions:
            title_height = title.wrap(available_width - 14, available_height)[1]
            detail_height = detail.wrap(available_width - 14, available_height)[1]
            self.sizes.append((title_height, detail_height))
        self.height = sum(a + b + 6 for a, b in self.sizes) - 6
        return self.width, self.height

    def draw(self):
        y = self.height
        stations = []
        for (title, detail), (title_height, detail_height) in zip(self.descriptions, self.sizes):
            stations.append(y - title.style.fontSize * .6)
            y -= title_height
            title.drawOn(self.canv, 14, y)
            y -= detail_height
            detail.drawOn(self.canv, 14, y)
            y -= 6
        self.canv.setStrokeColor(self.color)
        self.canv.setFillColor(self.color)
        self.canv.setLineWidth(.65)
        self.canv.line(4, stations[0], 4, stations[-1])
        for station in stations:
            self.canv.circle(4, station, 2.2, stroke=0, fill=1)


def companion_pages(f, idx, context):
    raw = f.read_text()
    title = raw.splitlines()[0].removeprefix("# ")
    sections = re.split(r"(?m)^## (.+)\n", raw)[1:]
    entries = [(name, [block for block in body.strip().split("\n\n") if block])
               for name, body in zip(sections[::2], sections[1::2])]
    (year, ages, speech, worship, worlds) = entries
    column, gutter = context["COLUMN"], context["GUTTER"]
    ink, rust = context["INK"], context["RUST"]
    prose = ParagraphStyle("reference text", parent=context["body"], leading=13.9, spaceAfter=8)
    section = ParagraphStyle("reference heading", parent=context["heads"][2],
                             fontSize=17.5, leading=21, spaceBefore=0, spaceAfter=9)
    small = context["style"]("reference month", "Book", 9, 12, ink)
    month_heading = context["style"]("reference month heading", "Label", 8.7, 11, ink)
    event_heading = context["style"]("timeline event", "Label", 10.4, 12.4, rust)
    event_detail = context["style"]("timeline text", "Book", 9.7, 12.4, ink)

    def paragraph(text, face=prose):
        return Paragraph(context["inline"](text, f), face)

    def heading(name, level=2):
        key = f.stem if level == 1 else f.stem + "-" + context["slug"](name)
        h = FolioHeading(escape(name), context["heads"][1] if level == 1 else section)
        h.folio_destination = (key, name, level)
        return h

    def table_cells(markdown):
        lines = markdown.splitlines()
        return [[cell.strip() for cell in line.strip().strip("|").split("|")]
                for line in (lines[:1] + lines[2:])]

    def pair(left, right):
        return columns(left, right, (column, column), gutter)

    months = table_cells(year[1][2])
    rows = [[paragraph(cell, small if i else month_heading) for cell in row]
            for i, row in enumerate(months)]
    day_width = 46
    month_width = column / 2 - day_width
    month_table = Table(rows, colWidths=[day_width, month_width] * 2, style=TableStyle([
        ("BACKGROUND", (0, 0), (1, 0), HexColor("#e9cfaf")),
        ("BACKGROUND", (2, 0), (3, 0), HexColor("#d0dfe5")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor("#faf7ef"), HexColor("#f2f4f3")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))

    flow = [NextPageTemplate("front"), PageBreak(), Paragraph(f"CHAPTER {idx:02}", context["label"]),
            heading(title, 1), heading(year[0]), paragraph(year[1][0]),
            paragraph(year[1][1]), Spacer(1, 8),
            pair([context["year_wheel"](rows)], [month_table]), Spacer(1, 16),
            pair([paragraph(year[1][3])], [paragraph(year[1][4])]), Spacer(1, 9),
            paragraph(year[1][5]), PageBreak()]

    ages_table = table_cells(ages[1][1])
    events = Timeline([(paragraph(name, event_heading), paragraph(detail, event_detail))
                       for name, detail in ages_table[1:]], rust)
    subtitle = context["style"]("reference table caption", "BookItalic", 9, 12, context["BLUE"],
                                spaceAfter=6)
    timeline = [heading(ages[0]), paragraph(ages[1][0]),
                paragraph(" · ".join(ages_table[0]), subtitle), events]
    languages = [heading(speech[0]), *[paragraph(text) for text in speech[1]]]
    flow.extend([Paragraph(title.upper(), context["label"]), pair(timeline, languages), PageBreak()])

    faith_text = ParagraphStyle("companion worship and worlds", parent=prose, fontSize=10.8,
                                leading=15.2, spaceAfter=9)
    worship_items = [heading(worship[0]), *[paragraph(text, faith_text) for text in worship[1]],
                     Spacer(1, 14), context["spot"]("weaving-shuttle", 166, 111),
                     paragraph("A weaver’s shuttle and a length of patterned cloth.", context["caption"])]
    worlds_items = [heading(worlds[0]), *[paragraph(text, faith_text) for text in worlds[1]]]
    flow.extend([Paragraph(title.upper(), context["label"]), pair(worship_items, worlds_items)])
    return flow
