"""Build the illustrated reading edition from the Markdown chapters."""
from cover_border import gold_interlace, interior_braid
from companion_layout import companion_pages
from regional_art import prepare_maps
from gazetteer_layout import CENTERS, SETTLEMENT_ART, FOLIOS, FOLIO_TITLES, FOLIO_SPOTS, FolioHeading, balanced, columns as entry_columns, plate
from math import cos, radians, sin
from reportlab.graphics.shapes import Circle, Drawing, Line, String, Wedge
from io import BytesIO
from functools import lru_cache
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as Raster, ImageOps
from reportlab.lib.colors import HexColor
from reportlab.lib.sequencer import _format_i as lower_roman
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
ART = Path("artwork")
AUTHOR = "Bruce A. Moser"
FILES = [Path("gazetteer")/name for name in (
    "03-history.md", "01-the-age-of-embers.md", "05-ancestries.md",
    "04-atlas.md", "02-hrafnborg.md", "06-pantheon.md", "08-factions.md", "07-reckonings.md",
)]
W, H = 612, 792
M = 40
GUTTER = 22
COLUMN = (W - 2*M - GUTTER) / 2
INK, BLUE, RUST = "#232c32", "#263e50", "#934d30"
for face, path in {
    "Book": "noto/NotoSerif-Regular", "BookBold": "noto/NotoSerif-Bold",
    "BookItalic": "noto/NotoSerif-Italic", "Label": "lato/Lato-Bold"
}.items():
    pdfmetrics.registerFont(TTFont(face, f"/usr/share/fonts/truetype/{path}.ttf"))
pdfmetrics.registerFontFamily("Book", normal="Book", bold="BookBold", italic="BookItalic")

def style(name, font, size, leading, color, **kw):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                          textColor=HexColor(color), **kw)

body = style("body", "Book", 10, 13.35, INK, spaceAfter=5, allowWidows=0, allowOrphans=0)
label = style("label", "Label", 9, 13, RUST, spaceAfter=9, keepWithNext=True)
heads = [None] + [style("h"+str(i), "BookBold", size, lead, BLUE, keepWithNext=True,
                       spaceBefore=before, spaceAfter=after)
                 for i,size,lead,before,after in [(1,26,30,0,10),(2,17,21,10,5),
                                                  (3,14,17,8,4),(4,12,15,6,4)]]
caption = style("caption", "BookItalic", 9, 12, BLUE, spaceBefore=5, spaceAfter=9)
STORIES = sorted(Path("stories").glob("[0-9]*.md"))

@lru_cache(maxsize=None)
def jpeg(path):
    with Raster.open(path) as im:
        buf = BytesIO()
        im.convert("RGB").save(buf, format="JPEG", quality=94, subsampling=0)
        return buf.getvalue()

def art(path, width):
    with Raster.open(path) as im:
        return Image(BytesIO(jpeg(path)), width=width, height=width*im.height/im.width)

def spot(name, max_width, max_height):
    with Raster.open(ART/"spots"/(name+".png")) as im:
        scale = min(max_width/im.width, max_height/im.height)
        width, height = im.width*scale, im.height*scale
        im.thumbnail((round(width*4),round(height*4)), Raster.Resampling.LANCZOS)
        buf = BytesIO()
        im.save(buf, format="PNG")
        buf.seek(0)
        return Image(buf, width, height, mask="auto")

def slug(text):
    return re.sub(r'[^\w -]', '', text.lower()).replace(' ', '-')

def inline(text, path):
    def link(m):
        filename, _, section = m[2].partition("#")
        target = "map" if filename.endswith(".png") else (Path(filename).stem if filename else path.stem)
        if section:
            target += "-"+section
        return f'<link href="#{target}" color="{BLUE}">{m[1]}</link>'
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, escape(text))
    text = re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',text)
    return re.sub(r'(?<!\w)[*_]([^*_]+?)[*_](?!\w)',r'<i>\1</i>',text)

def cover(c, doc):
    c.drawImage(ImageReader(BytesIO(jpeg(ART/"hrafnborg-cover.png"))), (W-H*1122/1402)/2, 0, H*1122/1402,H)
    color_cover_titles(c, "WORLD GAZETTEER")

def color_cover_titles(c, subtitle):
    c.drawImage(str(ART/"svellheim-logo.png"), 48,H-202,W-96,(W-96)/3,mask="auto")
    c.setFillColor(HexColor("#f8ecdb"))
    c.setFont("Label",15)
    c.drawCentredString(W/2,H-222,subtitle)
    gold_interlace(c,W,H)

def stories_cover(c, doc):
    width, height = doc.pagesize
    art_inset = 30
    frame_inset = 6
    with Raster.open(ART/"stories-cover.png") as source:
        art_width = width - 2 * art_inset
        c.drawImage(ImageReader(source.convert("L")), art_inset, art_inset,
                    art_width, art_width * source.height / source.width)
    with Raster.open(ART/"stories-ink-border.png") as source:
        border = source.crop(source.getchannel("A").getbbox()).convert("LA")
        c.drawImage(ImageReader(border), frame_inset, frame_inset,
                    width - 2 * frame_inset, height - 2 * frame_inset, mask="auto")
    c.setFillColor(HexColor("#171717"))
    c.setFont("BookBold",20)
    c.drawCentredString(width/2,height-54,"Stories of")
    c.setFont("BookBold",38)
    c.drawCentredString(width/2,height-99,"Svellheim")

def publication_page(source, heading_style, book_style, credit_style):
    blocks = source.read_text().strip().split("\n\n")
    title = blocks[0].removeprefix("# ")
    opening = Paragraph(escape(title), heading_style)
    opening.destination = ("publication", title, 1)
    flow = [opening, Paragraph(escape(blocks[1].removeprefix("## ")), book_style), Spacer(1,18)]
    for block in blocks[2:]:
        lines = []
        for line in block.splitlines():
            value = escape(line.strip())
            if value.startswith("www."):
                value = f'<link href="https://{value}">{value}</link>'
            lines.append(value)
        flow.append(Paragraph("<br/>".join(lines), credit_style))
        flow.append(Spacer(1,10))
    return flow


def portrait_image(path, max_width, max_height):
    with Raster.open(path) as image:
        bounds = image.getchannel("A").point(lambda a: 255 if a>20 else 0).getbbox()
        cutout = image.crop(bounds)
        scale = min(max_width/cutout.width,max_height/cutout.height)
        width,height = cutout.width*scale,cutout.height*scale
        cutout.thumbnail((round(width*4),round(height*4)),Raster.Resampling.LANCZOS)
        buf = BytesIO()
        cutout.save(buf,format="PNG")
    buf.seek(0)
    return Image(buf,width,height,mask="auto")


def paper(c, doc):
    c.saveState()
    c.setFillColor(HexColor("#fffcf6"))
    c.rect(0,0,W,H,stroke=0,fill=1)
    outer = 0 if doc.page%2==0 else W-6
    c.setFillColor(HexColor("#ebe3d5"))
    c.rect(outer,0,6,H,stroke=0,fill=1)
    c.restoreState()

def footer(c, doc):
    c.setStrokeColor(HexColor("#cdbfae"))
    ribbon = 152
    left = (W-ribbon)/2
    c.setLineWidth(.5)
    c.line(M,34,left,34)
    c.line(left+ribbon,34,W-M,34)
    interior_braid(c,left,34,ribbon)
    c.setFillColor(HexColor(BLUE))
    c.setFont("Label",8)
    c.drawString(M,20,doc.section.upper())
    c.drawRightString(W-M,20,str(doc.page))

def atlas(c, doc):
    doc.starts["map"] = doc.page
    c.bookmarkPage("map")
    c.addOutlineEntry("Illustrated map","map",0)
    c.drawImage(ImageReader(BytesIO(jpeg("maps/svellheim-painted-atlas.png"))),8,8,H-16,W-16,
                preserveAspectRatio=True,anchor="c")

class Book(BaseDocTemplate):
    section = "Svellheim"
    def afterFlowable(self, item):
        if hasattr(item,"destination"):
            key, title, level = item.destination
            self.canv.bookmarkHorizontalAbsolute(key,self.frame._y+item.height)
            if level <= 3:
                self.canv.addOutlineEntry(title,key,level-1,closed=level==2)
            if level <= 2:
                self.starts[key] = self.page
            if level == 1:
                self.section = title

def year_wheel(rows):
    center = COLUMN / 2
    guide = Drawing(COLUMN, 180)
    months = [row[col].getPlainText() for col in (1, 3) for row in rows[1:]]
    for i, month in enumerate(months):
        angle = 90 - 30 * i
        tint = "#b97745" if i < 6 else "#527486"
        guide.add(Wedge(center, 90, 65, angle-30, angle, fillColor=HexColor(tint),
                        strokeColor=HexColor("#ffffff"), strokeWidth=1))
        dx, dy = cos(radians(angle-15)), sin(radians(angle-15))
        guide.add(String(center+54*dx, 87+54*dy, str(i+1), fontName="Label",
                         fontSize=9, textAnchor="middle", fillColor=HexColor("#ffffff")))
        guide.add(String(center+70*dx, 87+78*dy, month, fontName="Book", fontSize=10,
                         textAnchor="start" if dx > 0 else "end", fillColor=HexColor(BLUE)))
    guide.add(Circle(center,90,42,fillColor=HexColor("#faf7ef"),strokeWidth=0))
    for y, word in [(94,"360 days"),(79,"of the year")]:
        guide.add(String(center,y,word,fontName="Book",fontSize=10,textAnchor="middle"))
    return guide


def layout_gazetteer(path, pages):
    files = FILES
    doc = Book(str(path),pagesize=(W,H),title="Svellheim World Gazetteer",author=AUTHOR)
    doc.starts = {}
    def frame(left, width):
        return Frame(left, 45, width, H-85, leftPadding=0, rightPadding=0,
                     topPadding=0, bottomPadding=0)
    columns = [frame(M, COLUMN), frame(M+COLUMN+GUTTER, COLUMN)]
    for key, fn, size in [("cover",cover,(W,H)),("front",footer,(W,H)),("body",footer,(W,H)),("map",atlas,(H,W))]:
        callback = {"onPage": paper, "onPageEnd": fn} if key in ("body","front") else {"onPage": fn}
        doc.addPageTemplates(PageTemplate(key,columns if key == "body" else [frame(M,W-2*M)],pagesize=size, **callback))
    flow = [Spacer(1,1),NextPageTemplate("front"),PageBreak(),Spacer(1,18),
            Paragraph("SVELLHEIM",label),Paragraph("World Gazetteer",heads[1]),
            Paragraph("Contents",heads[2])]
    toc_style = style("contents","Book",13,18,BLUE)
    toc_page = style("folio","Label",12,18,RUST,alignment=2)
    descriptions = [
        "The first kingdoms, the great wars, and Harald’s peace",
        "Food, shelter, and belief in the third winter",
        "The old homelands and the families who left them",
        "From the Splintered Fjords to the White Waste",
        "Ports, markets, and inland settlements",
        "The gods at the hearth, on the road, and at sea",
        "The crown, rival powers, and guilds",
        "Calendar, chronology, languages, worship and the nine worlds",
    ]
    entries = [("Publication and credits","publication",""),("Foreword","foreword",""),("Illustrated map","map","")]
    for idx, manuscript in enumerate(files):
        lines = manuscript.read_text().splitlines()
        entries.append((lines[0][2:],manuscript.stem,escape(descriptions[idx])))
    toc_detail = style("contents detail","Label",9,12,INK,leftIndent=13,spaceBefore=2)
    rows = []
    for title,key,detail in entries:
        title_cell = [Paragraph(f'<link href="#{key}">{escape(title)}</link>',toc_style)]
        if detail:
            title_cell.append(Paragraph(detail,toc_detail))
        rows.append([title_cell,Paragraph(f'<link href="#{key}">{pages.get(key, "")}</link>',toc_page)])
    flow.append(Table(rows,colWidths=[W-2*M-34,34],style=TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),9),
    ])))
    flow.extend([PageBreak(),Spacer(1,44)])
    credit_heading = ParagraphStyle("gazetteer credit heading",parent=heads[1],alignment=1)
    credit_book = ParagraphStyle("gazetteer credit book",parent=heads[2],alignment=1)
    credit_text = style("gazetteer credits","Book",12,18,INK,alignment=1)
    flow.extend(publication_page(Path("editorial/publication.md"),credit_heading,credit_book,credit_text))
    flow.extend([Spacer(1,24),spot("ember-pot",156,136),PageBreak()])
    foreword = Path("editorial/foreword.md").read_text().strip().split("\n\n")
    opening = Paragraph("Foreword",heads[1])
    opening.destination = ("foreword","Foreword",1)
    flow.extend([opening, plate(ART/"roadside-shrine.png", W-2*M, 211), Spacer(1,18),
                 balanced([Paragraph(escape(para),body) for para in foreword[1:]], COLUMN, GUTTER)])
    flow.extend([NextPageTemplate("map"),PageBreak(),Spacer(1,1)])
    flow.extend([NextPageTemplate("front"),PageBreak()])
    def entry_heading(text, key, level, face):
        heading = Paragraph(escape(text), face)
        heading.destination = (key, text, level)
        return heading

    def entry_text(source, lines):
        result = []
        for line in lines:
            if line.startswith("#"):
                result.append(Paragraph(escape(line.lstrip("# ")), entry_sub))
            elif line.strip():
                result.append(Paragraph(inline(line, source), entry_body))
        return result

    full = W-2*M
    entry_body = style("entry prose","Book",10.6,14.6,INK,spaceAfter=6,allowWidows=0,allowOrphans=0)
    entry_sub = style("entry subhead","Label",12.5,15,RUST,spaceBefore=6,spaceAfter=3,keepWithNext=True)
    entry_types = {
        "04-atlas": ("###", "REGIONAL ATLAS"),
        "02-hrafnborg": ("##", "CITIES AND TOWNS"),
        "05-ancestries": ("##", "PEOPLES OF SVELLHEIM"),
    }
    for idx,f in enumerate(files,1):
        if f.stem in FOLIOS:
            sections = re.findall(r"(?m)^(#+) (.+)\n([\s\S]*?)(?=^#|\Z)", f.read_text())
            plan = FOLIOS[f.stem]
            flow.append(NextPageTemplate("front"))
            for part, (start, image_name) in enumerate(plan):
                stop = plan[part+1][0] if part+1<len(plan) else len(sections)
                if idx>1 or part:
                    flow.append(PageBreak())
                category = f"CHAPTER {idx:02}" if part==0 else sections[0][1].upper()
                flow.append(Paragraph(category,label))
                folio_title = FOLIO_TITLES.get((f.stem,start))
                if folio_title:
                    flow.append(Paragraph(escape(folio_title),heads[1]))
                articles = []
                for pos in range(start, stop):
                    marks, title, paragraphs = sections[pos]
                    key = f.stem if pos==0 else f.stem+"-"+slug(title)
                    head = FolioHeading(escape(title), heads[1] if pos==start and not folio_title else entry_sub)
                    head.folio_destination = (key,title,len(marks))
                    (flow if pos==start and not folio_title else articles).append(head)
                    articles.extend(Paragraph(inline(line,f),body) for line in paragraphs.splitlines() if line.strip())
                prose = balanced(articles,COLUMN,GUTTER)
                if image_name:
                    # Reserve the prose first, then compose the picture to the remaining depth.
                    available = min(218, 625 - prose.wrap(full, 2000)[1])
                    if available >= 80:
                        flow.extend([plate(ART/(image_name+".png"),full,available), Spacer(1,14)])
                flow.append(prose)
                ornament = FOLIO_SPOTS.get((f.stem,start))
                if ornament:
                    room = min(145,600 - prose.wrap(full,2000)[1])
                    if room > 50:
                        flow.extend([Spacer(1,12),spot(ornament,190,room)])
            flow.append(NextPageTemplate("body"))
            continue
        if f.stem in entry_types:
            marks, section = entry_types[f.stem]
            raw = f.read_text()
            chunks = re.split(rf"(?m)^{marks} (.+)\n", raw)
            if f.stem == "05-ancestries":
                chunks = [chunks[0] + "## " + chunks[1] + "\n" + chunks[2], *chunks[3:]]
            flow.extend([NextPageTemplate("front"), PageBreak()])
            intro = chunks[0].strip().splitlines()
            title = intro.pop(0)[2:]
            flow.extend([Paragraph(f"CHAPTER {idx:02}",label), entry_heading(title, f.stem, 1, heads[1]),
                         *entry_text(f, [line for line in intro if line not in ("## Coastal Belt",)])])
            names = chunks[1::2]
            index_links = [
                Paragraph(f'<link href="#{f.stem}-{slug(name)}">{escape(name)} · {pages.get(f.stem+"-"+slug(name), "")}</link>', entry_body)
                for name in names
            ]
            midpoint = (len(names)+1)//2
            flow.extend([Spacer(1,10), entry_columns(index_links[:midpoint], index_links[midpoint:], (COLUMN,COLUMN),GUTTER)])
            opener_art = {"04-atlas":"ormsund-silver-era", "02-hrafnborg":"brimstead-weavers", "05-ancestries":"deepforged-hold"}
            if f.stem=="04-atlas":
                flow.extend([Spacer(1,12),art("maps/svellheim-painted-atlas.png",395)])
            else:
                flow.extend([Spacer(1,12),plate(ART/(opener_art[f.stem]+".png"),full,252 if f.stem=="05-ancestries" else 245)])
            for name, content in zip(names, chunks[2::2]):
                lines = [line for line in content.splitlines() if line.strip()]
                images = [re.fullmatch(r"!\[([^]]+)\]\(([^)]+)\)", line) for line in lines if line.startswith("![")]
                lines = [line for line in lines if not line.startswith("![") and line not in ("## Interior Belt","## Northern Belt")]
                flow.extend([PageBreak(), Paragraph(section,label), entry_heading(name, f.stem+"-"+slug(name), 2, heads[1])])
                if f.stem == "04-atlas":
                    region_map, scene = images
                    map_file = f.parent/region_map[2]
                    divider = next(i for i,line in enumerate(lines) if line.startswith("#### Trade"))
                    prose = entry_columns(entry_text(f,lines[:divider]),entry_text(f,lines[divider:]),(COLUMN,COLUMN),GUTTER)
                    with Raster.open(map_file) as im:
                        aspect = im.width/im.height
                    if aspect >= 1.9:
                        map_width = min(full, 217*aspect)
                        flow.extend([art(map_file,map_width), Spacer(1,12),prose,Spacer(1,12)])
                        available = min(160,572 - map_width/aspect - prose.wrap(full,2000)[1])
                        flow.extend([plate(f.parent/scene[2],full,max(70,available)),Paragraph(escape(scene[1]),caption)])
                    else:
                        map_width = min(COLUMN,245*aspect)
                        flow.extend([entry_columns([art(map_file,map_width)],
                                                   [plate(f.parent/scene[2],COLUMN,206),Paragraph(escape(scene[1]),caption)],
                                                   (COLUMN,COLUMN),GUTTER), Spacer(1,16),prose])
                elif f.stem == "05-ancestries":
                    cut = max(i for i,line in enumerate(lines) if line.startswith("### "))
                    short_profile = len(" ".join(lines).split()) < 485
                    height = 255 if short_profile else 177
                    art_width = 172 if short_profile else 138
                    portrait = portrait_image(f.parent/images[0][2],art_width,height)
                    top = entry_text(f,lines[:cut])
                    myth_style = entry_body if short_profile else body
                    if name == "Cinderbound":
                        top = [Paragraph(escape(line[4:]), entry_sub) if line.startswith("### ")
                               else Paragraph(inline(line,f),body) for line in lines[:cut]]
                        myth_style = ParagraphStyle("long sacred account", parent=body, fontSize=9.8, leading=12.5)
                    flow.extend([entry_columns(top,[portrait],(full-art_width-20,art_width),20),
                                 Spacer(1,9), Paragraph(escape(lines[cut][4:]),heads[2]),
                                 balanced([Paragraph(inline(line,f),myth_style) for line in lines[cut+1:]],COLUMN,GUTTER)])
                else:
                    region = "The Splintered Fjords" if name=="Hrafnborg" else lines.pop(0)[4:]
                    location = CENTERS[name.removeprefix("The ")]
                    split = next((i for i,line in enumerate(lines) if line.startswith("### ")), len(lines))
                    district = "Lake Urdvatn · western shore" if name=="Cairn Ness" else ("Lake Urdvatn · eastern shore" if name=="Reedbank" else name)
                    inset = plate("maps/svellheim-painted-atlas.png", COLUMN, 171, center=location)
                    flow.extend([entry_columns([Paragraph(escape(region),entry_sub),*entry_text(f,lines[:split])],
                                               [inset,Paragraph(f'<link href="#map">{escape(district)} · World map, p. 5</link>',caption)],
                                               (COLUMN,COLUMN),GUTTER), Spacer(1,13)])
                    rest = lines[split:]
                    divide = next(i for i,line in enumerate(rest[1:],1) if line.startswith("### "))
                    if name=="Hrafnborg":
                        prose = balanced(entry_text(f,rest),COLUMN,GUTTER)
                    else:
                        prose = entry_columns(entry_text(f,rest[:divide]),entry_text(f,rest[divide:]),(COLUMN,COLUMN),GUTTER)
                    flow.extend([prose,Spacer(1,14)])
                    asset, legend = SETTLEMENT_ART[name]
                    depth = max(55,min(223,401 - prose.wrap(full,2000)[1]))
                    figure = (spot(asset.split("/")[1],238,min(155,depth)) if asset.startswith("spots/")
                              else plate(ART/(asset+".png"),full,depth))
                    centered = ParagraphStyle("illustration legend",parent=caption,alignment=1)
                    flow.extend([figure,Paragraph(escape(legend),centered)])
            flow.append(NextPageTemplate("body"))
            continue
        if f.stem=="07-reckonings":
            flow.extend(companion_pages(f,idx,globals()))
    doc.build(flow)
    return doc.starts


def layout_stories(path, pages):
    width, height = 432, 648
    side_margin = 50
    text_width = width - 2*side_margin
    doc = Book(str(path), pagesize=(width,height), title="Stories of Svellheim", author=AUTHOR)
    doc.starts = {}
    serif = "Book"
    italic = "BookItalic"
    fonts = Path.home()/".local/share/fonts/hol"
    if all((fonts/name).exists() for name in ("CrimsonText-Regular.ttf","CrimsonText-Italic.ttf")):
        for name in ("Regular","Italic"):
            pdfmetrics.registerFont(TTFont("Crimson"+name,str(fonts/("CrimsonText-"+name+".ttf"))))
        serif, italic = "CrimsonRegular", "CrimsonItalic"
        pdfmetrics.registerFontFamily(serif,normal=serif,italic=italic)

    black = "#221f1b"
    prose = style("novel",serif,12.3,15.6,black,firstLineIndent=14,
                  alignment=4,allowWidows=0,allowOrphans=0)
    first = ParagraphStyle("novel first",parent=prose,firstLineIndent=0)
    title = style("novel title",serif,28,34,black,alignment=1,spaceAfter=18,keepWithNext=True)
    chapter = style("novel chapter",italic,15,19,black,alignment=1,spaceAfter=10,keepWithNext=True)
    small = style("novel small",serif,10.5,13,black,alignment=1)
    story_index = style("story contents",serif,14,17,black,spaceBefore=5)
    chapter_index = style("chapter contents",serif,11.5,15,black,leftIndent=15)
    first_key = STORIES[0].stem

    def folio(c, book):
        page = book.page
        start = book.starts.get(first_key)
        if page == 1:
            c.addPageLabel(0,prefix="Cover")
        elif page == 2:
            c.addPageLabel(1,style="ROMAN_LOWER",start=1)
        else:
            if page == start:
                c.addPageLabel(page-1,style="ARABIC",start=1)
            number = str(page-start+1) if start else lower_roman(page-1)
            c.setFont(serif,10.5)
            c.setFillColor(HexColor(black))
            c.drawCentredString(width/2,28,number)

    def frame(name):
        return Frame(side_margin,50,text_width,height-102,id=name,leftPadding=0,rightPadding=0,
                     topPadding=0,bottomPadding=0)

    doc.addPageTemplates([PageTemplate("cover",[frame("cover")],onPage=stories_cover,onPageEnd=folio),
                          PageTemplate("novel",[frame("text")],onPageEnd=folio)])

    def heading(text, key, level, face=title, bookmark=None):
        h = Paragraph(escape(text),face)
        h.destination = (key,bookmark or text,level)
        return h

    flow = [Spacer(1,1),NextPageTemplate("novel"),PageBreak(),Spacer(1,132),
            Paragraph("Stories of Svellheim",title),Paragraph("Seven short stories",chapter),
            Spacer(1,88),Paragraph(f"World created by {AUTHOR}",small)]
    def contents_row(name, key, face, number):
        linked = f'<link href="#{key}">{escape(name)}</link>'
        right = ParagraphStyle("right folio",parent=face,alignment=2,leftIndent=0)
        return [Paragraph(linked,face),Paragraph(f'<link href="#{key}">{number}</link>',right)]

    manuscripts = [(f,f.read_text().strip().split("\n\n")) for f in STORIES]
    author_note = Path("stories/from-the-author.md")
    note_heading, *note_paragraphs = author_note.read_text().strip().split("\n\n")
    note_title = note_heading.removeprefix("# ")
    rows = [contents_row(name,key,story_index,lower_roman(pages[key]-1) if pages else "")
            for name,key in (("Publication and credits","publication"),("Foreword","foreword"))]
    # Keep the chapters of each story together across the two contents pages.
    for group in (manuscripts[:3], manuscripts[3:]):
        for f,blocks in group:
            for block in blocks:
                if block.startswith("# "):
                    name, key, face = block[2:], f.stem, story_index
                elif block.startswith("## "):
                    name = block[3:]
                    key, face = f.stem+"-"+slug(name), chapter_index
                else:
                    continue
                number = pages[key]-pages[first_key]+1 if pages else ""
                rows.append(contents_row(name,key,face,number))
        if group and group[-1][0] == manuscripts[-1][0]:
            number = pages[author_note.stem]-pages[first_key]+1 if pages else ""
            rows.append(contents_row(note_title, author_note.stem, story_index, number))
        flow.extend([PageBreak(),Paragraph("Contents",title),Table(
            rows,colWidths=[text_width-24,24],hAlign="CENTER",style=TableStyle([
                ("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),
                ("RIGHTPADDING",(0,0),(-1,-1),0),("TOPPADDING",(0,0),(-1,-1),0),
                ("BOTTOMPADDING",(0,0),(-1,-1),1),
                *[("TOPPADDING",(0,i),(-1,i),7) for i,row in enumerate(rows) if row[0].style is story_index],
            ]))])
        rows = []
    flow.extend([PageBreak(),Spacer(1,48)])
    flow.extend(publication_page(Path("stories/publication.md"),title,chapter,small))
    flow.extend([PageBreak(),Spacer(1,16),heading("Foreword","foreword",1)])
    for i,para in enumerate(Path("stories/foreword.md").read_text().strip().split("\n\n")[1:]):
        flow.append(Paragraph(escape(para),prose if i else first))
    for f,blocks in manuscripts:
        flow.extend([PageBreak(),Spacer(1,48),heading(blocks[0][2:],f.stem,1)])
        opens = True
        for block in blocks[1:]:
            if block.startswith("## "):
                name = block[3:]
                if not opens:
                    flow.extend([CondPageBreak(104),Spacer(1,16)])
                flow.append(heading(name,f.stem+"-"+slug(name),2,chapter))
                opens = True
            else:
                flow.append(Paragraph(inline(block,f),first if opens else prose))
                opens = False
    flow.extend([PageBreak(),Spacer(1,32),heading(note_title,author_note.stem,1)])
    letter = ParagraphStyle("author note",parent=first,alignment=0,spaceAfter=10)
    for block in note_paragraphs:
        lines = [inline(line.rstrip(),author_note) for line in block.splitlines()]
        flow.append(Paragraph("<br/>".join(lines),letter))
    doc.build(flow)
    return doc.starts


if __name__ == "__main__":
    prepare_maps()
    cli = shutil.which("pdfcraft-cli") or str(Path.home()/".local/bin/pdfcraft-cli")
    for stories, filename, title in [
        (False,"Svellheim-World-Gazetteer.pdf","Svellheim World Gazetteer"),
        (True,"Stories-of-Svellheim.pdf","Stories of Svellheim"),
    ]:
        output = Path("output/pdf")/filename
        output.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            draft = Path(temp)/"typeset.pdf"
            typeset = layout_stories if stories else layout_gazetteer
            pages = typeset(draft,{})
            assert pages == typeset(draft,pages)
            subprocess.run([cli,"edit",str(draft),"--out",str(Path(temp)/"book.pdf"),
                            "--title",title,"--author",AUTHOR],check=True)
            shutil.copyfile(Path(temp)/"book.pdf",output)
