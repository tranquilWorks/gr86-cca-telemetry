"""Check candidate circuit intent against the native XML and routed copper."""
from collections import defaultdict
import csv
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import pcbnew as pcb

root = Path(__file__).resolve().parents[1]
criteria = json.loads((root / "verification/criteria/changed-circuits.json").read_text())
with TemporaryDirectory() as directory:
    xml = Path(directory) / "design.xml"
    subprocess.run([os.environ.get("KICAD_CLI", "kicad-cli"), "sch", "export", "netlist",
                    "--format", "kicadxml", "-o", xml, root / "cad/GR86_Rev1.kicad_sch"], check=True)
    tree = ET.parse(xml)
pins = defaultdict(dict)
for net in tree.findall("nets/net"):
    for node in net.findall("node"):
        pins[node.get("ref")][node.get("pin")] = net.get("name")
parts = {part.get("ref"): part for part in tree.findall("components/comp")}
board = pcb.LoadBoard(str(root / "cad/GR86_Rev1.kicad_pcb"))
result = {"numbered_pins": {}, "routing": {}}
for item in criteria["parts"]:
    ref = item["reference"]
    expected = {str(i): net for i, net in enumerate(item["nets"], 1)}
    part = parts[ref]
    if (pins[ref] != expected or part.findtext("footprint") != item["footprint"]
            or part.findtext("fields/field[@name='SupplierMPN']") != item["mpn"]):
        raise ValueError(f"Schematic differs from the reviewed pin table for {ref}")
    fp = board.FindFootprintByReference(ref)
    observed = defaultdict(set)
    for pad in fp.Pads():
        if pad.GetNumber():
            observed[pad.GetNumber()].add(pad.GetNetname())
    if (fp.GetFPIDAsString() != item["footprint"]
            or dict(observed) != {key: {net} for key, net in expected.items()}):
        raise ValueError(f"Physical copper differs from the reviewed package for {ref}")
    result["numbered_pins"][ref] = len(expected)
with (root / "assembly/board-gpio.csv").open() as stream:
    assignments = list(csv.DictReader(stream))
functions = {node.get("pin"): node.get("pinfunction") for net in tree.findall("nets/net")
             for node in net if node.get("ref") == "U201"}
seen = set()
for row in assignments:
    gpio = int(row["gpio"])
    pad = row["module_pad"]
    function = {43: "TXD0", 44: "RXD0"}.get(gpio, f"IO{gpio}")
    if (gpio in seen or functions.get(pad) != function
            or pins["U201"].get(pad) != row["schematic_net"]):
        raise ValueError(f"Module assignment differs at GPIO{gpio}")
    seen.add(gpio)
result["module_assignments"] = len(seen)
rule = criteria["routing"]
for net in rule["nets"]:
    tracks = [t for t in board.GetTracks() if t.GetNetname() == net]
    vias = sum(isinstance(t, pcb.PCB_VIA) for t in tracks)
    segments = [t for t in tracks if not isinstance(t, pcb.PCB_VIA)]
    layers = sorted({t.GetLayerName() for t in segments})
    length = sum(t.GetLength() for t in segments) / 1e6
    width = min(t.GetWidth() for t in segments) / 1e6
    if (layers != [rule["layer"]] or vias > rule["max_vias"] or width < rule["min_width_mm"]
            or length > rule["max_length_mm_per_net"]):
        raise ValueError(f"Switch routing regression on {net}")
    result["routing"][net] = dict(length_mm=round(length, 5), min_width_mm=width, layers=layers, vias=vias)
print(json.dumps(result, indent=2))
