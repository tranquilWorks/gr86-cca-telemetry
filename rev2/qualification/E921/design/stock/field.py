"""Stress the trial's USB and interrupt coupling with core and prepreg errors."""

from pathlib import Path
from itertools import product
import csv
import io
import math
import os
import sys
import subprocess
import tempfile
from native import geometry, E
from signals import inputs
import line_steps as ls
import channel
from plotted import check, sha

# (width error in µm, thickness and copper relative errors, Dk error)
TOL = {
    "nominal": (0, 0, 0, 0),
    "request": (5, 0.03, 0.05, 0.1),
    "adverse": (12, 0.10, 0.1, 0.20),
}


def screen(work, tmp, write):
    b = geometry(work)
    legs, _, lengths = inputs(b, tmp)
    src = E.parent / "modes.cpp"
    original = src.read_text()
    assert (
        sha(src.read_bytes()) == channel.KERNEL and original.count("j.inner?4.4:") == 1
    )
    overlap = [
        p
        for p in channel.trace_pairs(b)
        if p["net1"] == "CAN2_SCK" and p["net2"] == "CAN2_INT_MCU"
    ]
    pitch = round(min(p["pitch_min_mm"] for p in overlap), 8)
    fields = {}
    # Two opposite USB end points. Add widths to bracket a possible common window.
    # Repeat the interrupt witness with a wide driver and the largest reference spacing.
    samples = []
    for group, (dw, dh, dt, de) in TOL.items():
        for sign, pp in [(1, 0), (-1, 0)] if not dw else product((-1, 1), (-1, 0, 1)):
            core = round(4.6 + de * sign, 5)
            prepreg = round(4.4 + de * pp, 5)
            t = round(0.03 * (1 + sign * dt), 8)
            for trace, w in [
                ("USB", 0.18),
                ("USB", 0.182),
                ("USB", 0.183),
                ("USB", 0.185),
                ("INT", 0.18),
            ]:
                usb = trace == "USB"
                # For coupling use thick core, not the minimum-impedance USB case.
                h = round(0.25 * (1 - dh * sign if usb else 1 + dh), 8)
                near = usb and sign > 0
                full = round(w + sign * dw * 0.001, 8)
                gap = round(((0.38 if near else 0.3800006) if usb else pitch) - full, 8)
                dims = (
                    full,
                    gap,
                    h,
                    t,
                    core,
                    0.3505 if near else 1.0,
                    round(0.406 * (1 - dh), 8) if near else 1.2,
                )
                samples.append((group, trace, sign, prepreg, w, dims))
    for dk in sorted({q[3] for q in samples}):
        path = tmp / "upper.cpp"
        path.write_text(original.replace("j.inner?4.4:", f"j.inner?{dk}:"))
        subprocess.run(
            [
                "g++",
                "-O3",
                "-fopenmp",
                "-std=c++17",
                "-ffp-contract=off",
                path,
                "-o",
                tmp / "upper",
            ],
            check=True,
        )
        keys = list(
            dict.fromkeys(
                (res, *d) for _, _, _, k, _, d in samples if k == dk for res in (2, 3)
            )
        )
        data = "".join(
            " ".join(map(str, (i, 1, *key))) + "\n" for i, key in enumerate(keys)
        )
        p = subprocess.run(
            [tmp / "upper"],
            input=data,
            capture_output=True,
            text=True,
            check=True,
            env={
                **os.environ,
                "OMP_NUM_THREADS": str(min(4, int(os.getenv("GR86_THREADS", "3")))),
            },
        )
        for r in csv.DictReader(io.StringIO(p.stdout)):
            i = int(r.pop("id"))
            assert 0 <= i < len(keys)
            key = (dk, *keys[i])
            assert key not in fields
            f = fields[key] = {k: float(v) for k, v in r.items()}
            assert (
                all(math.isfinite(x) and x > 0 for x in f.values())
                and 15 < f["odd_ohm"] < f["even_ohm"] < 250
            )
    rows = []
    for group, trace, sign, dk, w, d in samples:
        row = dict(
            screen=group,
            trace=trace,
            side=sign,
            nominal_mm=w,
            width_mm=d[0],
            gap_mm=d[1],
            dielectric_mm=d[2],
            foil_mm=d[3],
            core_Dk=d[4],
            prepreg_Dk=dk,
            side_ground_mm=d[5],
            opposite_mm=d[6],
        )
        for res in (2, 3):
            f = fields[dk, res, *d]
            if trace == "USB":
                value = 2 * f["odd_ohm"]
                unit = "ohm"
                spare = min(value - 81, 99 - value)
            else:
                cases = [(1, 15, c, 1, 1, "INT", 11000, 54.6) for c in (2, 5, 15, 50)]
                pulses = list(
                    ls.crosstalk(legs, {("INT", 1, 1): f}, lengths, cases, dt=1.25)
                )
                assert all(r["crossings"] == 1 for r in pulses)
                value = 1000 * max(
                    max(r["victim_peak_V"], r["victim_other_end_V"]) for r in pulses
                )
                unit = "mV"
                spare = 140 - value
            row.update({f"value_{res}": value, f"spare_{res}": spare})
        row.update(unit=unit, status="UNSELECTED HOLD")
        rows.append(row)
    assert len(rows) == 70
    for group in TOL:
        for trace in ("USB", "INT"):
            sel = [
                r
                for r in rows
                if r["trace"] == trace
                and r["screen"] == group
                and r["nominal_mm"] == 0.18
            ]
            spare = min(r[f"spare_{j}"] for r in sel for j in (2, 3))
            assert (spare < 0) == (group == "adverse" and trace == "USB")
            print(
                trace, group, "least spare", round(spare, 6), sel[0]["unit"], flush=True
            )
    check("si/stock-dielectric-HOLD.csv", rows, write)


if __name__ == "__main__":
    assert __debug__ and sys.argv[2:] in ([], ["--write"])
    with tempfile.TemporaryDirectory() as d:
        screen(Path(sys.argv[1]), Path(d), len(sys.argv) > 2)
