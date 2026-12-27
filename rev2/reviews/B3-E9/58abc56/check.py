"""Quick E922 protection change check. See PROTECTION.md for scope and limitations."""
import argparse
import csv
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

SENSE = {"INPUT_OV": "U101", "DISPLAY_CTRL_OV": "U1103"}
KEY = "V R L C lag_us width dt_us knee slope ll cc".split()


def need(condition, reason):
    if not condition:
        raise SystemExit(f"CHECK: {reason}")


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def read_design(root):
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "pins.xml"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", out, root / "cad/GR86_Rev1.kicad_sch"], check=True)
        xml = ET.parse(out)
    pins, parts, factory = {}, {}, {}
    for net in xml.findall("nets/net"):
        for n in net.findall("node"):
            pins[n.get("ref"), n.get("pin")] = (net.get("name"), n.get("pinfunction") or "")
    for comp in xml.findall("components/comp"):
        ref = comp.get("ref")
        fields = {x.get("name"): x.text for x in comp.findall("fields/field")}
        kind = fields.get("Assembly") or ""
        parts[ref] = (fields.get("MPN"), fields.get("LCSC"), kind,
                      comp.findtext("footprint"), comp.findtext("value"))
        if kind.startswith("FACTORY_"):
            factory[ref] = parts[ref][:2]
    bom, places = {}, set()
    for row in rows(root / "order/BOM.csv"):
        refs = [v.strip() for v in row["Designator"].split(",")]
        need(len(refs) == int(row["Quantity"]), f"BOM quantity {refs[0]}")
        for ref in refs:
            need(ref and ref not in bom, f"duplicate/empty BOM ref {ref}")
            bom[ref] = row["Manufacturer Part Number"], row["JLCPCB Part #"]
    for row in rows(root / "order/CPL.csv"):
        ref = row["Designator"]
        need(ref and ref not in places, f"duplicate/empty placement {ref}")
        places.add(ref)
    need(factory == bom and places == set(bom), f"{root}: mismatch between schematic, BOM and CPL")
    for net, ref in SENSE.items():
        need(pins[ref, "3"][0] == net and pins[ref, "4"][0] == "GND", f"{ref} OV/ground")
    print(f"{root}: {len(factory)} placements, {len(pins)} schematic pins")
    return parts, pins


def compare_design(control, candidate):
    a, old = control
    b, new = candidate
    extra = b.keys() - a.keys()
    need(len(extra) == 2, f"expected two additions, got {sorted(extra)}")
    for ref in a:
        need(a[ref] == b.get(ref), f"original part changed: {ref}")
    for pin in old.keys() | new.keys():
        if pin[0] not in extra:
            need(old.get(pin) == new.get(pin), f"original pin changed: {pin}")
    seen = set()
    for ref in sorted(extra):
        mpn, code, kind, *_ = b[ref]
        need(mpn and code and kind == "FACTORY_SMT", f"{ref} sourcing/fit")
        # Check symbol polarity. Actual package pad numbering still needs its datasheet.
        connections = [(net, fn.split("_")[0]) for (r, _), (net, fn) in new.items()
                       if r == ref and not net.startswith("unconnected-")]
        nets = [n for n, fn in connections if fn in ("K", "CATHODE") and n in SENSE]
        need(len(connections) == 2 and len(nets) == 1 and
             any(n == "GND" and fn in ("A", "ANODE") for n, fn in connections),
             f"{ref} check polarity or symbol labels: {connections}")
        seen.add(nets[0])
        print(f"{ref} {mpn} {code} cathode {nets[0]}, anode GND")
    need(seen == set(SENSE), "both OV inputs must be covered")


def pulses(root, name):
    data = {}
    for r in rows(root / "power" / name):
        key = tuple(float(r[k]) for k in KEY)
        peaks = tuple(float(r[k]) for k in ("u101", "u1103"))
        need(all(math.isfinite(v) for v in key + peaks) and min(peaks) > 0, f"bad row {key}")
        need(key not in data, f"duplicate pulse {key}")
        data[key] = peaks
    need(len(data) == 117, f"{name}: {len(data)} rows, expected 117")
    worst = tuple(max(v) for v in zip(*data.values()))
    print(f"{name} U101 / U1103 max {worst[0]:.4f} / {worst[1]:.4f} V")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path, help="unmodified E922 at 58abc56")
    p.add_argument("after", type=Path, nargs="?", help="updated E922 with regenerated outputs")
    args = p.parse_args()
    original = read_design(args.before)
    if args.after:
        compare_design(original, read_design(args.after))
    for name in ("surge.csv", "surge-high.csv"):
        before = pulses(args.before, name)
        if name == "surge-high.csv":
            need(sum(v[1] > 5 for v in before.values()) == 3 and
                 abs(max(v[1] for v in before.values()) - 5.31378882) < 1e-6,
                 "missing original adverse counterexample")
        if args.after:
            after = pulses(args.after, name)
            need(before.keys() == after.keys(), f"{name} pulse matrix changed")
            for i, ref in enumerate(SENSE.values()):
                need(any(after[k][i] != before[k][i] for k in before), f"{name}: unchanged {ref} response")
                worst = max(after, key=lambda k: after[k][i])
                need(after[worst][i] < 5, f"{name}: {ref} OV at/over 5 V for {worst}")
    print("Delta screen passed. Review device margins and harness separately." if args.after
          else "Baseline reproduced only. No new circuit tested.")


if __name__ == "__main__":
    main()
