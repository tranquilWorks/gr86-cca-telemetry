"""Compare each physical copper pad with the native electrical XML (KiCad 10)."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pcbnew as pcb


MECHANICAL_ONLY = {"MH901", "MH902", "MH903", "MH904", "MH1401", "MH1402"}


def audit(board, xml):
    expected = {}
    footprints = {}
    for component in xml.findall("components/comp"):
        ref = component.attrib["ref"]
        if ref in footprints:
            raise ValueError(f"Repeated schematic reference {ref}")
        footprints[ref] = component.findtext("footprint")
    for net in xml.findall("nets/net"):
        for node in net.findall("node"):
            key = (node.attrib["ref"], node.attrib["pin"])
            if key in expected:
                raise ValueError(f"Repeated schematic terminal {key}")
            expected[key] = net.attrib["name"]
    refs = set()
    physical = Counter()
    blanks = {}
    for footprint in board.GetFootprints():
        ref = footprint.GetReference()
        if ref in refs:
            raise ValueError(f"Repeated PCB reference {ref}")
        refs.add(ref)
        mounting = ref in MECHANICAL_ONLY
        package = "RevB:MountingHole_4.4mm_Outboard" if mounting else footprints.get(ref)
        if package != footprint.GetFPIDAsString():
            raise ValueError(f"{ref} footprint identity differs")
        for pad in footprint.Pads():
            number = pad.GetNumber()
            if number:
                key = (ref, number)
                if expected.get(key) != pad.GetNetname() or not pad.IsOnCopperLayer():
                    raise ValueError(f"{ref}.{number} expected {expected.get(key)}, found {pad.GetNetname()}")
                physical[key] += 1
                continue
            if pad.GetNetname() or board.GetConnectivity().GetConnectedTracks(pad):
                raise ValueError(f"{ref} has a connected unnumbered pad")
            if pad.GetAttribute() == pcb.PAD_ATTRIB_NPTH:
                drill = pad.GetDrillSize()
                if min(drill.x, drill.y) <= 0 or not pad.IsNPTHWithNoCopper():
                    raise ValueError(f"{ref} has copper or a missing drill on an unnumbered mounting hole")
                kind = "mounting_hole"
            elif not pad.IsOnCopperLayer():
                kind = "aperture"
            else:
                raise ValueError(f"{ref} has an unnumbered copper land")
            blanks.setdefault(ref, Counter())[kind] += 1
    if refs != set(footprints) | MECHANICAL_ONLY or set(physical) != set(expected):
        raise ValueError("Component or terminal coverage differs")
    contract_path = Path(__file__).resolve().parents[1] / "verification/criteria/native-contract.json"
    repeats = {f"{ref}.{pin}": n for (ref,pin),n in physical.items() if n>1}
    if repeats != json.loads(contract_path.read_text())["repeated_pad_counts"]:
        raise ValueError("Repeated electrical pad count differs from the reviewed native design")
    return dict(xml_components=len(footprints), electrical_terminals=len(expected),
                physical_numbered_pads=physical.total(), board_only=sorted(MECHANICAL_ONLY),
                blank_features=blanks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    xml = ET.parse(args.xml)
    board = pcb.LoadBoard(str(args.board))
    report = audit(board, xml)
    report["board_sha256"] = hashlib.sha256(args.board.read_bytes()).hexdigest()
    report["xml_sha256"] = hashlib.sha256(args.xml.read_bytes()).hexdigest()
    if args.controls:
        results = {}
        for name, ref, number in (("copper_ring", "F1", ""), ("swapped_net", "C1003", "1"),
                                  ("one_repeated_pad", "U1401", "7")):
            mutant = pcb.LoadBoard(str(args.board))
            pads = [p for p in mutant.FindFootprintByReference(ref).Pads() if p.GetNumber() == number]
            if name == "copper_ring":
                if pads[0].GetDrillSize().x != pcb.FromMM(3):
                    raise ValueError("Mutation requires the 3 mm F1 mounting hole")
                pads[0].SetSize(pcb.VECTOR2I(pcb.FromMM(3.4), pcb.FromMM(3.4)))
            else:
                if name == "one_repeated_pad" and len(pads) < 2:
                    raise ValueError("Repeated pad control no longer exercises a repeated number")
                pads[0].SetNet(mutant.FindNet("GND"))
            try:
                audit(mutant, xml)
            except ValueError as error:
                if ref not in str(error):
                    raise
                results[name] = str(error)
            else:
                raise ValueError(f"Undetected mutation {name}")
        report["rejected_controls"] = results
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
