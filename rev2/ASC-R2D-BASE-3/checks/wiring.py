"""Check the visible wire paths in the BASE-3 schematic, independently of ERC.

Wire endpoints establish continuity. A name shared by two labels never does.
KiCad's netlist remains the electrical authority. This additional drawing check
targets these single-unit, unmirrored symbols and split wire segments.
"""
from collections import defaultdict
from decimal import Decimal
import re
import xml.etree.ElementTree as ET

SUPPLIES = {"GND", "+3V3", "+5V", "GPS_3V3", "5V_ANALOG"}


def read_sheet(path):
    stack = [[]]
    for t in re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^()"\s]+', path.read_text(encoding="utf-8")):
        if t == "(":
            stack.append([])
        elif t == ")":
            chunk = stack.pop()
            stack[-1].append(chunk)
        else:
            stack[-1].append(t[1:-1] if t.startswith('"') else t)
    if len(stack) != 1 or len(stack[0]) != 1:
        raise ValueError(f"Invalid schematic {path}")
    return stack[0][0]


def children(node, name):
    return [c for c in node if isinstance(c, list) and c[0] == name]


def first(node, name):
    [child] = children(node, name)
    return child


def coords(at):
    return Decimal(at[1]), Decimal(at[2])


def wires(sheet):
    parent = {}

    def group(p):
        while p != parent.setdefault(p, p):
            p = parent[p]
        return p

    for wire in children(sheet, "wire"):
        a, b = children(first(wire, "pts"), "xy")
        parent[group(coords(a))] = group(coords(b))
    return group


def check(cad, xml):
    assignment = {(pin.get("ref"), pin.get("pin")): net.get("name")
                  for net in ET.parse(xml).findall("nets/net") for pin in net.findall("node")}
    counted, connected, trunk, seen = 0, 0, 0, set()
    for path in sorted(cad.glob("*.kicad_sch")):
        sheet = read_sheet(path)
        group = wires(sheet)
        ports = defaultdict(list)
        for child in children(sheet, "sheet"):
            for pin in children(child, "pin"):
                ports[pin[1]].append(coords(first(pin, "at")))
        for net, pins in ports.items():
            if len(pins) < 2 or len({group(p) for p in pins}) != 1:
                raise ValueError(f"Missing wire between sheet pins on {net}")
        trunk += len(ports)

        lib = {sym[1]: sym for sym in children(first(sheet, "lib_symbols"), "symbol")}
        endpoints = defaultdict(list)
        for sym in children(sheet, "symbol"):
            ref = next(f[2] for f in children(sym, "property") if f[1] == "Reference")
            if ref.startswith("#"):
                continue
            pos = first(sym, "at")
            x, y = coords(pos)
            if children(sym, "mirror") or (len(pos) > 3 and Decimal(pos[3])):
                raise ValueError(f"Review transformed symbol {ref} for drawing check")
            for unit in children(lib[first(sym, "lib_id")[1]], "symbol"):
                for pin in children(unit, "pin"):
                    number = first(pin, "number")[1]
                    key = (ref, number)
                    dx, dy = coords(first(pin, "at"))
                    endpoints[assignment[key]].append((x+dx, y-dy))
                    seen.add(key)
        for net, pins in endpoints.items():
            if net in SUPPLIES or len(pins) < 2:
                continue
            counted += 1
            connected += len(pins)
            if len({group(p) for p in pins}) != 1:
                raise ValueError(f"{path.name} relies on a label jump for {net}")
    if seen != set(assignment) or trunk < 51 or not counted:
        raise ValueError(f"Incomplete sheet or pin coverage ({trunk} parent nets, {len(seen)} pins)")
    print(f"  {trunk} parent nets wired between sheet pins")
    print(f"  {counted} local non-supply groups ({connected} pins) continuous without labels")
