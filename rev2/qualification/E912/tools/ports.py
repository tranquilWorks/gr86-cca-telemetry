"""Electrical interface contract for the harness builder and bare-board test review.

Pin numbers name contacts. They are never left-to-right wire positions. The
contract is independent of export order, schematic reference sorting and CPL.
Compare it to the schematic, physical contact map and test artwork. Also check
the plug key, actual crimp and continuity on an isolated harness before use.
"""
from collections import Counter, defaultdict
from decimal import Decimal as D
import re
import xml.etree.ElementTree as ET

from results import HOME, read, require, table

FUNCTIONS = {
    "F1": "GND GND RAW_12V VEH_IGN_SENSE CANL CANH - - - - - -",
    "J201": "+3V3 ESP_EN GND UART0_RX UART0_TX ESP_GPIO0",
    "J202": "ESP_EN GND",
    "J203": "ESP_GPIO0 GND",
    "J401": "GPS_EXT_ANT GND",
    "J701": "OIL_5V GND OIL_SIG -",
    "J702": "OIL_5V GND AUX1_SIGNAL_RAW -",
    "J703": "OIL_5V GND AUX2_SIGNAL_RAW -",
    "J704": "OIL_5V GND AUX3_SIGNAL_RAW -",
    "J705": "DISPLAY_VIN_PROTECTED GND RS485_A RS485_B - -",
    "J706": "- GND RAW_ETHANOL_FREQUENCY_INPUT - CAN2_H CAN2_L - -",
    "J801": "SD_DAT2 SD_DAT3 SD_CMD SD_3V3 SD_CLK GND SD_DAT0 SD_DAT1 SD_CD_N GND GND",
    "J1201": ("GND USB_HOST_VBUS USB_CC1 USB_DP USB_DM - USB_HOST_VBUS GND "
              "GND USB_HOST_VBUS USB_CC2 USB_DP USB_DM - USB_HOST_VBUS GND GND"),
}
USB = [f"{r}{p}" for r in "AB" for p in (1, 4, 5, 6, 7, 8, 9, 12)] + ["S1"]
EXTRA = {("J1201", "S1"): 4, ("J401", "2"): 2, ("J801", "11"): 4}
THROUGH = {"F1", "J202", "J203"} | {f"J70{i}" for i in range(1, 7)}
PURPOSE = {
    "F1": ["Return 1", "Return 2", "Fused upstream feed", "Ignition sense only",
           "CAN1 L, listen only", "CAN1 H, listen only"],
    "J201": ["VTREF sense only", "Reset, pull low", "Probe return", "From probe TX at 3V3",
             "To probe RX at 3V3", "Boot, pull low"],
    "J202": ["Temporary reset strap", "Strap return"],
    "J203": ["Temporary boot strap", "Strap return"],
    "J401": ["Fitted socket, leave antenna off", "Shield"],
    "J705": ["BOX DC +, red 20 AWG", "BOX DC return, black 20 AWG",
             "BOX RS485 A, white 22 AWG", "BOX RS485 B, blue 22 AWG"],
    "J706": ["", "Return", "Flex frequency signal", "", "CAN2 H", "CAN2 L"],
}
for r in ("J701", "J702", "J703", "J704"):
    PURPOSE[r] = ["Shared excitation output", "Transducer return", "Signal input"]


def contract():
    expected = {}
    for ref, spec in FUNCTIONS.items():
        nets = spec.split()
        names = USB if ref == "J1201" else [str(k+1) for k in range(len(nets))]
        for pad, net in zip(names, nets, strict=True):
            if net == "-":
                sbu = {"A8": "SBU1-", "B8": "SBU2-"}.get(pad, "") if ref == "J1201" else ""
                net = f"unconnected-({ref}-{sbu}Pad{pad})"
            expected[ref, pad] = net
    require(len(expected) == 82 and len(set(expected.values())) > 30, "interface pin count")
    return expected


def schematic():
    result = {}
    for net in ET.parse(HOME/"checks/native.xml").findall("nets/net"):
        nodes = net.findall("node")
        for node in nodes:
            r, k = node.get("ref"), node.get("pin")
            if r != "F1" and not r.startswith("J"):
                continue
            key = r, k
            require(key not in result, ("ambiguous pin", key))
            result[key] = net.get("name")
            if result[key].startswith("unconnected-"):
                require(len(nodes) == 1, ("connected spare", key))
    return result


def test_points(lines):
    found = defaultdict(list)
    require(lines[:2] == ["P  CODE 00", "P  UNITS CUST 0"], "D356 scale")
    for line in lines:
        if line[:3] not in {"317", "327"} or line[20:26].strip() not in FUNCTIONS:
            continue
        r, k = line[20:26].strip(), line[27:31].strip()
        key = r, k
        require(line[26] == "-" and k, ("D356 pin", key))
        match = re.fullmatch(r"X([+-]\d{6})Y([+-]\d{6})", line[41:57])
        require(match, ("D356 position", key))
        x, y = (D(t)*D(".00254") for t in match.groups())
        found[key].append((x, -y, line[3:17].strip(), line[38:41], line[:3]))
    return found


def audit(expected, logical, pads, ipc):
    require(logical == expected, "electrical interface map")
    actual = [t for t in pads if t["ref"] in FUNCTIONS]
    count = Counter((p["ref"], p["pad"]) for p in actual)
    multiplicity = {k: EXTRA.get(k, 1) for k in expected}
    require(count == multiplicity and sum(count.values()) == 89, "pad multiplicity")
    require({k: len(v) for k, v in ipc.items()} == multiplicity, "test point count")
    rows = []
    for p in actual:
        r, k = key = p["ref"], p["pad"]
        net = expected[key]
        face = "Bottom" if r in ("J401", "J1201") else "Top"
        require(p["net"] == net and p["side"] == face, "physical interface map")
        through = r in THROUGH or key == ("J1201", "S1")
        layer = "A00" if through else ("A06" if face == "Bottom" else "A01")
        xy = D(p["x_mm"]), D(p["y_mm"])
        matched = [(x, y) for x, y, n, l, c in ipc[key]
                   if (n, l, c) == (net.upper()[-14:], layer, "317" if through else "327")
                   and max(abs(x-xy[0]), abs(y-xy[1])) <= D(".00127")]
        require(len(matched) == 1, ("factory test contact", key))
        unused = net.startswith("unconnected-")
        if unused:
            purpose = "Spare, isolate" if r == "J1201" else "No wire, isolate"
        elif r in PURPOSE:
            purpose = PURPOSE[r][int(k)-1]
        elif r == "J801":
            purpose = "Socket, check detect and unpowered isolation"
        else:
            purpose = ("Check all four shell bonds" if k == "S1" else
                       "Host VBUS sense only" if net == "USB_HOST_VBUS" else "Check both plug orientations")
        require(purpose, key)
        rows.append(dict(reference=r, contact=k, net="NC" if unused else net,
                         face=face, x_mm=xy[0], y_down_mm=xy[1], ipc_x_mm=matched[0][0],
                         ipc_y_down_mm=matched[0][1], test_plane=layer, check=purpose, result="BLOCKED"))
    # Four common power/ground tails are shared by the two plug orientations.
    # They remain distinct contact names in KiCad and D356.
    groups = defaultdict(list)
    for t in rows:
        groups[t["reference"], t["x_mm"], t["y_down_mm"]].append(t)
    pairs = {("A1", "B12"), ("A4", "B9"), ("A9", "B4"), ("A12", "B1")}
    actual = set()
    for (r, x, y), members in groups.items():
        names = tuple(sorted(t["contact"] for t in members))
        if len(names) > 1:
            require(r == "J1201" and len({t["net"] for t in members}) == 1, "unapproved common land")
            actual.add(names)
        for t in members:
            t["common_land"] = " ".join(names) if len(names) > 1 else ""
    require(actual == pairs and len(groups) == 85, "USB common lands")
    return rows


def main():
    expected = contract()
    logical = schematic()
    pads = read(HOME/"checks/pin-map.csv")
    ipc = test_points((HOME/"checks/test.d356").read_text().splitlines())
    rows = audit(expected, logical, pads, ipc)
    for variant in ("assembly", "assembly/fallback"):
        first = {p["reference"]: p for p in read(HOME/variant/"contact-landmarks.csv")}
        require("J201" not in first, "bare fixture")
        for r in FUNCTIONS.keys() - {"J201"}:
            k = "A1" if r == "J1201" else "1"
            m = first[r]
            a, = [p for p in rows if (p["reference"], p["contact"]) == (r, k)]
            require((m["contact"], m["contact_net"], m["side"]) == (k, expected[r, k], a["face"]) and
                    (D(m["contact_x_mm"]), -D(m["contact_y_mm"])) == (a["x_mm"], a["y_down_mm"]), r)
    # Mutate independent representations, including NC cavities, both CAN
    # pairs, the BOX pair, the programming cable and a lost shell bond.
    bad = []
    for r, a, b in [("F1","3","4"), ("F1","5","6"), ("F1","2","7"), ("J201","4","5"),
                    ("J701","1","3"), ("J705","3","4"), ("J705","1","5"), ("J706","5","6"),
                    ("J1201","A6","A7"), ("J1201","B5","A5"), ("J801","4","6")]:
        altered = logical.copy()
        altered[r,a], altered[r,b] = logical[r,b], logical[r,a]
        bad.append(("electrical interface map", altered, pads, ipc))
    bad.append(("physical interface map", logical,
                [dict(t, side="Top") if t["ref"] == "J1201" else t for t in pads], ipc))
    key = ("J1201", "S1")
    bad.append(("test point count", logical, pads, {**ipc, key: ipc[key][1:]}))
    for label, sch, pcb, test in bad:
        try:
            audit(expected, sch, pcb, test)
        except ValueError as ex:
            require(str(ex) == label, ex)
        else:
            raise ValueError("missed " + label)
    table("checks/interfaces-HOLD.csv", rows)
    print("PASS", len(FUNCTIONS), "ports,", len(expected), "pins,", len(rows),
          "pad records on 85 sites and", len(bad), "injected defects")


if __name__ == "__main__":
    main()
