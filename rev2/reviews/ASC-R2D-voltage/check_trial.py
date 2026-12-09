"""Apply the schematic trial to a clean copy, run ERC and compare exported pins and parts."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CAD = Path("rev2/ASC-R2D/cad")
EXPECTED = {
    "R507": ("0.020R /1%", "WSL2512R0200FEA", ["OIL_EFUSE_OUT", "OIL_5V"]),
    "R1404": ("14.3R /0.1% 10ppm", "RT0603BRB0714R3L", ["EXC_DIV_BOT", "GND"]),
    "C501": ("47u /10V X7R", "GRM32ER71A476KE15L", ["OIL_DVDT", "OIL_EFUSE_RTN"]),
    "C507": ("220u /10V POLYMER", "10SVPE220M", ["OIL_5V", "GND"]),
    "C1409": ("220n /25V X7R", "GRM188R71E224KA88D", ["SENSOR_REG", "EXC_FB"]),
}


def read_netlist(path):
    doc = ElementTree.parse(path)
    parts = {entry.get("ref"): (entry.findtext("value"), entry.findtext("fields/field[@name='MPN']"),
                                entry.findtext("footprint")) for entry in doc.findall("components/comp")}
    pins = {(node.get("ref"), node.get("pin")): net.get("name")
            for net in doc.findall("nets/net") for node in net.findall("node")}
    return parts, pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    shutil.copytree(REPO / CAD, work / CAD)
    cli = os.environ.get("KICAD_CLI", "kicad-cli")
    schematic = str(work / CAD / "GR86_Rev1.kicad_sch")
    netlists = []
    for phase in ("fitted", "trial"):
        if phase == "trial":
            patch = str(HERE / "voltage-trial.patch")
            subprocess.run(["git","apply","--check",patch],cwd=work,check=True)
            subprocess.run(["git","apply",patch],cwd=work,check=True)
        xml = work / f"{phase}.xml"
        subprocess.run([cli,"sch","export","netlist","--format","kicadxml","-o",xml,schematic],check=True)
        subprocess.run([cli,"sch","erc","--exit-code-violations","--format","json",
                        "-o",work/f"{phase}-erc.json",schematic],check=True)
        netlists.append(read_netlist(xml))
    (old, old_pins), (new, new_pins) = netlists
    changed = {ref for ref in old.keys() | new.keys() if old.get(ref) != new.get(ref)}
    if changed != EXPECTED.keys() or new.keys()-old.keys() != {"C507","C1409"}:
        raise ValueError(f"Unexpected changed references: {changed}")
    if any(new_pins.get(key) != net for key, net in old_pins.items()):
        raise ValueError("An existing schematic pin changed net")
    new_terminals = {(ref,str(pin)) for ref in ("C507","C1409") for pin in (1,2)}
    if new_pins.keys()-old_pins.keys() != new_terminals:
        raise ValueError("Unexpected added schematic pin")
    items = {}
    for ref,(value,mpn,nets) in EXPECTED.items():
        actual = [new_pins[ref,"1"],new_pins[ref,"2"]]
        if new[ref][:2] != (value,mpn) or actual != nets:
            raise ValueError(f"Trial model differs from native schematic at {ref}")
        items[ref] = dict(value=value,mpn=mpn,footprint=new[ref][2],pins=nets)
    report = dict(kicad=subprocess.check_output([cli,"--version"],text=True).strip(),
                  fitted_erc=0,trial_erc=0,existing_netlisted_pins_preserved=len(old_pins),
                  new_pins=len(new_terminals),parts=items)
    args.report.write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
