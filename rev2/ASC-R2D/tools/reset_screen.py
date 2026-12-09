"""Native feedback identity and reset qualification with ngspice."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parent/"system_models"))
import downstream

def trim(xml):
    parts = {p.get("ref"): p for p in xml.findall("components/comp")}
    wires = {(p.get("ref"),p.get("pin")):n.get("name") for n in xml.findall("nets/net") for p in n.findall("node")}
    r = parts["R180"]
    if wires["R180","2"] != "GND" or wires["R156","2"] != wires["R180","1"]:
        raise ValueError("R180 does not complete the feedback lower leg")
    for ref,mpn in {"U202":"TPS3808EG33DBVRQ1","U151":"LM63625DQPWPRQ1","R155":"PTFR0603B11K8N9","R156":"RNCF0603TKY4K99","C201":"MCAST32MSB7226KPNA01","C204":"MCAST32MSB7226KPNA01"}.items():
        if parts[ref].findtext("fields/field[@name='MPN']")!=mpn:raise ValueError(f"Unsupported {ref} MPN")
    model = {("CRCW06030000Z0EA","0R"):0.05,("RT0603BRD0760R4L","60.4R"):60.4}
    return model[(r.findtext("fields/field[@name='MPN']"),r.findtext("value").split()[0])]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("schematic",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",action="store_true")
    a=p.parse_args()
    a.work.mkdir(parents=True,exist_ok=False)
    xml=a.work/"native.xml"
    subprocess.run([os.getenv("KICAD_CLI","kicad-cli"),"sch","export","netlist","--format","kicadxml","-o",xml,a.schematic],check=True)
    resistance=trim(ET.parse(xml))
    rows=downstream.run(a.work,os.getenv("NGSPICE","ngspice"),focus=a.baseline,trim_ohm=resistance)
    a.output.write_text(json.dumps(rows,indent=2,sort_keys=True)+"\n")
    if a.baseline:
        return int(len(rows)!=1 or all(r["rail_window_and_restart"] for r in rows.values()))
    return int(len(rows)!=72 or not all(r["rail_window_and_restart"] for r in rows.values()))

if __name__=="__main__":raise SystemExit(main())
