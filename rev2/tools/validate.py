"""Check Rev2's issued artifacts against the independently exported H3 wiring baseline."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--kicad-cli", default="kicad-cli")
args = parser.parse_args()

def rows(relative):
    with (ROOT / relative).open() as stream:
        return list(csv.DictReader(stream))

def report(name):
    return json.loads((ROOT / "verification" / name).read_text())

def require(test, reason):
    if not test:
        raise ValueError(reason)

h3 = {(r["ref"], r["pin"]): r["net"] for r in rows("verification/H3-numbered-pins.csv")}
with tempfile.TemporaryDirectory() as temp:
    netlist = Path(temp) / "net.xml"
    subprocess.run([args.kicad_cli, "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", netlist, ROOT / "cad/GR86_Rev1.kicad_sch"], check=True)
    xml = ET.parse(netlist)
    smd_positions = Path(temp) / "smd.csv"
    subprocess.run([args.kicad_cli, "pcb", "export", "pos", "--format", "csv", "--smd-only",
                    "--side", "both", "--exclude-dnp", "-o", smd_positions,
                    ROOT / "cad/GR86_Rev1.kicad_pcb"], check=True, stdout=subprocess.DEVNULL)
    with smd_positions.open() as stream:
        native_smd_refs = {row["Ref"] for row in csv.DictReader(stream)}
native = {(n.get("ref"), n.get("pin")): net.get("name")
          for net in xml.findall("nets/net") for n in net.findall("node")}
trim = "/Power_3V3/FB_SERIES_TRIM"
expected = {("R156", "2"): ("GND", trim), ("R180", "1"): (None, trim),
            ("R180", "2"): (None, "GND"), ("U301", "9"): ("GND", None),
            ("U1002", "9"): ("GND", None)}
expected.update({("D121","1"): (None,"5V_SW"), ("D121","2"): (None,"GND")})
delta = {k: (h3.get(k), native.get(k)) for k in h3.keys() | native.keys() if h3.get(k) != native.get(k)}
require(delta == expected, f"Unexpected hardware-to-firmware wiring changes {delta}")
drc = report("DRC.json")
require(not any(drc[k] for k in ("violations", "unconnected_items", "schematic_parity")), "DRC")
require(not any(x["violations"] for x in report("ERC.json")["sheets"]), "ERC")
cam = report("CAM-continuity.json")
require(not any(cam[k] for k in ("shorts", "opens", "unmatched", "unprobed_conductive_groups")), "CAM connectivity")
with ZipFile(ROOT / "manufacturing/Gerbers-and-drills.zip") as films:
    for name, digest in {**cam["film_sha256"], **report("CAM-mask.json")["sha256"]}.items():
        require(hashlib.sha256(films.read(name)).hexdigest() == digest, "Mismatched film " + name)
require(hashlib.sha256((ROOT / "manufacturing/electrical-test.d356").read_bytes()).hexdigest() == cam["test_sha256"], "Mismatched IPC-D-356")
sides = report("CAM-mask.json")["sides"]
for side, count in (("Top", 1), ("Bot", 4)):
    require(len(sides[side]["shared_openings"]) == count, side + " shared openings")
    webs = sides[side]["webs_below"]
    require(len(webs) == (0 if side == "Top" else 12), side + " mask exceptions")
    for web in webs:
        refs = {pad.split(".")[0] for group in web["pads"] for pad in group}
        require(len(refs) == 1 and refs <= {"U301", "U1002"} and web["mm"] >= .15, "CAN mask dam")
placements = rows("manufacturing/CPL.csv")
flat = {r["Designator"]: r for r in rows("manufacturing/by-designator.csv")}
assembly_fields = {
    c.get("ref"): {p.get("name"): p.get("value") for p in c.findall("property")}
    for c in xml.findall("components/comp")
}
for ref in flat:
    expected_process = "FACTORY_SMT" if ref in native_smd_refs else "FACTORY_THT"
    fields = assembly_fields[ref]
    require(fields.get("Assembly") == expected_process, f"{ref} requires {expected_process}")
    require(fields.get("ProcurementRoute") != "LOCAL_INSTALL", f"{ref} is factory fitted")
bom = [(ref, row["LCSC Part #"]) for row in rows("manufacturing/BOM.csv") for ref in row["Designator"].split(",")]
catalog = [(ref, row["code"]) for row in report("JLC-catalog.json") for ref in row["references"]]
require(len(placements) == len(flat) == len(bom) == 301, "Factory population")
require({r["Designator"] for r in placements} == set(flat), "Positions and factory scope")
require(sorted(bom) == sorted(catalog) == sorted((ref,r["LCSC Part #"]) for ref,r in flat.items()), "Factory BOM and supplier codes")
for ref, mpn in {"U151":"LM63625DQPWPRQ1", "L151":"XGL6030-682MEC", "L121":"SRP1265A-470M", "D121":"RB088LAM150TFTR", "U121":"LM5013QDDARQ1",
                 "R121":"RT0603BRD0714K7L", "R124":"CRCW060322K0FKEA",
                 "L406":"FHW0603UC1N6KST", "R158":"HoRS2512-1W-300mR-1%",
                 "R110":"HoRS2512-2W-470mR-1%", "R507":"HoRS2512-2W-470mR-1%"}.items():
    require(flat[ref]["MPN"] == mpn, "Unexpected sourced part at " + ref)
require(native[("L151","1")] == "3V3_SW" and native[("L151","2")] == "3V3_SOURCE", "Buck winding datum")
require(flat["U201"]["MPN"] == "ESP32-S3-WROOM-1-N8R2", "Module variant")
require(rows("manufacturing/owner-install.csv") == [{"Designator": "U401", "MPN": "PA1616D"}], "Owner population")
require(all(k in flat for k in ("F1","F101","F1101",*(f"J70{i}" for i in range(1,7)))), "THT and fuse placement")
require(not ({"R301","R306"} & flat.keys()), "Vehicle transmit or termination link installed")
require(all("dnp" in {x.get("name") for x in xml.find(f"components/comp[@ref='{ref}']").findall("property")} for ref in ("R301","R306")), "CAN1 schematic defaults")
print(f"{len(native)} numbered pin-to-net entries, {len(expected)} intentional delta entries; "
      f"{len(placements)} factory placements, {len(set(dict(bom).values()))} supplier codes, "
      f"{sum(cam['records'].values())} IPC-D-356 records. Source and manufacturing checks passed.")
