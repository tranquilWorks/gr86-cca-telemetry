"""Estimate the SD-B display enable timing and load at the documented MAIN corners."""


def evaluate(netlist, power):
    components = {c.get("ref"): c for c in netlist.findall("components/comp")}
    wires = {(p.get("ref"), p.get("pin")): n.get("name")
             for n in netlist.findall("nets/net") for p in n.findall("node")}
    for ref, mpn in (("C1101", "GCM188R71C474KA55J"), ("R1104", "TNPW060312K0BEEA"),
                     ("R1105", "RMCF0603FT402K"), ("U1101", "TPS26600PWPR"),
                     ("Q1101", "DMG1012T-7")):
        part = components[ref]
        identity = part.findtext("fields/field[@name='MPN']")
        if identity != mpn:
            raise ValueError(f"Re-evaluate the startup model for {ref} part {identity}")
    for net, pins in {
        "DISPLAY_SLEW": ("U1101.12", "C1101.1"),
        "DISPLAY_EFUSE_RTN": ("U1101.8", "U1101.17", "C1101.2", "R1104.2", "R1105.2"),
        "DISPLAY_ILIM": ("U1101.11", "R1104.1"), "DISPLAY_MODE": ("U1101.6", "R1105.1"),
        "DISPLAY_VIN_PROTECTED": ("U1101.15", "U1101.16", "C1104.1", "J705.1"),
        "DISPLAY_EN": ("Q1101.1", "R1106.1", "R1108.1"),
        "DISPLAY_SHDN": ("U1101.7", "R1106.2", "R1107.1"),
        "GND": ("C1104.2", "R1107.2", "R1108.2"),
        "DISPLAY_FLT_N": ("U1101.14", "Q1101.2"), "DISPLAY_FAULT_MCU_N": ("Q1101.3",),
    }.items():
        if any(wires.get(tuple(pin.split("."))) != net for pin in pins):
            raise ValueError(f"Native startup model connection differs on {net}")

    branch = power["display_branch"]
    timing = branch["dvdT_capacitance_F"]
    if (timing != 470e-9 or branch["ilim_ohm"] != 12000 or branch["mode_resistor_ohm"] != 402000
            or components["C1104"].findtext("value") != "100n /100V X7R"):
        raise ValueError("Re-evaluate display timing, load capacitance and current-limit parameters")
    load = branch["remote_input_capacitance_budget_F"] + 100e-9
    watts = power["display_max_regulated_W"] / power["display_conversion_efficiency_assumption"]
    # TI SLVSDG2G tables 7.5 and 7.6. The delay equations have typical values only.
    # Murata C1101 initial tolerance ±10%, X7R ±15% temperature characteristic.
    cases = {}
    for name, cap, microamps, gain in (("fast", timing*.90*.85, 5.5, 25.5),
                                       ("nominal", timing, 4.7, 24.6),
                                       ("slow", timing*1.10*1.15, 4.0, 23.75)):
        slew = gain * microamps * 1e-6 / cap
        charging = load * slew
        if charging >= .95:
            raise ValueError("Capacitive load alone reaches the 12 kOhm limit comparison")
        delay_ms = (250 + 14.5 * cap * 1e9) / 1000
        good_ms = max(1400, 875 + 20 * cap * 1e9) / 1000
        cases[name] = dict(timing_cap_nF=cap*1e9, slew_V_per_s=slew, capacitive_A=charging,
                           full_power_load_minimum_input_V=watts/(.95-charging),
                           shutdown_exit_typical_ms=delay_ms, power_good_typical_ms=good_ms,
                           estimated_release_ms={str(v): delay_ms + 1000*v/slew + good_ms
                                                 for v in power["normal_vehicle_input_V"]})
    return dict(cases=cases, modeled_output_cap_F=load, full_power_input_W=watts,
                current_limit_comparison_A=.95,
                scope="Linear no-overload ramp to MAIN voltage; conservative full swing plus typical delay terms",
                exclusions=["capacitor DC bias and aging", "remote converter UVLO, startup demand and wiring drop",
                            "thermal regulation and overload", "firmware polling latency"],
                current_limit_conditions="TI overload minimum at 12 kOhm and 1 V IN-OUT differential under table 7.5 conditions")
