"""Bound the shared accessory loop at the Rev1 board's low normal input corner."""
import math


# STD25NF20 used in the established LTC4367 fixture. Upper hot sensitivity at the actual gate drive
# and D1111 forward drop need temperature and load measurement.
PASS_R_HOT = .075 * 3.34
SERIES_DIODE_DROP = .95
NEW_COPPER_R = .030


def current(watts, voltage, ohms):
    """High-voltage operating point of an ideal constant-power load behind series resistance."""
    if not all(math.isfinite(v) for v in (watts, voltage, ohms)) or watts < 0 or voltage <= 0 or ohms < 0:
        raise ValueError("Invalid accessory path or load")
    discriminant = voltage * voltage - 4 * ohms * watts
    if discriminant <= 0:
        raise ValueError("No stable high-voltage solution at this load")
    return 2 * watts / (voltage + math.sqrt(discriminant))


def evaluate(netlist, power, display_copper_ohm=NEW_COPPER_R):
    wires = {(p.get("ref"), p.get("pin")): net.get("name")
             for net in netlist.findall("nets/net") for p in net.findall("node")}
    for net, pins in {"GND": (("F1","1"), ("F1","2")),
                      "RAW_12V": (("F1","3"), ("F101","1"), ("F1101","1")),
                      "FUSED_12V": (("F101","2"),), "DISPLAY_FUSED_RAW": (("F1101","2"),)}.items():
        if any(wires.get(pin) != net for pin in pins):
            raise ValueError("Shared accessory model disagrees with input connector or branch fuses")
    low = power["normal_vehicle_input_V"][0]
    core = power["core_branch"]
    core_v = low - core["main_to_protected_drop_model_V"]
    if not math.isclose(core_v, power["protected_bus_calculation_V"]):
        raise ValueError("Core drop allowance disagrees with the protected bus calculation")
    display = current(power["display_max_regulated_W"] / power["display_conversion_efficiency_assumption"],
                      low - SERIES_DIODE_DROP, power["display_branch"]["path_series_resistance_model_ohm"] + PASS_R_HOT + display_copper_ohm)
    cases = {}
    for label, w, display_a in (("core_only", "core_continuous_W", 0),
                                ("core_and_display", "core_continuous_W", display),
                                ("peak_core_and_display", "core_short_peak_W", display)):
        core_a = current(power[w] / power["core_conversion_efficiency_assumption"], core_v,
                         core["local_series_resistance_model_ohm"])
        shared_a = core_a + display_a
        cases[label] = dict(core_A=core_a, display_A=display_a, shared_A=shared_a,
                            source_allocation_remaining_A=power["source_allocation_A"]-shared_a,
                            min_source_V_by_measured_loop_ohm={
                                str(r): low + shared_a*r for r in (0, 0.1, 0.25, 0.5, 0.75, 1.0)},
                            max_loop_ohm_by_source_V={
                                str(v): (v-low)/shared_a for v in (low, 10.0, 10.5, 11.0, 12.0)})
    if cases["peak_core_and_display"]["source_allocation_remaining_A"] < 0:
        raise ValueError("Modeled coincident accessory demand exceeds the source allocation")
    return dict(main_min_V=low, required_source_capacity_A=power["source_allocation_A"],
                proposed_external_fuse_A=power["source_fuse_A"], low_corner=cases,
                reference="Source-side positive to source-side return, under the stated total load",
                loop="ASC battery positive and return paths, harness fuse, conductors and contacts up to MAIN",
                exclusions=["vehicle supply regulation and inrush", "alternate current through the ASC ground",
                            "connector or fuse temperature and pulse clearing", "power interruption during cranking"])
