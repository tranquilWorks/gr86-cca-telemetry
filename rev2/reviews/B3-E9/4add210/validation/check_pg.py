"""Check ONLY the isolated direct-ground labelling change against E9 at 4add210.

Usage: python3 check_pg.py before.xml after.xml test.d356 ipc.json
The XML files are KiCad schematic exports. The D-356 and IPC comparison
must come from the new PCB and plots. Also run parity, ERC, DRC and CAM.
"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pins(path):
    result = {}
    for net in ET.parse(path).findall("./nets/net"):
        for node in net.findall("node"):
            key = (node.attrib["ref"], node.attrib["pin"])
            require(key not in result, f"Duplicate pin {key} in {path}")
            result[key] = net.attrib["name"]
    return result


def check(before, after, electrical, cam):
    require(hashlib.sha256(before.read_bytes()).hexdigest() ==
            "5f9d1229e7043b50fc47aec40f2791628aeda207d858834ca8e2e7808988fdea",
            "Use checks/native.xml from commit 4add210, extracted with git show")
    old, new = pins(before), pins(after)
    pg = ("U153", "7")
    require(old.get(pg) == "unconnected-(U153-PG-Pad7)", "Unexpected baseline")
    changed = {k: (old.get(k), new.get(k)) for k in old.keys() | new.keys()
               if old.get(k) != new.get(k)}
    require(set(changed) == {pg}, f"Expected only U153.7 to change, saw {changed}")
    expected = {pg: "GND", ("U153", "5"): "GND", ("U153", "11"): "GND",
                ("U153", "8"): "+3V3", ("U152", "7"): "3V3_ENABLE"}
    records = electrical.read_text(encoding="ascii").splitlines()
    require(records and records[-1].rstrip() == "999", "Incomplete IPC-D-356")
    for key, name in expected.items():
        require(new.get(key) == name, f"Unexpected schematic net for {key}")
        ref, pad = key
        hits = [row[3:20].strip() for row in records
                if row.startswith("327") and row[20:26].strip() == ref
                and row[26:31].strip() == "-" + pad]
        require(hits == [name], f"Unexpected IPC labels for {key}: {hits}")
    report = json.loads(cam.read_text())
    require(report["test_sha256"] == hashlib.sha256(electrical.read_bytes()).hexdigest(),
            "The CAM report used a different IPC test file")
    require((report["nets"], report["plated_barrels"]) == (278, 860),
            "Investigate net or barrel count change against the isolated PG experiment")
    for key, clear in (("unmatched", []), ("shorts", []), ("opens", {}),
                       ("unprobed_conductive_groups", 0), ("unprobed_islands", [])):
        require(report[key] == clear, f"Investigate CAM result for {key}")
    print(f"PASS isolated PG delta across {len(new)} pins, labels and IPC report")
    print("Independent ERC disposition, parity, DRC and manufacturing checks still required.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("before", "after", "electrical", "cam"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    try:
        check(args.before, args.after, args.electrical, args.cam)
    except (KeyError, OSError, ValueError, ET.ParseError) as err:
        raise SystemExit(f"HOLD {err}") from err
