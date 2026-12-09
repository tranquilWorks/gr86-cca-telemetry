"""Reduce one synchronized display-branch oscilloscope CSV to current, voltage and energy measurements."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

COLUMNS = ("time_s", "fuse_current_A", "tvs_voltage_V", "tvs_current_A", "efuse_in_to_rtn_V")


# TPS26600PWPR, TI SLVSDG2G, section 7.1. The separate 10 ms IN-to-GND
# exception does not apply to this differential measurement.
IN_RTN_MIN_V, IN_RTN_MAX_V = -0.3, 62.0


# Optional simultaneous scope probes at the gate, source and drain of Q1101.
# All are differential to the same board GND. These are independent of IN-to-RTN.
GATE_COLUMNS = ("display_en_to_gnd_V", "efuse_flt_to_gnd_V", "port_fault_to_gnd_V")
LIMITER_COLUMNS = ("pass_vds_V", "pass_vgs_V", "pass_drain_current_A")
GATE_ABS_V = 6.0  # DMG1012T DS31783


def fraction_above(start, end, level):
    low, high = sorted((start, end))
    if high <= level:
        return 0.0
    if low >= level:
        return 1.0
    return (high - level) / (high - low)


def directional_energy(v0, v1, i0, i1, duration):
    # Power can change sign twice even when both endpoint products are
    # positive. Divide at each zero of the interpolated voltage/current.
    points = [0.0, 1.0]
    for first, last in ((v0, v1), (i0, i1)):
        if first < 0 < last or last < 0 < first:
            points.append(first / (first - last))
    points.sort()
    absorbed = returned = 0.0
    for a, b in zip(points, points[1:]):
        va, vb = v0 + a*(v1-v0), v0 + b*(v1-v0)
        ia, ib = i0 + a*(i1-i0), i0 + b*(i1-i0)
        energy = duration * (b-a) * (2*va*ia + va*ib + vb*ia + 2*vb*ib) / 6
        absorbed += max(0.0, energy)
        returned += max(0.0, -energy)
    return absorbed, returned


def measure(stream):
    digest = hashlib.sha256()

    def lines():
        for number, raw in enumerate(stream):
            digest.update(raw)
            yield raw.decode("utf-8-sig" if number == 0 else "utf-8")

    reader = csv.DictReader(lines(), strict=True)
    fields = reader.fieldnames or []
    if len(fields) != len(set(fields)) or any(name not in fields for name in COLUMNS):
        raise ValueError("Expected unique column names including " + ", ".join(COLUMNS))

    gate_present = [name in fields for name in GATE_COLUMNS]
    if any(gate_present) and not all(gate_present):
        raise ValueError("Q1101 capture requires all three columns: " + ", ".join(GATE_COLUMNS))
    probe_gate = all(gate_present)
    measured = COLUMNS + GATE_COLUMNS if probe_gate else COLUMNS
    limiter_fields = [name in fields for name in LIMITER_COLUMNS]
    if any(limiter_fields) and not all(limiter_fields):
        raise ValueError("Q1102 capture requires all three differential/current channels")
    probe_limiter = all(limiter_fields)
    if probe_limiter:
        measured += LIMITER_COLUMNS
    last_pass = None
    pass_absorbed = pass_returned = pass_vds_over = pass_vgs_outside = 0.0
    gate_outside = 0.0
    previous = None
    sample_count = 0
    fuse_i2t = absorbed = returned = 0.0
    above_abs_max = below_abs_min = 0.0
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Wrong column count on line {reader.line_num}")
        try:
            values = [float(row[key]) for key in measured]
        except ValueError as error:
            raise ValueError(f"Non-numeric measurement on line {reader.line_num}") from error
        if not all(math.isfinite(x) for x in values):
            raise ValueError(f"Non-finite measurement on line {reader.line_num}")
        t, f, v, i, e = values[:5]
        if probe_gate:
            gate, source, drain = values[5:8]
            vgs, vds = gate - source, drain - source
            if previous is None:
                gs_min = gs_max = vgs
                ds_min = ds_max = vds
                drain_min = drain_max = drain
            else:
                gs_min, gs_max = min(gs_min, vgs), max(gs_max, vgs)
                ds_min, ds_max = min(ds_min, vds), max(ds_max, vds)
                drain_min, drain_max = min(drain_min, drain), max(drain_max, drain)
                gate_outside += (t-previous[0]) * (fraction_above(last_vgs, vgs, GATE_ABS_V)
                                                   + fraction_above(-last_vgs, -vgs, GATE_ABS_V))
            last_vgs = vgs
        if probe_limiter:
            ds, gs, drain_current = values[-3:]
            if last_pass is None:
                pass_ds_min = pass_ds_max = ds
                pass_gs_min = pass_gs_max = gs
            else:
                t0, ds0, gs0, i0 = last_pass
                dt = t - t0
                absorbed_j, returned_j = directional_energy(ds0, ds, i0, drain_current, dt)
                pass_absorbed += absorbed_j
                pass_returned += returned_j
                pass_vds_over += dt * fraction_above(ds0, ds, 200)
                pass_vgs_outside += dt * (fraction_above(gs0, gs, 20) + fraction_above(-gs0, -gs, 20))
                pass_ds_min, pass_ds_max = min(pass_ds_min, ds), max(pass_ds_max, ds)
                pass_gs_min, pass_gs_max = min(pass_gs_min, gs), max(pass_gs_max, gs)
            last_pass = (t, ds, gs, drain_current)
        sample_count += 1
        if previous is None:
            first = t
            peak_fuse = abs(f)
            peak_i = abs(i)
            peak_power = v * i
            v_min = v_max = v
            e_min = e_max = e
            min_dt, max_dt = math.inf, 0.0
        else:
            t0, f0, v0, i0, e0 = previous
            dt = t - t0
            if dt <= 0:
                raise ValueError(f"Time must strictly increase on line {reader.line_num}")
            min_dt, max_dt = min(min_dt, dt), max(max_dt, dt)
            peak_fuse, peak_i = max(peak_fuse, abs(f)), max(peak_i, abs(i))
            v_min, v_max = min(v_min, v), max(v_max, v)
            e_min, e_max = min(e_min, e), max(e_max, e)
            # Integrate the products of linearly interpolated channels exactly.
            fuse_i2t += dt * (f0 * f0 + f0 * f + f * f) / 3
            positive, negative = directional_energy(v0, v, i0, i, dt)
            absorbed += positive
            returned += negative
            above_abs_max += dt * fraction_above(e0, e, IN_RTN_MAX_V)
            below_abs_min += dt * fraction_above(-e0, -e, -IN_RTN_MIN_V)
            peak_power = max(peak_power, v * i)
            dv, di = v - v0, i - i0
            if dv * di < 0:
                fraction = -(v0 * di + i0 * dv) / (2 * dv * di)
                if 0 < fraction < 1:
                    peak_power = max(peak_power, (v0 + fraction * dv) * (i0 + fraction * di))
        previous = (t, f, v, i, e)

    if sample_count < 2:
        raise ValueError("At least two synchronized samples are required")
    result = {
        "source_sha256": digest.hexdigest(), "samples": sample_count,
        "time_start_s": first, "time_end_s": t, "duration_s": t - first,
        "min_sample_interval_s": min_dt, "max_sample_interval_s": max_dt,
        "F1101_peak_abs_A": peak_fuse, "F1101_I2t_A2s": fuse_i2t,
        "D1101_min_V": v_min, "D1101_max_V": v_max, "D1101_peak_abs_A": peak_i,
        "D1101_peak_signed_power_W": peak_power, "D1101_net_absorbed_J": absorbed - returned,
        "D1101_positive_energy_J": absorbed, "D1101_returned_energy_J": returned,
        "U1101_IN_to_RTN_above_62V_s": above_abs_max,
        "U1101_IN_to_RTN_below_minus_0p3V_s": below_abs_min,
        "U1101_IN_relative_to_RTN_min_V": e_min, "U1101_IN_relative_to_RTN_max_V": e_max,
    }
    if probe_gate:
        result["fault_interface"] = dict(Q1101_VGS_min_V=gs_min, Q1101_VGS_max_V=gs_max,
                                        Q1101_VDS_min_V=ds_min, Q1101_VDS_max_V=ds_max,
                                        Q1101_time_outside_plus_minus_6V_s=gate_outside,
                                        PORT_FAULT_to_GND_min_V=drain_min, PORT_FAULT_to_GND_max_V=drain_max)
    if probe_limiter:
        result["series_limiter"] = dict(vds_min_V=pass_ds_min, vds_max_V=pass_ds_max,
            vgs_min_V=pass_gs_min, vgs_max_V=pass_gs_max, vds_above_200V_s=pass_vds_over,
            vgs_outside_20V_s=pass_vgs_outside, absorbed_J=pass_absorbed, returned_J=pass_returned)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        with args.csv.open("rb") as stream:
            print(json.dumps(measure(stream), indent=2, allow_nan=False))
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(1, f"{args.csv}: {error}\n")


if __name__ == "__main__":
    main()
