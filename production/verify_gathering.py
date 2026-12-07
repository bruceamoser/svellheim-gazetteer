"""Check the assembled volume against the Markdown. Visual map review is separate."""
import re
import subprocess
import unicodedata
from xml.etree import ElementTree

import pikepdf
from build_gathering import CHAPTERS, OUT, ROOT, assemble, related_map


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).lower())


def verify_introduction(scenes, book):
    entries = [(i,scene) for i,scene in enumerate(scenes,1) if scene.chapter=="Introduction"]
    handout = OUT.with_name("Svellheim-Players-Introduction.pdf")
    assert len(entries)==5
    with pikepdf.open(handout) as player:
        assert len(player.pages)==len(entries)
        assert [item.title for item in player.open_outline().root]==[p.title for _,p in entries]
        for i,(n,scene) in enumerate(entries,1):
            def page_body(path, number, footer):
                printed = subprocess.check_output(["pdftotext","-raw","-f",str(number),"-l",str(number),
                                                   path,"-"],text=True)
                body=printed.split(scene.title,1)[1]
                if footer=="CONTENTS":
                    return re.sub(r"CONTENTS\s*/\s*2\s*(?:MAP\s*/\s*\d+\s*)?\d+","",body,count=1)
                return body.rsplit(footer,1)[0]
            main = page_body(OUT,n,"CONTENTS")
            public = page_body(handout,i,"OMNISCIENTFORGE LLC")
            assert words(main)==words(public), f"Player copy differs on {scene.title}"
            if scene.kind=="world":
                cities=(ROOT/"gazetteer/02-hrafnborg.md").read_text()
                for city in re.findall(r"^## (.+)$",cities,re.M):
                    assert city.removeprefix("The ") in main, f"Missing map entry: {city}"
            if scene.kind=="calendar":
                for row in scene.body.splitlines():
                    if row.startswith("|") and "---" not in row:
                        for cell in row.strip("|").split("|"):
                            assert " ".join(words(cell)) in " ".join(words(main)), cell

    pages = {p.obj.objgen: i for i,p in enumerate(book.pages,1)}
    calendar_page = next(i for i,p in entries if p.kind=="calendar")
    links = [(pages[a.Dest[0].objgen], list(map(float,a.Rect))) for a in book.pages[1].Annots]
    rect = next(r for dest,r in links if dest==calendar_page)
    for dest,r in links:
        if dest!=calendar_page:
            assert min(r[2],rect[2])<=max(r[0],rect[0]) or min(r[3],rect[3])<=max(r[1],rect[1]), "Overlapping calendar shortcut"


def verify():
    scenes = assemble()
    links = 0
    with pikepdf.open(OUT) as pdf:
        assert len(pdf.pages) == len(scenes), "Page count differs from the manuscript"
        verify_introduction(scenes,pdf)
        numbers = {p.obj.objgen: i for i, p in enumerate(pdf.pages, 1)}
        assert len(pdf.open_outline().root) == len(CHAPTERS) + 1
        for number, (scene, page) in enumerate(zip(scenes, pdf.pages), 1):
            targets = [numbers[a.Dest[0].objgen] for a in page.get("/Annots", []) if a.get("/Dest")]
            links += len(targets)
            if scene.kind == "text":
                ref = related_map(scene, scenes)
                if ref:
                    assert ref in targets, f"Map link on page {number}"
                text = subprocess.check_output(["pdftotext", "-f", str(number), "-l", str(number),
                                                "-raw", OUT, "-"], text=True)
                body = text.split(scene.title, 1)[1]
                body = re.sub(r"CONTENTS\s*/\s*2\s*(?:MAP\s*/\s*\d+\s*)?\d+", "", body)
                assert words(scene.body) == words(body), f"Text differs on page {number}"
    bbox = subprocess.check_output(["pdftotext", "-bbox", OUT, "-"])
    for page in ElementTree.fromstring(bbox).findall(".//{*}page"):
        width, height = (float(page.attrib[k]) for k in ("width", "height"))
        for word in page.findall(".//{*}word"):
            x0, y0, x1, y1 = (float(word.attrib[k]) for k in ("xMin", "yMin", "xMax", "yMax"))
            assert 0 <= x0 <= x1 <= width and 0 <= y0 <= y1 <= height, word.text
    print(f"Verified {len(scenes)} pages, {links} internal links, manuscript text, and trim bounds.")


if __name__ == "__main__":
    verify()
