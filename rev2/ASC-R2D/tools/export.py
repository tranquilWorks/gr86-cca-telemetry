"""Build Rev2 quote files from the native schematic and routed PCB with KiCad 9.0.9."""
import argparse
import json
import csv
from collections import defaultdict
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from export_electrical_test import export

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "cad" / "GR86_Rev1"
FIELDS = ["Comment", "Designator", "Footprint", "LCSC Part #", "MPN", "Manufacturer"]


def write_csv(path, columns, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def export_all(cli, out):
    if subprocess.check_output([cli, "version"], text=True).strip() != "9.0.9":
        raise ValueError("KiCad 9.0.9 required to reproduce the reviewed artwork")
    out.mkdir(parents=True, exist_ok=True)
    board = PROJECT.with_suffix(".kicad_pcb")
    schematic = PROJECT.with_suffix(".kicad_sch")

    def run(*args):
        subprocess.run([cli, *args], check=True)

    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        net = scratch / "net.xml"
        positions = scratch / "pos.csv"
        run("sch", "export", "netlist", "--format", "kicadxml", "-o", net, schematic)
        run("pcb", "export", "pos", "--exclude-dnp", "--format", "csv",
            "--units", "mm", "--side", "both", "-o", positions, board)
        with positions.open() as stream:
            places = list(csv.DictReader(stream))
        by_ref = {r["Ref"]: r for r in places}
        if len(by_ref) != len(places):
            raise ValueError("Duplicate placed reference")
        groups, cpl, local, flat = defaultdict(list), [], [], []
        for part in ET.parse(net).findall("components/comp"):
            ref = part.attrib["ref"]
            flags = {x.get("name") for x in part.findall("property")}
            if flags & {"dnp", "exclude_from_bom"}:
                continue
            fields = {x.get("name"): x.text for x in part.findall("fields/field")}
            route = fields.get("Assembly")
            if route == "OWNER":
                local.append({"Designator": ref, "MPN": fields["MPN"]})
                continue
            p = by_ref.get(ref)
            value, land = part.findtext("value"), part.findtext("footprint")
            # Quote these exact MPNs through factory global sourcing. A missing library code
            # on any other line still invalidates the export.
            code = fields.get("LCSC") or ""
            global_parts = {"F1101":"08851.25DR","R122":"RNCF0805TKY4K99","R123":"RNCF0603TKY1K60"}
            global_part = ref in global_parts and fields.get("MPN") == global_parts[ref] and code == ""
            if (route not in {"FACTORY_THT", "FACTORY_SMT"} or not p or p["Val"] != value
                    or land.split(":")[-1] != p["Package"] or p["Side"] not in {"top", "bottom"}
                    or not (global_part or re.fullmatch(r"C\d+", code))):
                raise ValueError(f"{ref} has incomplete or mismatched assembly data")
            row = dict(zip(FIELDS, (value, ref, land, code, fields["SupplierMPN"], fields["Manufacturer"])))
            flat.append(row)
            groups[tuple(row[k] for k in FIELDS if k != "Designator")].append(ref)
            cpl.append({"Designator": ref, "Mid X": p["PosX"] + "mm", "Mid Y": p["PosY"] + "mm",
                        "Layer": p["Side"].capitalize(), "Rotation": p["Rot"]})
        if len(flat) != len({r["Designator"] for r in flat}) or local != [{"Designator":"U401","MPN":"PA1616D"}]:
            raise ValueError("Duplicate factory reference or unexpected owner population")
        contract = json.loads((Path(__file__).resolve().parents[1] / "verification/criteria/native-contract.json").read_text())
        actual = {r["Designator"]: [r["MPN"], r["Footprint"]] for r in flat}
        if actual != contract["factory"]:
            changed = sorted(ref for ref in set(actual) | set(contract["factory"])
                             if actual.get(ref) != contract["factory"].get(ref))
            raise ValueError(f"Factory population, MPN or land differs at {changed}")
        bom = [dict(zip(FIELDS, (value, ",".join(refs), land, code, mpn, brand)))
               for (value, land, code, mpn, brand), refs in groups.items()]
        write_csv(out/"BOM.csv", FIELDS, bom)
        write_csv(out/"CPL.csv", list(cpl[0]), cpl)
        write_csv(out/"by-designator.csv", FIELDS, flat)
        write_csv(out/"owner-install.csv", ["Designator", "MPN"], local)
        films = scratch/"films"
        films.mkdir()
        run("pcb", "export", "gerbers", "--layers",
            "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
            "--subtract-soldermask", "-o", str(films)+"/", board)
        run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute",
            "--excellon-separate-th", "--excellon-units", "mm", "-o", str(films)+"/", board)
        expected = {"gtl","g1","g2","gbl","gts","gbs","gtp","gbp","gto","gbo","gm1","drl","gbrjob"}
        files = sorted(films.iterdir())
        if len(files) != 14 or {p.suffix[1:] for p in files} != expected:
            raise ValueError(f"Unexpected Gerber or drill set: {[p.name for p in files]}")
        with zipfile.ZipFile(out/"ENGINEERING-REVIEW-Gerbers-and-drills.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, path.name)
        export(board, out/"electrical-test.d356", cli)
    print(f"{len(flat)} factory placements, {len(groups)} BOM lines, {len(local)} owner installation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--kicad-cli", default="kicad-cli")
    args = parser.parse_args()
    export_all(args.kicad_cli, args.out)
