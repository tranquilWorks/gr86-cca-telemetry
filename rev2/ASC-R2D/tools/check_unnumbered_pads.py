"""Recompute the physical-pad crosscheck from the original board and sealed audit netlist."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import pcbnew as pcb
from check_physical_pads import audit


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audit",type=Path);p.add_argument("board",type=Path);a=p.parse_args()
    lineage=json.loads((a.audit/"submitted/lineage.json").read_text())
    if hashlib.sha256(a.board.read_bytes()).hexdigest()!=lineage["original_sha256"]:
        raise ValueError("Original board digest differs from the sealed lineage")
    native=a.audit/"runtime/native"
    computed=audit(pcb.LoadBoard(str(a.board)),ET.parse(native/"netlist.xml"))
    official=json.loads((native/"result.json").read_text())["netlist_crosscheck"]
    if official.get("status")!="PASS" or any(official["physical_pads"].get(k)!=v for k,v in computed.items()):
        raise ValueError("Sealed native result and independent physical-pad audit disagree")
    print(json.dumps(computed,indent=2,sort_keys=True))


if __name__=="__main__":main()

