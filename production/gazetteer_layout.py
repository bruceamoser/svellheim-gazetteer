"""Illustrated folios for the Svellheim reading edition."""
from io import BytesIO

from PIL import Image as Raster, ImageOps
from reportlab.platypus import Image, Paragraph, Table, TableStyle

# Centers on the 920-unit reference map. Lake villages share a lake detail
# because the painted map does not distinguish their individual landings.
CENTERS = {
    "Hrafnborg": (120, 480), "Saltvik": (226, 521), "Ketilsfjord": (55, 396),
    "Grátholm": (344, 546), "Brimstead": (633, 548), "Eldøy": (66, 588),
    "Thornwall": (284, 470), "Ormsund": (517, 538), "Strandvik": (270, 538),
    "Myrkwood": (192, 285), "Kolhavn": (405, 445), "Askveld": (550, 465),
    "Rindgate": (763, 400), "Stairwatch": (388, 360), "Cairn Ness": (668, 445),
    "Reedbank": (668, 445), "Beinvaka": (551, 374), "Frozen City": (449, 100),
}

def plate(path, width, height, *, center=None):
    with Raster.open(path) as original:
        image = original.convert("RGB")
        if center:
            x, y = center
            span = 186
            high = span * height / width
            left = min(max(0, x-span/2), 920-span)
            top = min(max(0, y-high/2), 665-high)
            box = (left/920, top/665, (left+span)/920, (top+high)/665)
            image = image.crop(tuple(round(v*s) for v,s in zip(box, image.size*2)))
        im = ImageOps.fit(image,(round(width*3), round(height*3)),centering=(.5,.48))
        buf = BytesIO()
        im.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    return Image(buf,width,height)

def columns(left, right, widths, gap):
    return Table([[left, right]], colWidths=[widths[0], widths[1]+gap], style=TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"), ("LEFTPADDING",(0,0),(-1,-1),0),
        ("LEFTPADDING",(1,0),(1,0),gap), ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),0), ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))

def balanced(items, width, gap):
    """Split running paragraphs at a line boundary, keeping heads with prose."""
    heights = [item.wrap(width, 2000)[1]+item.getSpaceBefore()+item.getSpaceAfter() for item in items]
    target = sum(heights)/2
    used = 0
    choices = []
    for i, (item, height) in enumerate(zip(items, heights)):
        if i and not items[i-1].getKeepWithNext():
            choices.append((abs(target-used), items[:i], items[i:]))
        if used < target < used+height and isinstance(item, Paragraph) and not item.getKeepWithNext():
            # Some paragraphs cannot split with only a single line left at either end.
            # Try the neighboring legal line breaks as well as the exact midpoint.
            lead = item.style.leading
            for offset in (0, -lead, lead, -2*lead, 2*lead):
                pieces = item.split(width, max(0, target-used-item.getSpaceBefore()+offset))
                if len(pieces)==2:
                    depth = used + pieces[0].wrap(width,2000)[1] + item.getSpaceBefore()
                    choices.append((abs(target-depth)+lead/2,items[:i]+pieces[:1],pieces[1:]+items[i+1:]))
        used += height
    if not choices:
        return columns(items, [], (width,width), gap)
    _, left, right = min(choices,key=lambda choice: choice[0])
    return columns(left,right,(width,width),gap)


# Each break falls at a change of subject. The image belongs to that folio.
# A number identifies the heading in the source, counting the chapter title as 0.
FOLIOS = {
    "03-history": [(0, "deepforged-hold"), (3, None), (7, None), (9, "titans-stair"), (11, "ormsund-silver-era")],
    "01-the-age-of-embers": [(0, "hrafnborg-cover"), (3, "roadside-shrine")],
    "06-pantheon": [(0, None), (5, "brimstead-weavers"), (9, None), (13, None),
                     (16, None), (21, None)],
    "08-factions": [(0, "harald-on-the-throne"), (4, None), (8, None)],
}

class FolioHeading(Paragraph):
    """Register a section when a column table actually draws its heading."""
    def draw(self):
        key, title, level = self.folio_destination
        doc = self.canv._doctemplate
        self.canv.bookmarkHorizontalAbsolute(key, self.canv.absolutePosition(0, self.height)[1])
        self.canv.addOutlineEntry(title, key, level-1, closed=level==2)
        if level<=2:
            doc.starts[key] = doc.page
        if level==1:
            doc.section = title
        super().draw()

# Objects and places that recur in the settlement accounts.
SETTLEMENT_ART = {
    "Hrafnborg": ("hrafnborg-cover", "Hrafnborg and the Ever-Ember above its harbor."),
    "Saltvik": ("spots/ferrymans-oar", "A boatman's oar."),
    "Ketilsfjord": ("spots/harbor-tally", "A tally records the toll paid at a crossing."),
    "Grátholm": ("atlas/wrecks", "The Mast-Forest off Grátholm."),
    "Brimstead": ("brimstead-weavers", "The weavers at Brimstead’s lighthouse."),
    "Eldøy": ("atlas/islands", "The warm terraces at Eldøy."),
    "Thornwall": ("spots/grain-carter", "A carter on the coastal road."),
    "Ormsund": ("ormsund-silver-era", "Ormsund before the long winter."),
    "Strandvik": ("atlas/strandvik", "Egg collectors cross to the nesting ledges at Strandvik."),
    "Myrkwood": ("atlas/bogs", "Houses raised above the wet ground at Myrkwood."),
    "Kolhavn": ("atlas/woods", "The charcoal country of the Ashen Woods."),
    "Askveld": ("spots/store-key", "An iron key for a storehouse."),
    "Rindgate": ("spots/cragbound-guide", "A Cragbound guide dressed for an exposed trail."),
    "Stairwatch": ("titans-stair", "The battle at Titan’s Stair."),
    "Cairn Ness": ("spots/ferrymans-oar", "An oar of the kind used at the lake crossing."),
    "Reedbank": ("spots/millers-loaves", "Bread to share with a guest at Reedbank."),
    "Beinvaka": ("atlas/steppe", "Carvers in the Bone-Fields."),
    "The Frozen City": ("atlas/ice", "Roofs and towers in the ice."),
}

FOLIO_TITLES = {
    ("03-history",7): "The Hollowking and the Peace",
    ("01-the-age-of-embers",3): "Worship and the Law of the House",
    ("06-pantheon",5): "Worship in the Towns and Ports",
    ("06-pantheon",13): "The Vanir in Field and Forest",
    ("08-factions",4): "Fuel, Iron, and the Open Road",
    ("08-factions",8): "Guardians, Councils, and Cults",
}

FOLIO_SPOTS = {
    ("03-history",3): "ferrymans-oar",
    ("03-history",7): "millers-loaves",
    ("06-pantheon",9): "grain-carter",
    ("06-pantheon",13): "cragbound-guide",
    ("06-pantheon",16): "ormsbani-scale",
    ("06-pantheon",21): "ember-pot",
    ("08-factions",4): "harbor-tally",
    ("08-factions",8): "weaving-shuttle",
}
