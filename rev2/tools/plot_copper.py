"""Plot the four Rev2 copper films, routed outline and absolute Excellon drills."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from gerbonara import GerberFile
from gerbonara.utils import MM
import pymupdf as pdf

from drill_artwork import read_excellon  # hardware/rev1/assembly in the product source

SVG = "http://www.w3.org/2000/svg"
LAYERS = [(".gtl", "Front copper"), (".g1", "Inner copper 1"),
          (".g2", "Inner copper 2"), (".gbl", "Back copper")]


def draw_drill(group, hole):
    x1, y1 = map(str, hole.start)
    if hole.start == hole.end:
        ET.SubElement(group, f"{{{SVG}}}circle", cx=x1, cy=y1, r=str(hole.diameter / 2), fill="white")
    else:
        x2, y2 = map(str, hole.end)
        ET.SubElement(group, f"{{{SVG}}}line", x1=x1, y1=y1, x2=x2, y2=y2,
                      stroke="white", **{"stroke-width": str(hole.diameter), "stroke-linecap": "round"})


def plot(archive, destination):
    with TemporaryDirectory() as tmp, ZipFile(archive) as files, pdf.open() as output:
        def extract(suffix):
            name, = (n for n in files.namelist() if n.endswith(suffix))
            target = Path(tmp) / Path(name).name
            target.write_bytes(files.read(name))
            return target

        edge = GerberFile.open(extract(".gm1"))
        holes = [hole for kind in ("PTH", "NPTH")
                 for hole in read_excellon(extract(f"-{kind}.drl"), kind, len(LAYERS))]
        for i, (suffix, title) in enumerate(LAYERS, 1):
            copper = GerberFile.open(extract(suffix))
            svg_root = ET.fromstring(str(copper.to_svg(force_bounds=edge.bounding_box(), margin=1, fg="#293e51")))
            group = svg_root.find(f"{{{SVG}}}g")
            for hole in holes:
                draw_drill(group, hole)
            for shape in edge.svg_objects(svg_unit=MM, fg="#b14d26"):
                group.append(ET.fromstring(str(shape)))
            ET.register_namespace("", SVG)
            with pdf.open(stream=ET.tostring(svg_root), filetype="svg") as svg:
                with pdf.open(stream=svg.convert_to_pdf(), filetype="pdf") as drawing:
                    page = output.new_page(width=792, height=612)
                    page.insert_text((36, 39), f"ASC-R2B   |   {title}", fontsize=18)
                    page.insert_text((36, 59), f"L{i} of 4    |    Viewed from above the PCB    |    Factory Gerber and Excellon", fontsize=10)
                    page.show_pdf_page(pdf.Rect(35, 76, 757, 560), drawing, 0)
                    page.insert_text((36, 590), "Orange shows the routed outline. White holes and slots follow the factory drills.", fontsize=9)
        output.set_toc([[1, name, i] for i, (_, name) in enumerate(LAYERS, 1)])
        output.save(destination, garbage=4, deflate=True, no_new_id=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gerber_zip", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    plot(args.gerber_zip, args.pdf)
