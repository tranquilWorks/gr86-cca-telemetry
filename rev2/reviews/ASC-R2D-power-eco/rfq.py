"""Build the PWR-E2 files for supplier DFM and quotation from one native board."""
import argparse
import csv
import hashlib
import os
from collections import defaultdict
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from assembly_preview import HERE, ISSUED
sys.path.insert(0, str(ISSUED / "tools"))
from export import FIELDS, write_csv
from export_electrical_test import export
from factory_stencil import build_factory_films

def material_register(rows):
    parts = defaultdict(list)
    for row in rows:
        maker = {"Vishay Intertech": "Vishay", "RESI": "Resistor.Today"}.get(row["Manufacturer"], row["Manufacturer"])
        parts[row["MPN"], maker, row["LCSC Part #"]].extend(row["Designator"].split(","))
    quotes=[]
    for (part, maker, code), refs in sorted(parts.items()):
        quotes.append(dict(MPN=part, maker=maker, catalog_code=code, references=" ".join(sorted(refs)),
                           per_board=len(refs), net_5=5*len(refs), net_25=25*len(refs), net_50=50*len(refs),
                           allocation_lot_1="", allocation_lot_2="", attrition="", lifecycle="", unit_price="", lead_time=""))
    return quotes


def build(cad, out):
    cli = os.environ.get("KICAD_CLI", "kicad-cli")
    board = cad / "GR86_Rev1.kicad_pcb"
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as name:
        work = Path(name)
        xml, pos = work / "native.xml", work / "positions.csv"
        def run(*cmd):
            subprocess.run(cmd, check=True)
        run(cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", xml, board.with_suffix(".kicad_sch"))
        run(cli, "pcb", "export", "pos", "--exclude-dnp", "--format", "csv", "--units", "mm",
            "--side", "both", "-o", pos, board)
        run(sys.executable, HERE / "assembly_preview.py", xml, pos, work / "population.csv",
            "--owner-csv", out / "owner-install.csv")
        with (work / "population.csv").open() as stream:
            population = list(csv.DictReader(stream))
        lots = defaultdict(list)
        placements = []
        for row in population:
            key = tuple(row[k] for k in ("value", "footprint", "catalog_code", "mpn", "manufacturer"))
            lots[key].append(row["ref"])
            placements.append({"Designator": row["ref"], "Mid X": row["x_mm"]+"mm", "Mid Y": row["y_mm"]+"mm",
                               "Layer": row["side"].capitalize(), "Rotation": row["native_rotation_deg"]})
        bom = []
        for (val, land, code, part, maker), refs in sorted(lots.items()):
            bom.append(dict(zip(FIELDS, (val, ",".join(refs), land, code, part, maker))))
        quantities = material_register(bom)
        write_csv(out / "BOM.csv", FIELDS, bom)
        write_csv(out / "CPL.csv", list(placements[0]), placements)
        write_csv(out / "quote-material.csv", list(quantities[0]), quantities)
        run(os.environ.get("KICAD_PYTHON", sys.executable), ISSUED / "tools/datums.py", board,
            out / "CPL.csv", out / "placement-datums.csv")
        films = work / "films"
        films.mkdir()
        run(cli, "pcb", "export", "gerbers", "--layers",
            "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
            "--subtract-soldermask", "-o", str(films)+"/", board)
        run(cli, "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute",
            "--excellon-separate-th", "--excellon-units", "mm", "-o", str(films)+"/", board)
        files = sorted(films.iterdir())
        if len(files)!=14 or {p.suffix for p in files}!={".gtl",".g1",".g2",".gbl",".gts",".gbs",".gtp",".gbp",".gto",".gbo",".gm1",".drl",".gbrjob"}:
            raise ValueError("Missing or unexpected factory film")
        native_films = out.parent / "native-kicad-films.zip"
        with ZipFile(native_films, "w", ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, path.name)
        build_factory_films(native_films, out / "DFM-only-factory-films.zip")
        export(board, out / "electrical-test.d356", cli)
    names = ("DFM-only-factory-films.zip", "electrical-test.d356", "BOM.csv", "CPL.csv", "placement-datums.csv", "quote-material.csv", "owner-install.csv")
    (out / "SHA256SUMS").write_text("".join(hashlib.sha256((out/n).read_bytes()).hexdigest()+"  "+n+"\n" for n in names))
    print(f"{len(placements)} placements, {len(bom)} BOM lines, {sum(q['net_25'] for q in quantities)} components per lot of 25")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cad",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    build(a.cad,a.out)
