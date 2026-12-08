"""Compare two stock KiCad CLI versions on copies of the same editable Rev2 sources."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("native_cli")
parser.add_argument("second_cli")
args = parser.parse_args()
pins = []
results = {}
with tempfile.TemporaryDirectory() as tmp:
    for expected, cli in [("9.0.9", args.native_cli), ("10.0.6", args.second_cli)]:
        directory = Path(tmp) / expected
        shutil.copytree(root / "cad", directory)
        version = subprocess.check_output([cli, "version"], text=True).strip()
        if version != expected:
            raise ValueError(f"Expected KiCad {expected}, found {version}")
        board = directory / "GR86_Rev1.kicad_pcb"
        sch = directory / "GR86_Rev1.kicad_sch"
        def run(*command):
            subprocess.run([cli, *command], check=True, stdout=subprocess.DEVNULL)
        run("sch", "erc", "--format", "json", "-o", directory/"erc.json", sch)
        run("pcb", "drc", "--schematic-parity", "--format", "json", "-o", directory/"drc.json", board)
        run("sch", "export", "netlist", "--format", "kicadxml", "-o", directory/"net.xml", sch)
        erc = json.loads((directory/"erc.json").read_text())
        drc = json.loads((directory/"drc.json").read_text())
        counts = {k:len(drc[k]) for k in ("violations", "unconnected_items", "schematic_parity")}
        counts["erc"] = sum(len(s["violations"]) for s in erc["sheets"])
        if any(counts.values()):
            raise ValueError((version, counts))
        pinset = sorted((n.get("ref"), n.get("pin"), net.get("name"))
                        for net in ET.parse(directory/"net.xml").findall("nets/net")
                        for n in net.findall("node"))
        counts["numbered_pins"] = len(pinset)
        counts["numbered_pins_sha256"] = hashlib.sha256(json.dumps(pinset, separators=(",",":")).encode()).hexdigest()
        results[version] = counts
        pins.append(pinset)
if pins[0] != pins[1]:
    raise ValueError("The two KiCad versions disagree on numbered pin connectivity")
print(json.dumps(results, indent=2))
