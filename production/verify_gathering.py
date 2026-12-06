"""Check the assembled volume against the Markdown. Visual map review is separate."""
import re
import subprocess
import unicodedata
from xml.etree import ElementTree

import pikepdf
from build_gathering import CHAPTERS, OUT, assemble, related_map


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).lower())


def verify():
    scenes = assemble()
    links = 0
    with pikepdf.open(OUT) as pdf:
        assert len(pdf.pages) == len(scenes), "Page count differs from the manuscript"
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
