"""Compose illustrated maps for print with selectable, page-sized lettering."""
from functools import lru_cache
from io import BytesIO
from math import hypot
from pathlib import Path
import subprocess
import tempfile

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Flowable

from atlas_places import PLACES, QUALIFIERS, REGIONAL_ANCHORS, REGIONS

BASE = Path(__file__).resolve().parents[1] / "maps/svellheim-painted-art.png"


@lru_cache(maxsize=40)
def terrain(bounds):
    with Image.open(BASE) as source:
        scale = source.width/920
        piece = source.crop(tuple(round(v*scale) for v in bounds)).convert("RGB")
        buffer = BytesIO()
        piece.save(buffer, "JPEG", quality=96, subsampling=0)
    return ImageReader(BytesIO(buffer.getvalue()))


class MapPlate(Flowable):
    def __init__(self, area, bounds, width, labels):
        super().__init__()
        self.area = area
        self.bounds = bounds
        self.width = width
        self.scale = width/(bounds[2]-bounds[0])
        self.height = (bounds[3]-bounds[1])*self.scale
        self.labels = labels

    def wrap(self, available_width, available_height):
        return self.width, self.height

    def project(self, x, y):
        return (x-self.bounds[0])*self.scale, (self.bounds[3]-y)*self.scale

    def draw(self):
        c = self.canv
        c.saveState()
        c.drawImage(terrain(self.bounds),0,0,self.width,self.height)
        c.setLineJoin(1)
        c.setLineCap(1)
        cards = []
        for name, label_x, label_y in self.labels:
            geo_x,geo_y,kind = PLACES[name]
            anchor = REGIONAL_ANCHORS.get((self.area,name),(geo_x,geo_y))
            x,y = self.project(*anchor)
            lx,ly = self.project(label_x,label_y)
            size = 11.6 if self.area=="The inland waters" else 12.4
            note = QUALIFIERS.get(name)
            if self.area=="The inland waters" and name=="Ashen Woods":
                note = "formerly the Greenweald"
            left,right,lo,hi = self.label_bounds(name,note,size,lx,ly)
            if left<2 or right>self.width-2 or lo<2 or hi>self.height-2:
                raise ValueError(f"{self.area}: label outside trim: {name}")
            for other,_,a,b,d,e,*_ in cards:
                if left<b+1 and right>a-1 and lo<e+1 and hi>d-1:
                    raise ValueError(f"{self.area}: overlapping labels: {name}, {other}")
            water = kind in ("river","lake","water")
            cards.append((name,note,left,right,lo,hi,lx,ly,size,water))
            if kind not in ("area","legend","water"):
                ex = min(max(x,left),right)
                ey = min(max(y,lo),hi)
                if hypot(x-ex,y-ey)>2:
                    for weight,ink in ((2.6,"#fff5da"),(1.0,"#243a3e")):
                        c.setLineWidth(weight)
                        c.setStrokeColor(HexColor(ink))
                        c.line(x,y,ex,ey)
                c.setStrokeColor(HexColor("#fff6d6"))
                c.setFillColor(HexColor("#71442b" if kind=="town" else "#183b42"))
                c.setLineWidth(1.2)
                c.circle(x,y,2.4,fill=1)
        for name,note,left,right,lo,hi,lx,ly,size,water in cards:
            # The dark hairline survives on snow; the white outer keyline survives on rock and sea.
            c.setStrokeColor(HexColor("#293639"))
            c.setLineWidth(3.2)
            c.roundRect(left,lo,right-left,hi-lo,2.5,stroke=1,fill=0)
            c.setStrokeColor(HexColor("#ffffff"))
            c.setLineWidth(2.0)
            c.setFillColor(HexColor("#174c60" if water else "#303936"))
            c.roundRect(left,lo,right-left,hi-lo,2.5,stroke=1,fill=1)
            c.setFillColor(HexColor("#ffffff"))
            c.setFont("Label",size)
            c.drawCentredString(lx,ly-size*.34,name)
            if note:
                c.setFont("Label",9.6)
                c.drawCentredString(lx,lo+2.8,note)
        c.restoreState()

    @staticmethod
    def label_bounds(name,note,size,x,y):
        width = pdfmetrics.stringWidth(name,"Label",size)+7
        if note:
            width = max(width,pdfmetrics.stringWidth(note,"Label",9.6)+7)
        return x-width/2,x+width/2,y-size*.65-(12 if note else 0),y+size*.65


def atlas_overview(width=414, additional_labels=()):
    labels = [
        ("White Waste",531,59), ("Midgard’s Shield",291,154), ("Throat of the World",565,215),
        ("Iron Bogs",141,254), ("Ashen Woods",337,324), ("Frozen Steppe",690,334),
        ("Inland waters",487,448), ("Splintered Fjords",128,504),
        ("Singing Islands",130,609), ("Weeping Coast",553,588),
    ]
    return MapPlate("Atlas of Svellheim",(0,0,920,661),width,labels+list(additional_labels))


def region_plate(name):
    bounds,width,labels = REGIONS[name]
    return MapPlate(name,bounds,width,labels)


def settlement_plate(name,width,height):
    name = name.removeprefix("The ")
    x,y,_ = PLACES[name]
    span = 176
    depth = span*height/width
    left = max(0,min(x-span/2,920-span))
    top = max(0,min(y-depth/2,661-depth))
    bounds = (left,top,left+span,top+depth)
    # Place lake villages on their documented shore, at an approximate landing.
    label = (name,left+span*.5,top+depth*.78)
    labels = [label]
    if name in ("Cairn Ness","Reedbank"):
        labels.append(("Urdvatn",left+span*.5,top+depth*.21))
    return MapPlate(name,bounds,width,labels)


def prepare_maps():
    """Keep the illustrated maps in the Markdown and PDF editions identical."""
    dest = BASE.parent/"regions"
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name in REGIONS:
            chart = region_plate(name)
            path = Path(tmp)/"plate.pdf"
            c = Canvas(str(path),pagesize=(chart.width,chart.height))
            chart.drawOn(c,0,0)
            c.save()
            stem = name.lower().replace("’","").replace(" ","-")
            subprocess.run(["pdftoppm","-singlefile","-r","216","-jpeg","-jpegopt","quality=95",
                            str(path),str(dest/stem)],check=True)
