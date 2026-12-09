"""Bind the ASC-only Hakone loom and ignition model to the ASC-R2C schematic."""
from itertools import product


INPUT = "VEH_IGN_SENSE"
MPN = "CRCW1206510KFKEA"


def pin_map(netlist):
    return {(p.get("ref"), p.get("pin")): n.get("name")
            for n in netlist.findall("nets/net") for p in n.findall("node")}


def check_candidate(candidate):
    after = pin_map(candidate)
    mid = after["R112", "2"]
    for net, pins in [(INPUT, {("F1", "4"), ("R112", "1"), ("R1128", "1")}),
                      (mid, {("R112", "2"), ("R113", "1")}),
                      ("DISPLAY_KEY_DIV", {("R1128", "2"), ("R1130", "1")}),
                      ("DISPLAY_CTRL_EN", {("R1130", "2"), ("R1124", "2"), ("U1103", "5")}),
                      ("INPUT_SHDN", {("R113", "2"), ("R105", "2"), ("U101", "5")})]:
        if {p for p, name in after.items() if name == net} != pins:
            raise ValueError(f"ASC ignition connectivity disagrees on {net}")
    if after["R105", "1"] != "GND" or after["F1", "3"] != "RAW_12V":
        raise ValueError("ASC-H2 battery or ignition pulldown disconnected")
    for ref in ("R105", "R112", "R113", "R1124", "R1128", "R1130"):
        p = candidate.find(f"components/comp[@ref='{ref}']")
        if p.findtext("fields/field[@name='MPN']") != MPN or p.findtext("value") != "510k":
            raise ValueError(f"Recheck ASC sense stress and thresholds for {ref}")


def corner_screen():
    # Vishay CRCW1206 F/K: 1%, 100 ppm/K. Independent errors at up to 100 K
    # from 25 C. LTC4367 specifies +/-15 nA at SHDN=10 V, VIN=60 V; extending
    # this current to other voltages is a sensitivity case, not a leakage guarantee.
    endpoints = (510e3 * .99 * .99, 510e3 * 1.01 * 1.01)
    report = {}
    for v in (0, 1, 5, 9, 10, 12, 15, 16, 35, 101, 150):
        points = []
        for a, b, pull, leak in product(endpoints, endpoints, endpoints, (-15e-9, 15e-9)):
            pin_v = (v - leak * (a + b)) * pull / (a + b + pull)
            points.append((pin_v, (v - pin_v) / (a + b)))
        report[str(v)] = dict(pin_min_V=min(p[0] for p in points), pin_max_V=max(p[0] for p in points),
                              ignition_max_A=max(p[1] for p in points))
    # The ADI internal diode can conduct for negative pulses (datasheet Note 3).
    # Assume the full absolute source voltage across the upper two resistors.
    peak = 220
    return dict(DC_and_positive_pulse=report, open_ignition_pin_abs_V=15e-9 * max(endpoints),
                negative_220V_upper_bound_A=peak / (2 * min(endpoints)),
                negative_220V_per_series_resistor_max_V=peak * max(endpoints) / sum(endpoints),
                assumptions="25 C nominal, 100 K resistor drift, assumed constant pin leakage. "
                            "Zero board leakage/coupling, ideal return. No wake timing or SD flush guarantee.")
