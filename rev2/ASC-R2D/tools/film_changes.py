"""Compare front and rear etched copper directly from two issued factory film sets."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pymupdf as pdf
from shapely import union_all
from shapely.geometry import GeometryCollection
from check_copper_connectivity import film_islands


def copper(archive, suffix, directory):
    with ZipFile(archive) as films:
        name, = (entry for entry in films.namelist() if entry.endswith(suffix))
        path = directory / Path(name).name
        path.write_bytes(films.read(name))
    return union_all(film_islands(path, GeometryCollection()))


def paths(geometry, color):
    if geometry.is_empty:
        return ""
    if geometry.geom_type != "Polygon":
        return "".join(paths(part, color) for part in geometry.geoms if part.geom_type in ("Polygon", "MultiPolygon", "GeometryCollection"))
    data = []
    for ring in (geometry.exterior, *geometry.interiors):
        data.append("M" + " L".join(f"{x:.4f},{y:.4f}" for x,y in ring.coords) + " Z")
    return f'<path fill="{color}" fill-rule="evenodd" d="{" ".join(data)}"/>'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("pdf", type=Path)
    a = p.parse_args()
    with TemporaryDirectory() as tmp, pdf.open() as document:
        for suffix, side in ((".gtl", "Front"), (".gbl", "Rear")):
            old = copper(a.baseline, suffix, Path(tmp))
            new = copper(a.candidate, suffix, Path(tmp))
            x0,y0,x1,y1 = old.union(new).bounds
            lost, gained = old.difference(new), new.difference(old)
            xform = f"translate({x0+x1} {y0+y1}) scale(-1 -1)" if side=="Rear" else f"translate(0 {y0+y1}) scale(1 -1)"
            width, height = x1-x0+2, y1-y0+2
            drawing = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" '
                       f'viewBox="{x0-1} {y0-1} {width} {height}"><g transform="{xform}">' +
                       paths(old.intersection(new), "#dedede") + paths(lost, "#b23a24") + paths(gained, "#006998") + "</g></svg>")
            with pdf.open(stream=drawing.encode(),filetype="svg") as svg, pdf.open(stream=svg.convert_to_pdf(),filetype="pdf") as converted:
                page=document.new_page(width=792,height=612)
                page.insert_text((32,35),f"ASC-R2C to ASC-R2D   |   {side} copper, viewed from component side",fontsize=16)
                page.insert_text((32,55),f"Gray shared copper     Red removed {lost.area:.3f} mm2     Blue added {gained.area:.3f} mm2",fontsize=10)
                page.show_pdf_page(pdf.Rect(25,70,765,585),converted,0)
        document.save(a.pdf,garbage=4,deflate=True,no_new_id=True)


if __name__=="__main__":
    main()

