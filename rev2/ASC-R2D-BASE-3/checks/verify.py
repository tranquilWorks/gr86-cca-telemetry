#!/usr/bin/env python3
"""Check the redrawn BASE-3 CAD against its frozen control with one KiCad CLI.

Run from any directory with Python 3.8+ and kicad-cli on PATH. In a sparse
checkout, pass --control /path/to/control-KiCad.zip. Exit 0 means parity and
clean checks, 1 means discrepancies, and 2 means verification could not run.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import wiring

PROJECT = Path(__file__).resolve().parents[1]
CONTROL = (PROJECT.parent / "reviews" / "ASC-R2D-U121-E4-native" /
           "base-logger" / "base-3-follow-up" / "control-KiCad.zip")
# Published in base-3-follow-up/SHA256SUMS. Authenticate before extraction.
CONTROL_SHA256 = "f6291daeccd0f142886f6661d9e4dd68271235b759b793f85d3449c1c2848afd"
STEM = "GR86_Rev1.kicad_"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native_ids(cad, refs):
    """XML has symbol UUIDs, but omits sheet file and instance pin UUIDs."""
    sheets, pins = Counter(), Counter()
    uuid = r'\(uuid\s+"?([0-9a-f-]{36})'
    for path in sorted(cad.glob("*.kicad_sch")):
        text = path.read_text(encoding="utf-8")
        sheets[path.name, re.search(uuid, text)[1]] += 1
        # Only placed component instances. Ignore new graphical power symbols.
        for symbol in re.split(r'\(symbol\s+\(lib_id\s+', text)[1:]:
            ref = refs.get(re.search(uuid, symbol)[1])
            if ref is not None:
                # A few original symbols have no explicit pin UUID records.
                for number, uid in re.findall(r'\(pin\s+"([^"]+)"\s+' + uuid, symbol):
                    pins[ref, number, uid] += 1
    return sheets, pins


def snapshot(cad):
    xml = cad.parent / (cad.name + ".xml")
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", xml, cad / (STEM + "sch")], cwd=cad, check=True)
    root = ET.parse(xml).getroot()
    sheets, parts, fields, properties, units = (Counter() for _ in range(5))
    refs = {}
    for sheet in root.findall("design/sheet"):
        sheets[sheet.get("name"), sheet.get("tstamps"),
               sheet.findtext("title_block/source")] += 1

    for comp in root.findall("components/comp"):
        ref = comp.attrib["ref"]
        uid = comp.findtext("tstamps")
        if not uid or uid in refs or ref in refs.values():
            raise ValueError(f"Missing or duplicate component identity at {ref}")
        refs[uid] = ref
        path = comp.find("sheetpath").attrib
        parts[ref, uid, path["names"], path["tstamps"], comp.findtext("value"),
              comp.findtext("footprint"), comp.findtext("datasheet"),
              comp.findtext("description")] += 1
        for field in comp.findall("fields/field"):
            fields[ref, field.attrib["name"], field.text] += 1
        for prop in comp.findall("property"):
            name = prop.attrib["name"]
            # Symbol-library search metadata changes with the redrawn bodies.
            # All instance fields, BOM exclusions and DNP flags remain checked.
            if name not in ("ki_keywords", "ki_fp_filters"):
                properties[ref, name, prop.get("value")] += 1
        for unit in comp.findall("units/unit"):
            for pin in unit.findall("pins/pin"):
                units[ref, unit.get("name"), pin.attrib["num"]] += 1

    nets, nodes = Counter(), Counter()
    for net in root.findall("nets/net"):
        name = net.attrib["name"]
        nets[name, net.get("class")] += 1
        for node in net.findall("node"):
            nodes[node.attrib["ref"], node.attrib["pin"], node.get("pinfunction"),
                  node.attrib["pintype"], name] += 1
    sheet_ids, pin_ids = native_ids(cad, refs)
    if not (sheets and parts and fields and nets and nodes and pin_ids):
        raise ValueError(f"Incomplete netlist or missing identifiers in {cad.name}")
    return {
        "sheets": sheets, "sheet file UUIDs": sheet_ids,
        "components, UUIDs, values and footprints": parts,
        "fields": fields, "properties and population flags": properties,
        "unit pins": units, "stored pin UUIDs": pin_ids,
        "nets and classes": nets, "pin functions, types and connections": nodes,
    }


def compare(control, current):
    ok = True
    for label, expected in control.items():
        actual = current[label]
        if expected == actual:
            print(f"  {label}: {sum(actual.values())} matched")
            continue
        ok = False
        print(f"  MISMATCH {label}")
        for sign, rows in (("-", expected - actual), ("+", actual - expected)):
            for row in rows.elements():
                print(f"    {sign} {row!r}")
    for flag in ("exclude_from_bom", "dnp"):
        rows = current["properties and population flags"]
        print(f"  {flag}: {sum(n for (_, key, _), n in rows.items() if key == flag)}")
    return ok


def rules(cad, ext):
    """Run on the isolated copy. Report every returned finding, including exclusions."""
    pcb = ext == "pcb"
    args = ["pcb", "drc", "--schematic-parity", "--all-track-errors"] if pcb else ["sch", "erc"]
    report = cad.parent / (ext + ".json")
    run = subprocess.run(["kicad-cli", *args, "--severity-all", "--exit-code-violations",
                          "--format", "json", "-o", report, cad / (STEM + ext)], cwd=cad)
    if run.returncode not in (0, 5):
        run.check_returncode()
    data = json.loads(report.read_text(encoding="utf-8"))
    if "included_severities" in data:
        print("  Severities:", ", ".join(data["included_severities"]))
    if data.get("ignored_checks"):
        print("  Inactive in project or KiCad defaults:",
              ", ".join(row["key"] for row in data["ignored_checks"]))
    if pcb:
        groups = [(key, data[key]) for key in
                  ("violations", "unconnected_items", "schematic_parity")]
    else:
        groups = [(s["path"], s["violations"]) for s in data["sheets"]]
    count = 0
    for label, findings in groups:
        for finding in findings:
            print(f"  {label} {json.dumps(finding, ensure_ascii=False)}")
            count += 1
    print(f"  {args[1].upper()} findings: {count}")
    return run.returncode == 0 and count == 0


def verify(control, temp):
    print("Control:", control, flush=True)
    if digest(control) != CONTROL_SHA256:
        raise ValueError("Control ZIP does not match the published BASE-3 follow-up SHA-256")
    subprocess.run(["kicad-cli", "version"], check=True)
    old = temp / "control"
    with zipfile.ZipFile(control) as archive:
        archive.extractall(old)
    new = shutil.copytree(PROJECT / "cad", temp / "current")
    ok = True
    # Comparing the rules also guards against a pass obtained by changing severities.
    configs = []
    for cad in (old, new):
        config = json.loads((cad / (STEM + "pro")).read_text(encoding="utf-8"))
        config["schematic"].pop("page_layout_descr_file", None)
        configs.append(config)
    if configs[0] != configs[1]:
        ok = False
        print("  MISMATCH project settings beyond schematic drawing frame")
    for ext in ("pcb", "dru"):
        filename = STEM + ext
        expected, actual = digest(old / filename), digest(new / filename)
        print(f"{filename} SHA-256: {actual}")
        if actual != expected:
            ok = False
            print(f"  MISMATCH expected {expected}")
    print("Comparing native XML netlists and identifiers", flush=True)
    parity = compare(snapshot(old), snapshot(new))
    print("Checking drawn wires without joining labels")
    wiring.check(new, temp / "current.xml")
    print("Checking schematic", flush=True)
    erc = rules(new, "sch")
    print("Checking board including schematic parity", flush=True)
    drc = rules(new, "pcb")
    return ok and parity and erc and drc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", type=Path, default=CONTROL,
                        help=f"frozen control archive (default: {CONTROL})")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="base3-verify-") as work:
            passed = verify(args.control.resolve(), Path(work))
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile,
            subprocess.CalledProcessError) as error:
        print("Verification could not complete:", error, file=sys.stderr)
        return 2
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
