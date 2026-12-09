"""DC voltage and return-current budgets for the ASC-H2 adapter."""
import math


def return_paths(load_a, pin1_ohm, pin9_ohm, pin1_offset_v=0.0, common_ohm=0.0):
    """Offsets are open-circuit ground potentials relative to the pin 9 reference.
    Positive return current flows from PCB to vehicle. None denotes an open lead.
    The common impedance carries total load once, after the two branches join.
    """
    if (not all(math.isfinite(v) for v in (load_a, pin1_offset_v, common_ohm)) or
            load_a < 0 or common_ohm < 0 or
            any(r is not None and (not math.isfinite(r) or r <= 0) for r in (pin1_ohm, pin9_ohm))):
        raise ValueError("Invalid DC boundary condition")
    if pin1_ohm is None and pin9_ohm is None:
        raise ValueError("No defined DC return through ASC 1 or 9")
    if pin1_ohm is None:
        i1, i9 = 0.0, load_a
        local_ground_v = i9 * pin9_ohm
    elif pin9_ohm is None:
        i1, i9 = load_a, 0.0
        local_ground_v = pin1_offset_v + i1 * pin1_ohm
    else:
        i1 = (load_a * pin9_ohm - pin1_offset_v) / (pin1_ohm + pin9_ohm)
        i9 = load_a - i1
        local_ground_v = i9 * pin9_ohm
    return dict(pin1_A=i1, pin9_A=i9, board_ground_V=local_ground_v + load_a * common_ohm)


def budget(accessory):
    low = accessory["main_min_V"]
    at_peak = accessory["low_corner"]["peak_core_and_display"]["shared_A"]
    allocation = accessory["required_source_capacity_A"]
    # Prysmian DB-F-049G2000 0.5 mm² FLRY-B, max R20. Model 1 m EACH for
    # ASC3, ASC1 and ASC9. Bulk copper temperature coefficient is approximate.
    r20 = 0.0371
    rows = []
    for temp in (20, 85, 105):
        wire = r20 * (1 + 0.00393 * (temp - 20))
        for state, r1, r9 in (("both", wire, wire), ("pin1_only", wire, None),
                              ("pin9_only", None, wire)):
            for name, current in (("coincident_peak", at_peak), ("allocation_fixture", allocation)):
                dc = return_paths(current, r1, r9)
                drop = current * wire + dc["board_ground_V"]
                rows.append(dict(return_state=state, load=name, load_A=current, wire_C=temp,
                                 wire_drop_V=drop, min_source_for_normal_MAIN_V=low + drop,
                                 residual_loop_budget_at_loaded_10V_ohm=(10-low-drop)/current, **dc))
    return dict(main_min_V=low, peak_A=at_peak, allocation_A=allocation,
                total_loop_limit_at_loaded_10V_ohm={"peak": (10-low)/at_peak, "allocation": (10-low)/allocation},
                one_way_length_m=1.0, wire_max_R20_ohm_per_m=r20,
                wire_only_equal_ground_potential=rows,
                sensitivity_100mohm_each_plus50mV_pin1={
                    "at_peak": return_paths(at_peak, .1, .1, .05),
                    "zero_external_load": return_paths(0, .1, .1, .05)},
                limitations=["Loaded pin 3 voltage is relative to the common vehicle reference.",
                             "Residual budget includes contacts, crimps, fuse and remaining return impedance between probe datums.",
                             "Unknown shared ground impedance also carries full load. Both-open behavior needs alternate-path analysis.",
                             "No inrush, fuse clearing, current rating, temperature-rise or vehicle capacity qualification."])
