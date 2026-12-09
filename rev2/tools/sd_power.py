"""Measure one switched-card restart from a simultaneous analog oscilloscope capture."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path


COLUMNS = ("time_s", "switch_in_V", "switch_enable_V", "card_vdd_V")


def measure(rows):
    """Require a disabled interval, one enable, and a final powered observation."""
    times = [row[0] for row in rows]
    if len(rows) < 4 or any(not math.isfinite(x) for row in rows for x in row):
        raise ValueError("Need at least four finite, simultaneous samples")
    steps = [b-a for a, b in zip(times, times[1:])]
    if min(steps) <= 0:
        raise ValueError("Sample times must increase strictly")

    # TI's guaranteed ON logic levels leave an indeterminate band. Use the
    # last confirmed low and first confirmed high as a timing bracket.
    start = next((i for i, row in enumerate(rows) if row[2] <= .5), None)
    if start is None:
        raise ValueError("Capture does not include a disabled switch")
    enabled = next((i for i in range(start+1, len(rows)) if rows[i][2] >= 1.), None)
    if enabled is None or any(row[2] <= .5 for row in rows[enabled:]):
        raise ValueError("Capture must contain one complete restart; crop repeated attempts")
    low_end = max(i for i in range(start, enabled) if rows[i][2] <= .5)
    vdd = [row[3] for row in rows]
    # Only credit continuous below-threshold *observed* time. Bracket a
    # crossing by its actual samples; never infer a rail reset from EN alone.
    rise = next((i for i in range(low_end+1, len(rows)) if vdd[i] >= .5), None)
    if rise is None:
        raise ValueError("Socket VDD did not reach 0.5 V after enable")
    first_low = rise
    while first_low > start and vdd[first_low-1] < .5:
        first_low -= 1
    observed_low = times[rise-1] - times[first_low] if first_low < rise else 0.
    # A dip after first reaching 2.7 V delays the final in-range epoch.
    last_bad = max((i for i in range(rise, len(rows)) if not 2.7 <= vdd[i] <= 3.6), default=rise-1)
    good = last_bad+1
    stable = good < len(rows)
    crossing = first_low < rise
    # The final stable interval can start at t[rise] if a coarse sample jumps
    # straight from below 0.5 V to the operating range.
    ramp_min = max(0., times[good-1]-times[rise]) if crossing and stable else None
    ramp_max = times[good]-times[rise-1] if crossing and stable else None
    return {
        "samples": len(rows), "max_sample_gap_s": max(steps),
        "enable_edge_bracket_s": [times[low_end], times[enabled]],
        "observed_reset_low_s": observed_low, "at_least_1ms_below_0p5V": observed_low >= .001,
        "socket_ramp_s_bounds": [ramp_min, ramp_max] if ramp_min is not None else None,
        "ramp_bounds_within_0p1_to_35ms": ramp_min >= .0001 and ramp_max <= .035 if ramp_min is not None else None,
        "ending_in_range_s": times[-1]-times[good] if stable else 0.,
        "powered_vdd_peak_V": max(vdd[enabled:]),
        "enabled_switch_input_min_V": min(row[1] for row in rows[enabled:]),
        "max_socket_above_switch_input_V": max(0., max(row[3]-row[1] for row in rows)),
    }


def read(path):
    with path.open(newline="") as stream:
        data = csv.DictReader(stream)
        if tuple(data.fieldnames or ()) != COLUMNS:
            raise ValueError(f"Expected CSV columns {','.join(COLUMNS)}")
        rows = []
        for line in data:
            if None in line or any(line[k] is None for k in COLUMNS):
                raise ValueError(f"Malformed sample on CSV line {data.line_num}")
            rows.append(tuple(float(line[k]) for k in COLUMNS))
    return {"source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), **measure(rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(read(args.csv), indent=2, allow_nan=False))
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")
