#!/usr/bin/env python3
"""Replot the BASE-3 schematic set and add direct PDF links between matching pins."""
import shutil
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import pymupdf as pdf

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "cad" / "GR86_Rev1.kicad_sch"
OUT = ROOT / "drawings" / "GR86_BASE3_Schematics.pdf"
PT = 72 / 10  # schematic grid in PDF points (100 mil)


def export(folder):
    source = shutil.copytree(SOURCE.parent, folder / "cad") / SOURCE.name
    plot = folder / "pages.pdf"
    netlist = folder / "netlist.xml"
    subprocess.run(["kicad-cli", "sch", "export", "pdf", "--exclude-drawing-sheet",
                    "--exclude-pdf-property-popups", "--draw-hop-over", "--no-background-color",
                    "-o", str(plot), str(source)], check=True)
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", str(netlist), str(source)], check=True)
    return pdf.open(plot), ET.parse(netlist)


def context(doc, src, area, dst, focus=None):
    """Retain circuit context on arrival. Fit a wider region than the pin alone."""
    page = doc[src - 1]
    r = pdf.Rect(area)
    dest = doc[dst - 1]
    if focus is not None:
        x, y = focus
        left = min(max(0, x - 360), dest.rect.width - 720)
        top = min(max(0, y - 224), dest.rect.height - 448)
        bottom = dest.rect.height - top - 448
        view = f"/FitR {left:.2f} {bottom:.2f} {left+720:.2f} {bottom+448:.2f}"
    else:
        view = "/Fit"
    # A standard GoTo PDF annotation, with no embedded script or external target.
    n = doc.get_new_xref()
    box = r * ~page.transformation_matrix
    doc.update_object(n, "<< /Type /Annot /Subtype /Link /Border [0 0 0] "
                      f"/Rect [{' '.join(f'{v:.3f}' for v in box)}] "
                      f"/Dest [{dest.xref} 0 R {view}] >>")
    kind, val = doc.xref_get_key(page.xref, "Annots")
    if kind == "xref":
        val = doc.xref_object(int(val.split()[0]))
        kind = "array"
    if kind == "null":
        val = "[]"
    elif kind != "array":
        raise RuntimeError("Unexpected PDF annotation list")
    doc.xref_set_key(page.xref, "Annots", val[:-1] + f" {n} 0 R]")


def cross_refs(doc, xml):
    sheets = {s.get("name"): int(s.get("number")) for s in xml.findall("design/sheet")}
    refs = {c.get("ref"): sheets[c.find("sheetpath").get("names")]
            for c in xml.findall("components/comp")}
    nets = {net.get("name"): {refs[n.get("ref")] for n in net.findall("node")}
            for net in xml.findall("nets/net")}
    words = {i: p.get_text("words") for i, p in enumerate(doc, 1)}
    tags = {}
    for src, page in enumerate(doc, 1):
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(s["text"] for s in line["spans"]).strip()
                if not re.fullmatch(r"\[\d\d(?: / \d\d)*\]", text):
                    continue
                targets = set(map(int, re.findall(r"\d+", text)))
                box = pdf.Rect(line["bbox"])
                cy = (box.y0 + box.y1) / 2
                matches = [(max(box.x0-w[2], w[0]-box.x1), w[4], w) for w in words[src]
                           if abs((w[1]+w[3])/2-cy) < 3 and nets.get(w[4]) == targets | {src}]
                if not matches or min(matches)[0] > 44:
                    raise ValueError(f"Unresolved sheet reference {text} at {src} {box}")
                gap, name, w = min(matches)
                if gap < 0:
                    raise ValueError(f"Overlapping tag and reference on S{src} at {name}")
                spans = [(int(s["text"].strip("[] ")), pdf.Rect(s["bbox"]))
                         for s in line["spans"] if re.fullmatch(r"\[?\d\d\]?", s["text"].strip())]
                if {n for n, r in spans} != targets:
                    raise ValueError(f"Could not identify individual links {text} on S{src}")
                tags[src, name] = ((w[0]+w[2])/2, cy), spans
    total = 0
    for (src, name), (_, spans) in tags.items():
        for dst, r in spans:
            focus, _ = tags[dst, name]
            context(doc, src, r + (-2, -2, 2, 2), dst, focus)
            total += 1
    test_points = {ref: page for ref, page in refs.items() if ref.startswith("TP")}
    for ref, page in refs.items():
        if not any(w[4] == ref for w in words[page]):
            raise ValueError(f"Missing {ref} from sheet {page}")
    for ref, dst in test_points.items():
        # The test directory occupies two equal banks on S12.
        row = next(w for w in words[12] if w[4] == ref and 27*PT < w[1] < 109*PT)
        x, y = (7 if row[0] < 115*PT else 119) * PT, (row[1]+row[3])/2
        point = next(w for w in words[dst] if w[4] == ref and
                     7.4 < abs(w[3]-w[1]) < 8.0)
        focus = ((point[0]+point[2])/2, (point[1]+point[3])/2)
        context(doc, 12, (x, y-12, x+107*PT, y+12), dst, focus)
        context(doc, dst, pdf.Rect(point[:4]) + (-2, -2, 2, 2), 12, (x+50*PT, y))
    print(f"{len(refs)} symbols in place, {total} off-sheet links, {len(test_points)} test point pairs")


def navigate(doc, xml):
    if len(doc) != 21:
        raise ValueError("Expected 21 BASE-3 sheets")
    titles = {int(s.get("number")): s.findtext("title_block/title")
              for s in xml.findall("design/sheet")}
    for level, old, number, target in doc.get_toc(False):
        if level <= 2:
            label = f"{number:02d}   {titles[number]}"
            doc.xref_set_key(target["xref"], "Title", pdf.get_pdf_str(label))
            if level == 1:
                doc.xref_set_key(target["xref"], "Count", "20")
    for i in range(1, 22):
        for n, x, width in [(1, 167, 12), (12, 186, 15)]:
            if i != n:
                context(doc, i, pdf.Rect(x, 151.25, x+width, 154.75) * PT, n)
    doc.set_metadata({**doc.metadata, "title": "GR86 H2 telemetry | BASE-3 electrical schematics",
                      "subject": "ASC-R2D, engineering review E1, PCB profile 6",
                      "keywords": "GR86, BRZ, H2, ASC-R2D, BASE-3, KiCad"})
    doc.xref_set_key(doc.pdf_catalog(), "PageMode", "/UseOutlines")


def main():
    with TemporaryDirectory() as tmp:
        doc, xml = export(Path(tmp))
        navigate(doc, xml)
        cross_refs(doc, xml)
        OUT.parent.mkdir(exist_ok=True)
        doc.save(OUT, garbage=3, deflate=True)
        doc.close()
    with pdf.open(OUT) as check:
        print(f"{len(check)} sheets, {sum(len(p.get_links()) for p in check)} links in {OUT}")


if __name__ == "__main__":
    main()
