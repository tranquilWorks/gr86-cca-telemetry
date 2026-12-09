"""Evaluate TPS26600 display thresholds at IN relative to RTN using the native divider."""
from itertools import product
from accessory_feed import NEW_COPPER_R, PASS_R_HOT, current as load_current


# TI SLVSDG2G section 7.5, -40 .. +125 C. Both comparator input currents
# are independently bounded at +/-100 nA in the applicable voltage range.
THRESHOLDS = {
    "uv_rise": (1.175, 1.190, 1.225), "uv_fall": (1.080, 1.100, 1.125),
    "ov_rise": (1.170, 1.190, 1.225), "ov_fall": (1.085, 1.100, 1.125),
}
DIVIDER = (
    ("R1101", 130000, "RT0805BRD07130KL", "DISPLAY_LIMITED", "DISPLAY_UV"),
    ("R1102", 14700, "RT0603BRD0714K7L", "DISPLAY_UV", "DISPLAY_OV"),
    ("R1103", 10000, "TNPW060310K0BEEA", "DISPLAY_OV", "DISPLAY_EFUSE_RTN"),
)


def input_voltage(edge, comparator, high, mid, low, iuv, iov):
    # KCL at UVLO and OVP. Positive comparator current flows into the IC.
    if edge.startswith("uv"):
        uv = comparator
        ov = (uv - mid * iov) * low / (mid + low)
    else:
        ov = comparator
        uv = ov + mid * (ov / low + iov)
    return uv + high * ((uv - ov) / mid + iuv)


def thresholds(ohms):
    readings = {}
    for edge, (low, typical, high) in THRESHOLDS.items():
        nominal = input_voltage(edge, typical, *ohms, 0, 0)
        readings[edge] = {"nominal_V": nominal}
        for label, delta_t in (("initial_25C", 0), ("minus40_to_125C", 100)):
            # Each resistor may have opposing TCR sign. The 100 K envelope from
            # 25 C also covers unequal device temperatures within the stated range.
            drift = 25e-6 * delta_t
            limits = [(r * .999 * (1 - drift), r * 1.001 * (1 + drift)) for r in ohms]
            corners = [input_voltage(edge, *corner) for corner in product(
                (low, high), *limits, (-100e-9, 100e-9), (-100e-9, 100e-9))]
            readings[edge][label] = {"min_V": min(corners), "max_V": max(corners), "cases": len(corners)}

    return readings


def evaluate(netlist, power):
    components = {c.get("ref"): c for c in netlist.findall("components/comp")}
    wires = {(n.get("ref"), n.get("pin")): net.get("name")
             for net in netlist.findall("nets/net") for n in net.findall("node")}
    for ref, ohms, mpn, upstream, downstream in DIVIDER:
        part = components[ref]
        if (part.findtext("value") != f"{ohms / 1000:g}k /0.1%"
                or part.findtext("fields/field[@name='MPN']") != mpn
                or (wires[ref, "1"], wires[ref, "2"]) != (upstream, downstream)):
            raise ValueError(f"Display divider model and {ref} component or pins disagree")
    if (components["U1101"].findtext("value") != "TPS26600PWPR"
            or [wires["U1101", pin] for pin in ("1", "3", "5", "8")] !=
            ["DISPLAY_LIMITED", "DISPLAY_UV", "DISPLAY_OV", "DISPLAY_EFUSE_RTN"]):
        raise ValueError("Display thresholds require the modeled TPS26600 pin connections")

    ohms = [row[1] for row in DIVIDER]
    readings = thresholds(ohms)

    main_low, main_high = power["normal_vehicle_input_V"]
    path = power["display_branch"]["path_series_resistance_model_ohm"] + PASS_R_HOT + NEW_COPPER_R
    # The supplied path model includes 0.25 ohm *after* IN, inside U1101.
    # Conservatively allocate the complete remainder to the input fuse/traces.
    before_in = path - .25
    watts = power["display_max_regulated_W"] / power["display_conversion_efficiency_assumption"]
    if before_in < 0:
        raise ValueError("Display path assumptions disagree with the native divider model")
    current = load_current(watts, main_low, path)
    loaded_input = main_low - current * before_in
    temp = "minus40_to_125C"
    margins = {
        "startup_at_loaded_low_MAIN_V": loaded_input - readings["uv_rise"][temp]["max_V"],
        "remain_on_at_loaded_low_MAIN_V": loaded_input - readings["uv_fall"][temp]["max_V"],
        "recover_from_OV_at_high_MAIN_V": readings["ov_fall"][temp]["min_V"] - main_high,
        "avoid_OV_at_high_MAIN_V": readings["ov_rise"][temp]["min_V"] - main_high,
    }
    if min(margins.values()) <= 0:
        raise ValueError(f"Display divider loses the modeled normal MAIN window: {margins}")
    for ref in ("F101", "F1101"):
        if components[ref].findtext("fields/field[@name='MPN']") != "0885001.DR":
            raise ValueError(f"Re-evaluate {ref} continuous loading for the selected fuse")
    # Littelfuse 885, p. 2. Multiply the 25 C continuous allocation by the
    # manufacturer's additional temperature factor at the measured fuse ambient.
    room_limit = .75
    core_current = load_current(power["core_continuous_W"] / power["core_conversion_efficiency_assumption"],
                                power["protected_bus_calculation_V"],
                                power["core_branch"]["local_series_resistance_model_ohm"])
    fuse_loads = {}
    for ref, load in (("F101", core_current), ("F1101", current)):
        fuse_loads[ref] = {"modeled_continuous_A": load, "25C_allocation_A": room_limit,
                           "25C_headroom_A": room_limit - load,
                           "minimum_temperature_rerating_factor": load / room_limit}
    return {"reference": "U1101 IN relative to U1101 RTN",
            "fuse_loading": fuse_loads, "edges": readings, "display_load_A": current, "modeled_pre_IN_ohms": before_in,
            "modeled_low_input_V": loaded_input, "model_margins_V": margins,
            "resistor_tcr_ppm_per_K": 25, "comparator_leakage_bound_A": 100e-9,
            "exclusions": ["aging", "board leakage", "measured RTN-to-ground offset",
                           "actual harness and fuse drop", "dynamic transients and thermal gradients beyond bounds"]}
