"""Set Restore the Flame, Book One from its Markdown scenes and painted maps."""
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import pikepdf
from PIL import Image as Raster
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from build_book import AUTHOR, BLUE, INK, RUST, ROOT, H, W, jpeg, gold_interlace, interior_braid
from build_hrafnborg import CITY, PRECINCT
from burial_road_key import map_entries
from regional_art import atlas_overview
from atlas_places import PLACES

BASE = ROOT / "campaign/the-gathering"
OUT = ROOT / "output/pdf/Svellheim-The-Gathering.pdf"
M, GAP = 41, 23
WIDTH = W - 2*M
COL = (WIDTH-GAP)/2
PALE = "#d0d7d5"
NAVY = HexColor(BLUE)

@dataclass
class Page:
    chapter: str
    title: str
    body: str = ""
    kind: str = "text"
    key: str = ""

def label(c, s, x, y, size=9.5, color=RUST):
    c.setFillColor(HexColor(color))
    c.setFont("Label", size)
    c.drawString(x, y, s)

def title(c, s, y, size=27):
    while pdfmetrics.stringWidth(s, "BookBold", size) > WIDTH and size > 17:
        size -= .5
    c.setFillColor(NAVY)
    c.setFont("BookBold", size)
    c.drawString(M-1, y, s)

def markup(t):
    t = re.sub(r"\[([^]]+)\]\([^)]+\)",r"\1",t)
    t = re.sub(r"\*\*(.+?)\*\*",r"<b>\1</b>",escape(t))
    return re.sub(r"\*([^*]+?)\*",r"<i>\1</i>",t)

def paragraph(t, size, leading, face="Book", color=INK):
    return Paragraph(markup(t), ParagraphStyle("body",fontName=face,fontSize=size,
                     leading=leading,textColor=HexColor(color),allowOrphans=0,allowWidows=0))

def drawp(c, t, x, top, w, size=11.0, leading=15.4, face="Book", color=INK):
    p=paragraph(t,size,leading,face,color)
    h=p.wrap(w,2000)[1]
    p.drawOn(c,x,top-h)
    return top-h

def pic(c,path,x,y,w,h):
    """Aspect fit; coordinates are the picture's containing rectangle."""
    with Raster.open(path) as im:
        scale=min(w/im.width,h/im.height)
        dw,dh=im.width*scale,im.height*scale
    px,py=x+(w-dw)/2,y+(h-dh)/2
    c.drawImage(ImageReader(BytesIO(jpeg(Path(path)))),px,py,dw,dh)
    return px,py,dw,dh

def parse(ch, s):
    parts=re.split(r"^## (.+)$",s,flags=re.M)
    return [Page(ch,title,body.strip()) for title,body in zip(parts[1::2],parts[2::2])]

def numbered(ch):
    return f"Chapter {ch}" if ch.isdigit() else ch

def city_entries():
    s=(ROOT/"campaign/02-hrafnborg.md").read_text()
    return re.findall(r"^### (\d{2}|[A-H])\. (.+)\n\n([^\n]+)",s,re.M)

# Normalized positions measured on the final paintings, origin at top left.
PLATES={
"town":("maps/stairwatch/freight-court.png","View uphill from the western approach. Sleds unload before the porters’ track climbs beside the giant steps.",[
(.44,.83,"Freight sheds","Teamsters leave their loads and hire porters to take them up the pass."),
(.27,.46,"The Hearthstone","Travelers who cannot pay for a bed can lay their blankets in the common hall."),
(.49,.60,"Road shelter","Solvi brings word of damaged shrines here between her rounds."),
(.665,.48,"The Broken Stair","Hild has news from the works on the road below the town."),
(.844,.535,"Chandler’s shop","The lit shop window faces the freight court. Lew rents the room upstairs."),
(.11,.16,"Mine mouth","The foot track climbs to the adit above the sheds.")]),
"mine":("maps/encounters/stairwatch-mine.png","The whole working is short enough to hear a call from the junction. Beyond the fall, tapping carries better than speech.",[
(.081,.475,"Mine mouth","The crew waits on the open slope with lifting gear and lamps."),
(.45,.51,"Cart junction","Both passages are visible from the upended cart."),
(.611,.129,"Vent","This opens to the hillside on the near side of the fall."),
(.87,.217,"Upper pocket","Two live miners are behind loose rock. One has a trapped foot."),
(.727,.77,"Burial room","Keli lies by the broken lid. The guardian stays inside this chamber.")]),
"ford":("maps/encounters/green-heart-crossing.png","The creek leads to the Green Heart. Both the timber road and the track off the plateau reach this clearing.",[
(.268,.441,"The hut","Dry ground behind low walls shelters a companion or conceals a follower."),
(.38,.174,"Fallen alder","Reach the living bank on the trunk above the stump."),
(.638,.599,"Gnawed root","The brood is under the east bank. The exposed root is still alive."),
(.515,.762,"Gravel ford","A shallow approach with a hollow under the east lip."),
(.80,.28,"Living birches","The trail into the grove leaves between the trees.")]),
"wall":("maps/encounters/west-wall.png","Looking straight down. West is left. The defenders can reach the market by following the lane off the right edge.",[
(.08,.462,"Broken wall","The Wight-Lord enters from the west with the first file of soldiers."),
(.219,.185,"Winch house","An indoor stair leads to the landing beside the wall walk."),
(.666,.19,"Timber yard","An open gate lets the defenders bring timbers into the lane."),
(.451,.71,"Cooper’s shop","The wounded can shelter behind the bench before making for the market."),
(.899,.475,"Upper lane","The road climbs toward the public spring beyond the edge of the plan.")])}

def assemble():
    pages=[Page("Front matter","The Gathering",kind="cover"),Page("Front matter","Contents and credits",kind="contents")]
    def manuscript(prefix,ch):
        return parse(ch,next(BASE.glob(prefix+"*.md")).read_text())
    introduction = manuscript("introduction", "Introduction")
    for page in introduction:
        if page.title == "A map of Svellheim":
            page.kind = "world"
        if page.title == "Keeping the calendar":
            page.kind = "calendar"
    pages += introduction + manuscript("00","Before play")
    src=(ROOT/"campaign/01-the-kings-call.md").read_text()
    call, burial=src.split("### The road past the burial ground",1)
    burial, king=burial.split("### What Harald has kept from the towns",1)
    intro, sections=burial.split("#### The ground",1)
    intro=re.sub(r"^\[Open the referee.+$","",intro,flags=re.M)
    intro=re.sub(r"^>\s*$","",intro,flags=re.M)
    opening=call.split("## The King’s Call",1)[1].strip()
    pages.append(Page("1","The king’s call",opening+"\n\n### Along the freight road\n\n"+intro.strip()))
    pages.append(Page("1","The winter burial ground",kind="plate",key="burial"))
    creatures, aftermath=sections.split("#### When the Warden draws")
    pages.append(Page("1","Who walks on the freight road?",creatures.split("#### The creatures")[1].strip()+"\n\n### When the Warden draws\n\n"+aftermath.split("#### What reaches the king")[0].strip()))
    gate=manuscript("02","2")
    gate[0].body="### Word from the burial road\n\n"+aftermath.split("#### What reaches the king")[1].strip()+"\n\n"+gate[0].body
    pages+=[Page("2","Hrafnborg",kind="city"),gate[0],gate[1],Page("2","The grove and the spring",kind="precinct"),gate[2]]
    pub,private=king.split("### In the king’s confidence",1)
    pub=re.sub(r"^\[Hrafnborg city map.+$","",pub,flags=re.M).strip()
    # The spring is in sight on the way to the household door.
    pages[-1].body=pub+"\n\n"+pages[-1].body
    pages += [Page("2","In the king’s confidence",private.strip()),gate[3]]
    pages.append(Page("3","The roads inland",kind="route"))
    pages+=manuscript("03","3")
    pages.append(Page("4","Stairwatch",kind="plate",key="town"))
    chapters=manuscript("04","4")
    pages+=chapters[:2]+[Page("4","The silver workings",kind="plate",key="mine"),chapters[2]]
    pages+=manuscript("05","5")
    pages.append(Page("5","The creek below the grove",kind="plate",key="ford"))
    pages+=manuscript("06","6")+manuscript("07","7")
    chapters=manuscript("08","8")
    pages+=chapters[:2]+[Page("8","The western breach",kind="plate",key="wall")]+chapters[2:]
    for start,end,heading in [(0,8,"The upper city"),(8,19,"Walls, harbor, and stores"),(19,32,"Lodgings and trades")]:
        entries=city_entries()[start:end]
        pages.append(Page("Street directory",heading,"\n\n".join("**"+n+". "+s+".** "+t for n,s,t in entries)))
    return pages

CHAPTERS={"Introduction":"An introduction to Svellheim","Before play":"Running the adventure","1":"The king’s call","2":"Inside the Chain",
"3":"From salt water to stone","4":"The finder at Stairwatch","5":"Two ways to the Green Heart",
"6":"The last Keeper","7":"The long road home","8":"The first siege of Hrafnborg","Street directory":"Hrafnborg street directory"}

def related_map(p, pages):
    by_chapter = {"Introduction":"A map of Svellheim","Before play":"A map of Svellheim","1":"The winter burial ground", "2":"Hrafnborg", "3":"The roads inland",
                  "4":"Stairwatch", "5":"The roads inland", "6":"The creek below the grove",
                  "7":"The roads inland","8":"Hrafnborg","Street directory":"Hrafnborg"}
    overrides = {"Three lamps underground":"The silver workings", "The ford below the living birches":"The creek below the grove",
                 "A hole in the western wall":"The western breach","The work waiting inside":"The grove and the spring",
                 "Harald and his guest":"The grove and the spring","The Keepers’ empty court":"The grove and the spring"}
    name=overrides.get(p.title,by_chapter.get(p.chapter))
    return next((n for n,page in enumerate(pages,1) if page.title==name),None)

def furniture(c,p,i,pages):
    label(c,numbered(p.chapter).upper(),M,750)
    if p.chapter in CHAPTERS and p.chapter.isdigit():
        label(c,CHAPTERS[p.chapter].upper(),M+83,750,9,BLUE)
    title(c,p.title,704)
    interior_braid(c,W/2-47,29,94)
    label(c,"CONTENTS   /   2",M,26,8.5,BLUE)
    ref=related_map(p,pages)
    if p.kind=="text" and ref:
        dest=f"MAP   /   {ref}"
        label(c,dest,W-147,26,8.5,BLUE)
        c.linkRect("",f"pg{ref}",(W-150,17,W-77,38),thickness=0)
    if p.key == "burial" or p.kind == "city":
        links = (("OPENING", i-1), ("WARDEN", i+1)) if p.key == "burial" else (("GATE", i+1),)
        for idx, (word, number) in enumerate(reversed(links)):
            x = W-132-idx*83
            label(c,f"{word}   /   {number}",x,26,8.5,BLUE)
            c.linkRect("",f"pg{number}",(x-3,17,x+65,38),thickness=0)
    c.setFillColor(NAVY);c.setFont("Label",10);c.drawRightString(W-M,26,str(i))
    c.linkRect("", "pg2", (M,18,M+140,37),relative=0,thickness=0)

def cover(c):
    p=ROOT/"artwork/harald-on-the-throne.png"
    with Raster.open(p) as im:
        scale=max(W/im.width,H/im.height)
        w,h=im.width*scale,im.height*scale
    c.drawImage(ImageReader(BytesIO(jpeg(p))),(W-w)/2,(H-h)/2,w,h)
    c.drawImage("artwork/svellheim-logo.png",70,597,472,472/3,mask="auto")
    c.setFillColor(HexColor("#15232b"));c.setFillAlpha(.88)
    c.rect(16,34,W-32,135,stroke=0,fill=1);c.setFillAlpha(1)
    c.setFillColor(HexColor("#f6e6c0"));c.setFont("Label",11)
    c.drawCentredString(W/2,141,"RESTORE THE FLAME     /     BOOK ONE")
    c.setFillColor(white);c.setFont("BookBold",39);c.drawCentredString(W/2,88,"The Gathering")
    c.setFillColor(HexColor("#f6e6c0"));c.setFont("Label",13);c.drawCentredString(W/2,55,AUTHOR)
    gold_interlace(c,W,H)

def contents(c,pages):
    y=666
    for ch,name in CHAPTERS.items():
        num=next(i for i,p in enumerate(pages,1) if p.chapter==ch)
        label(c,ch.zfill(2) if ch.isdigit() else "•",M,y,12)
        drawp(c,name,M+33,y+12,WIDTH-90,13,17,"BookBold",BLUE)
        c.setFillColor(NAVY);c.setFont("Label",13);c.drawRightString(W-M,y,str(num))
        right = M+220 if ch=="Introduction" else W-M
        c.linkRect("",f"pg{num}",(M,y-7,right,y+16),thickness=0)
        if ch=="Introduction":
            c.linkRect("",f"pg{num}",(W-M-20,y-7,W-M,y+16),thickness=0)
        y-=29
    calendar_page = next(n for n, page in enumerate(pages,1) if page.kind=="calendar")
    label(c,"PLAYER READING   /   3–7",M+242,666,8.5,BLUE)
    label(c,f"CALENDAR   /   {calendar_page}",M+371,666,9,BLUE)
    c.linkRect("",f"pg{calendar_page}",(M+368,660,M+469,678),thickness=0)
    y-=13
    label(c,"MAPS AT THE TABLE",M,y)
    maps=[(i,p.title) for i,p in enumerate(pages,1) if p.kind in ("city","precinct","plate","route","world")]
    for j,(i,t) in enumerate(maps):
        x=M+(j%2)*(COL+GAP);top=y-15-20*(j//2)
        drawp(c,t,x,top,COL-25,10.6,14)
        c.setFont("Label",10);c.setFillColor(NAVY);c.drawRightString(x+COL,top-11,str(i))
        c.linkRect("",f"pg{i}",(x,top-17,x+COL,top+1),thickness=0)
    y-=20*((len(maps)+1)//2)+28
    label(c,"PUBLICATION AND CREDITS",M,y)
    drawp(c,"World and original cartography by Bruce A. Moser",M,y-14,COL,10.5,15)
    drawp(c,"Cover artist · TBD",M,y-56,COL,10,14)
    drawp(c,"Cover illustration · Harald on the throne",M,y-77,COL,10,14)
    drawp(c,"Interior illustrations · The people and places of Svellheim",M,y-99,COL,10,14)
    x=M+COL+GAP
    for j,l in enumerate(["Published by OmniscientForge LLC","300 S 2nd St","Bellwood, PA 16617","www.omniscientforge.com","ISBN · TBD"]):
        drawp(c,l,x,y-14-j*17,COL,10.5,15)
    drawp(c,"Copyright © 2026 OmniscientForge LLC. All rights reserved.",x,y-107,COL,10,14)

def pin(c,x,y,txt,r=8):
    c.setFillColor(NAVY);c.setStrokeColor(white);c.setLineWidth(1.4)
    c.circle(x,y,r,fill=1,stroke=1);c.setFillColor(white);c.setFont("Label",r+1)
    c.drawCentredString(x,y-r*.34,txt)

def keyed_map(c,p):
    city=p.kind in ("city","precinct")
    if city:
        data=city_entries()[:32] if p.kind=="city" else city_entries()[32:]
        pos=CITY if p.kind=="city" else PRECINCT
        entries=[(px/1050,py/700,n,title,desc.split(". ")[0].rstrip(".")+".") for (px,py),(n,title,desc) in zip(pos,data)]
        name="capital" if p.kind=="city" else "ember-precinct"
        path=Path(f"maps/hrafnborg/{name}.png")
        cap=("View inland from the fjord. The burial road enters at the upper left. Leave by the East Gate for Stairwatch."
             if p.kind=="city" else "The city’s single flame spring runs through the cleft above and the lower chamber beneath it.")
    else:
        if p.key == "burial":
            path = "maps/encounters/burial-road-players.png"
            cap = "Place figures as each traveler chooses a position. Hrafnborg is off the right edge."
            data = map_entries((ROOT / "campaign/01-the-kings-call.md").read_text())
        else:
            path,cap,data=PLATES[p.key]
        entries=[(px,py,str(i),t,d) for i,(px,py,t,d) in enumerate(data,1)]
    x,y,w,h=pic(c,path,M,318,WIDTH,360)
    for u,v,n,_,_ in entries:
        pin(c,x+u*w,y+(1-v)*h,n,7.8 if city else 8.6)
    if p.key == "burial":
        bx, by = x+w-w/12-9, y+7
        c.setFillColor(white)
        c.roundRect(bx-4,by-3,w/12+8,17,3,stroke=0,fill=1)
        c.setStrokeColor(NAVY)
        c.line(bx,by,bx+w/12,by)
        label(c,"about 10 ft",bx+3,by+4,7,BLUE)
    bottom=drawp(c,cap,M,y-8,WIDTH,10,14,"BookItalic",BLUE)
    rows=(len(entries)+1)//2
    for col in range(2):
        yy=bottom-14
        for _,_,n,t,desc in entries[col*rows:(col+1)*rows]:
            xx=M+col*(COL+GAP)
            label(c,n,xx,yy-10,9.5)
            if p.kind=="city":
                yy=drawp(c,t,xx+21,yy,COL-21,10.2,13.05,"Label",BLUE)-1.2
            else:
                yy=drawp(c,t,xx+18,yy,COL-18,11.1,14.1,"BookBold",BLUE)
                yy=drawp(c,desc,xx+18,yy-2,COL-18,9.8,13.4)-8
        if yy < 40: raise ValueError((p.title,yy))

def world_map(c,p):
    prose, table = p.body.split("| 1 to 6",1)
    plate = atlas_overview(WIDTH,[("Ormá",312,411)])
    # Make space for the harbor and inland town symbols on this smaller-scale key.
    shifts = {"Splintered Fjords":(135,445), "Iron Bogs":(131,230),
              "Inland waters":(470,489)}
    plate.labels = [(name,*shifts.get(name,(x,y))) for name,x,y in plate.labels]
    top = 677
    base = top-plate.height
    plate.drawOn(c,M,base)
    sites = {}
    for line in table.splitlines()[2:]:
        for cell in line.strip("| ").split("|"):
            n, name = cell.strip().split(". ",1)
            sites[int(n)] = name
    for n, name in sorted(sites.items()):
        xx,yy,_ = PLACES[name]
        x,y = plate.project(xx,yy)
        pin(c,M+x,base+y,str(n),7)
    y=base-13
    for block in prose.strip().split("\n\n"):
        if not block.startswith("!"):
            y=drawp(c,block,M,y,WIDTH,11.2,15)-8
    for i,(n,name) in enumerate(sorted(sites.items())):
        col,row=divmod(i,6)
        x=M+col*WIDTH/3
        label(c,str(n),x,y-row*16-10,10)
        drawp(c,name,x+20,y-row*16,WIDTH/3-23,10.6,14)
    if y-6*16<40:
        raise ValueError("World map key exceeds page")


def calendar(c,p):
    intro, grid = p.body.split("| Summer",1)
    table, week = ("| Summer"+grid).split("### An ordinary week",1)
    y=672
    for block in intro.strip().split("\n\n"):
        y=drawp(c,block,M,y,WIDTH,11.5,16)-10
    widths=(105,COL-105,105,COL-105)
    xs=(M,M+105,M+COL+GAP,M+COL+GAP+105)
    for i,line in enumerate(table.strip().splitlines()):
        cells=[cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0]=="---":
            continue
        heights=[]
        for x,w,cell in zip(xs,widths,cells):
            bottom=drawp(c,cell,x,y,w-6,10.7,14.2,
                         "BookBold" if i==0 or cell[0].isdigit() else "Book")
            heights.append(y-bottom)
        y-=max(heights)+5
        c.setStrokeColor(HexColor(PALE))
        c.line(M,y,W-M,y)
        y-=6
    y=drawp(c,"An ordinary week",M,y-9,WIDTH,13,17,"BookBold",BLUE)-6
    for block in week.strip().split("\n\n"):
        y=drawp(c,block,M,y,WIDTH,11.4,16)-9
    if y<40:
        raise ValueError("Calendar exceeds page")


def route(c):
    regions=[("the-splintered-fjords","The king’s port","Leave Hrafnborg by the East Gate and turn inland at Herdweg after Frostfen Marshes."),("midgards-shield","The western approach","Greypass and Kross-stead lie on the climb to Stairwatch. The town stands below the giant steps."),("the-ashen-woods","The lower road","Take the long timber road to Askveld. Follow the creek through the burn to the surviving grove."),("the-frozen-steppe","The upper road","Cross Titan’s Stair onto the Bone-Fields. The timber notch turns back toward the grove through the mountains.")]
    for i,(f,t,d) in enumerate(regions):
        xx=M+(i%2)*(COL+GAP);yy=675-(i//2)*262
        pic(c,"maps/regions/"+f+".jpg",xx,yy-152,COL,152)
        end=drawp(c,t,xx,yy-162,COL,13,16,"BookBold",BLUE)
        drawp(c,d,xx,end-5,COL,10.9,15)
    drawp(c,"On the return, the sled road leads down from the burn to Greypass, the Hollow Waystation, Greyfen, and the capital. These four regional views have independent scales. The old woodland colors show the land beneath the snow.",M,137,WIDTH,11,16,"BookItalic",BLUE)

ART={
"At the table":"spots/ember-pot",
"The Keepers’ empty court":"spots/store-key","An afternoon in Hrafnborg":"spots/ferrymans-oar",
"Bryn at the Hollow Waystation":"gathering/bryn-ketilsdottir","A watchman’s supper at Greypass":"gathering/eirik-greyhand",
"A town under the steps":"gathering/lew-tosferd","What the king’s hound heard":"gathering/gragnir-the-druid",
"Thyra will open the gate":"gathering/thyra-blackhand","Seventeen people by a cold hearth":"gathering/kaelen-the-seventh",
"The upper city":"spots/harbor-tally","Lodgings and trades":"spots/weaving-shuttle"}
@lru_cache(maxsize=None)
def cutout(name):
    im=Raster.open(ROOT/"artwork"/(name+".png")).convert("RGBA")
    box=im.getchannel("A").point(lambda a:255 if a>24 else 0).getbbox()
    im=im.crop(box);im.thumbnail((650,650),Raster.Resampling.LANCZOS)
    return im

def blocks(body,size):
    result=[]
    for t in re.split(r"\n\s*\n",body):
        t=t.strip()
        if not t:continue
        head=t.startswith("### ")
        quote=t.startswith(">")
        if head:t=t[4:]
        if quote:t=re.sub(r"(?m)^> ?","",t)
        t=t.replace("\n"," ").strip()
        if not t:continue
        para=paragraph(t, size+1.0 if head else size,(size+1.0)*1.3 if head else size*1.4,
                       "BookBold" if head else "BookItalic" if quote else "Book",
                       RUST if head else BLUE if quote else INK)
        result.append((para,para.wrap(COL,2000)[1],5.4 if head else 8,head))
    return result

def height(items):
    return sum(h+g for _,h,g,_ in items)

def divide(items):
    # Prefer a paragraph boundary. Only split a long paragraph when it materially
    # improves column balance. Reject splits that strand a heading in column one.
    candidates=[]
    for i in range(1,len(items)):
        if not items[i-1][3]:
            a,b=items[:i],items[i:]
            candidates.append((max(height(a),height(b)),a,b))
    target=height(items)/2
    for i,(para,h,g,head) in enumerate(items):
        avail=target-height(items[:i])
        if head or not 0<avail<h:continue
        parts=para.split(COL,avail)
        if len(parts)!=2:continue
        bits=[(p,p.wrap(COL,2000)[1],g,False) for p in parts]
        a,b=items[:i]+bits[:1],bits[1:]+items[i+1:]
        candidates.append((max(height(a),height(b))+30,a,b))
    if not candidates:return items,[]
    _,a,b=min(candidates,key=lambda val:val[0])
    return a,b

def prose(c,p):
    top=670
    for size in (11.6,11.3,11.0,10.7,10.4,10.1,9.8):
        # At the opening and the hearing, turn the column at a change of speaker
        # or a new witness question. Keep the spoken passage on one side.
        cues = {"The king’s call": "Stop here.", "Witnesses at the gate": "A witness who thinks"}
        if p.title in cues:
            before, cue, after = p.body.partition(cues[p.title])
            if not cue:
                raise ValueError(f"Missing column cue on {p.title}")
            left, right = blocks(before,size), blocks(cue+after,size)
        else:
            left,right=divide(blocks(p.body,size))
        depth=max(height(left),height(right))
        if top-depth>=52:break
    else:raise ValueError("Copy overruns: "+p.title)
    for j,col in enumerate((left,right)):
        y=top
        for para,h,g,_ in col:
            para.wrap(COL,2000)
            para.drawOn(c,M+j*(COL+GAP),y-h);y-=h+g
    space=top-depth-54
    if p.title in ART and space>55:
        im=cutout(ART[p.title]);s=min(250/im.width,min(space-8,173)/im.height)
        w,h=im.width*s,im.height*s
        c.drawImage(ImageReader(im),(W-w)/2,49+(space-h)/2,w,h,mask="auto")

def player_introduction(pages):
    selected=[page for page in pages if page.chapter=="Introduction"]
    destination=OUT.with_name("Svellheim-Players-Introduction.pdf")
    with tempfile.TemporaryDirectory() as tmp:
        draft=Path(tmp)/"player.pdf"
        c=Canvas(str(draft),pagesize=(W,H),pageCompression=1)
        c.setAuthor(AUTHOR)
        c.setTitle("A Player’s Introduction to Svellheim")
        c.setCreator("OmniscientForge LLC")
        for i,p in enumerate(selected,1):
            c.bookmarkPage(f"player{i}")
            c.addOutlineEntry(p.title,f"player{i}",level=0)
            label(c,"THE GATHERING   /   A PLAYER’S INTRODUCTION",M,750)
            title(c,p.title,704)
            interior_braid(c,W/2-47,29,94)
            if p.kind=="world":
                world_map(c,p)
            elif p.kind=="calendar":
                calendar(c,p)
            else:
                prose(c,p)
            label(c,"OMNISCIENTFORGE LLC",M,26,8.5,BLUE)
            if p.kind!="world":
                dest=next(n for n,page in enumerate(selected,1) if page.kind=="world")
                label(c,f"WORLD MAP   /   {dest}",W-155,26,8.5,BLUE)
                c.linkRect("",f"player{dest}",(W-158,17,W-65,38),thickness=0)
            label(c,str(i),W-M-6,26,10,BLUE)
            c.showPage()
        c.save()
        shutil.copyfile(draft,destination)


def build():
    OUT.parent.mkdir(parents=True,exist_ok=True)
    pages=assemble()
    with tempfile.TemporaryDirectory() as tmp:
        draft=Path(tmp)/"book.pdf"; finished=Path(tmp)/"final.pdf"
        c=Canvas(str(draft),pagesize=(W,H),pageCompression=1)
        c.setCreator("OmniscientForge LLC")
        c.setSubject("A system-agnostic adventure in the third year of Fimbulwinter")
        prev=None
        for i,p in enumerate(pages,1):
            c.bookmarkPage(f"pg{i}")
            if p.chapter!=prev:
                c.addOutlineEntry(CHAPTERS.get(p.chapter,p.title),f"pg{i}",level=0,closed=False)
            elif p.kind!="contents":
                c.addOutlineEntry(p.title,f"pg{i}",level=1,closed=False)
            prev=p.chapter
            if p.kind=="cover":cover(c)
            else:
                furniture(c,p,i,pages)
                if p.kind=="contents":contents(c,pages)
                elif p.kind in ("plate","city","precinct"):keyed_map(c,p)
                elif p.kind=="world":world_map(c,p)
                elif p.kind=="calendar":calendar(c,p)
                elif p.kind=="route":route(c)
                else:prose(c,p)
            c.showPage()
        c.save()
        cli=shutil.which("pdfcraft-cli") or Path.home()/".local/bin/pdfcraft-cli"
        subprocess.run([cli,"edit",draft,"--out",finished,"--title","The Gathering | Restore the Flame, Book One","--author",AUTHOR],check=True)
        with pikepdf.open(finished) as pdf:
            assert len(pdf.pages)==len(pages) and "/Outlines" in pdf.Root
            assert len(pdf.pages[1].Annots)>=len(CHAPTERS)
        shutil.copyfile(finished,OUT)
    player_introduction(pages)

if __name__=="__main__":
    build()
