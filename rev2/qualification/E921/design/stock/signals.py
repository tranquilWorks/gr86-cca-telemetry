"""Controlled JLC061621-7628 reroute. Repeat the unchanged step and clock screens."""

from pathlib import Path
import hashlib
import itertools
import json
import os
import subprocess
import sys
import tempfile

from native import E, TRIAL, EXTRACT, Z, geometry

sys.path.insert(0, str(E / "design"))
import channel
import pathways
import line_steps as ls
from plotted import check


def inputs(b, tmp):
    # Only this process uses the trial's actual barrel lengths.
    pathways.Z = Z
    legs = ls.sections(b)
    n = "CAN2_INT_MCU"
    legs["INT"] = sum(
        t[-1] for t in pathways.walk(pathways.graph(b, n), n, "U201.22", "R1002.2")
    )
    assert abs(legs["INT"] - 49.93697045654571) < 1e-8
    assert (
        b["fp"]["R1002"]["value"] == "1k /1%" and b["fp"]["R1001"]["value"] == "10k /1%"
    )
    data = channel.trace_pairs(b)
    dims = {}
    lengths = {}
    for label, target, p0, p1, width in (
        ("INT", n, 0.680, 0.681, 0.18),
        ("MOSI", "CAN2_MOSI", 1.075, 1.076, 0.2),
    ):
        pairs = [r for r in data if r["net1"] == "CAN2_SCK" and r["net2"] == target]
        assert all(
            r["layer"] == 4 and r["width1"] == 0.18 and r["width2"] == width
            for r in pairs
        )
        lengths[label] = sum(r["overlap_mm"] for r in pairs)
        pitch = min(r["pitch_min_mm"] for r in pairs)
        assert p0 < pitch < p1
        assert (
            20.31 < lengths[label] < 20.32
            if label == "INT"
            else 3.11 < lengths[label] < 3.12
        )
        # Enlarge the 180 µm clock to 200 µm only for the MOSI coupling bound.
        for side, back in itertools.product(range(2), repeat=2):
            dims[label, side, back] = (
                1,
                2,
                width,
                round(pitch - width, 8),
                0.25,
                0.03,
                4.6,
                (0.1505, 1.0)[side],
                (0.406, 1.2)[back],
            )
    usb = [
        r
        for r in data
        if r["net1"] == "USB_DP" and r["net2"] == "USB_DM" and r["layer"] == 4
    ]
    assert len(usb) == 2 and all(
        r["width1"] == r["width2"] == 0.18 and 0.379999 < r["pitch_min_mm"] < 0.380001
        for r in usb
    )
    for name, inner, width in (("F.Cu", 0, 0.22), ("B.Cu", 0, 0.21), ("In3", 1, 0.18)):
        for side, back in itertools.product(range(2), repeat=2):
            dims[name, side, back] = (
                inner,
                2,
                width,
                0.20 if inner else 0.23,
                0.25 if inner else 0.203,
                0.03 if inner else 0.07,
                4.6 if inner else 4.4,
                (0.3505, 1.0)[side],
                (0.406, 1.2)[back] if inner else 1.2,
            )
    channel.build(tmp)
    sol = channel.batch(tmp, dims.values(), "field")
    return legs, {key: sol[v] for key, v in dims.items()}, lengths


def signature(data):
    def stable(obj):
        if isinstance(obj, float):
            return round(obj, 9)
        if isinstance(obj, dict):
            return {k: stable(v) for k, v in obj.items()}
        if isinstance(obj, (tuple, list)):
            return [stable(r) for r in obj]
        return obj

    return hashlib.sha256(
        json.dumps(stable(data), sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def screen(b, stage, tmp, write):
    legs, fields, lengths = inputs(b, tmp)
    identity = dict(
        artwork_sha256=TRIAL, extraction_sha256=EXTRACT, status="UNSELECTED HOLD"
    )
    doc = dict(identity, fields=signature(sorted(fields.items())), stage=stage)

    def record(name, data, writing):
        assert writing == write
        if name.endswith(".csv"):
            doc[name] = dict(rows=len(data), digest=signature(data))
        else:
            assert name.endswith("-HOLD.json")
            doc["gates"] = data

    if stage == "clock":
        ls.coupled_screen(legs, fields, lengths, identity, write, record)
    elif stage == "usb":
        ls.usb_screen(legs, ls.usb_geometry(b), fields, identity, write, record)
    elif stage == "spi":
        # Retain the original two profiles. Independently stress all
        # internal traces with 70 Ω in addition to the earlier 50 Ω.
        for high in (50, 70):
            samples = itertools.product(
                ls.EDGES,
                ls.SPI,
                ("low", "high"),
                ls.SOURCES,
                ls.LOADS,
                (0, 22, 54.6, 56, 57.4),
            )
            raw = list(ls.spi(legs, samples, high=high))
            assert len(raw) == 1920
            result = ls.witness(legs, raw)
            columns = "edge_ns line profile driver_ohm load_pF series_ohm".split()
            probes = {}
            for r, key in itertools.product((0, 22, 54.6, 56, 57.4), ls.SPI):
                probes.update(
                    ls.points(
                        [x for x in raw if x["series_ohm"] == r and x["line"] == key],
                        columns,
                        [
                            "far_excursion_V",
                            "near_excursion_V",
                            "settled_ns",
                            "edge_nJ",
                            "peak_mW",
                            "stable_80_ns",
                        ],
                    )
                )
            fine = list(ls.spi(legs, probes.keys(), dt=1.25, high=high))
            assert all(
                r["crossings"] == 1
                and max(r["far_excursion_V"], r["near_excursion_V"]) < 0.14
                for r in fine
                if r["series_ohm"] > 50
            )
            changes = {
                k: max(
                    abs(v[k] - a[k]) for v, a in zip(fine, probes.values(), strict=True)
                )
                for k in ("far_excursion_V", "settled_ns")
            }
            assert changes["far_excursion_V"] < 0.05 and changes["settled_ns"] < 0.5
            doc[str(high)] = dict(
                stats=result,
                step_cases=len(raw),
                step_sha256=signature(raw),
                fine_cases=len(fine),
                fine_sha256=signature(fine),
                delta=changes,
            )
    else:
        raise ValueError(stage)
    check("si/stock-" + stage + "-HOLD.json", doc, write)
    print(stage, "rerouted engineering comparison complete. HOLD.")


if __name__ == "__main__":
    assert __debug__ and sys.argv[3:] in ([], ["--write"])
    assert "ngspice-39" in subprocess.check_output(
        [os.environ["NGSPICE"], "--version"], text=True
    )
    with tempfile.TemporaryDirectory() as d:
        screen(geometry(Path(sys.argv[1])), sys.argv[2], Path(d), len(sys.argv) > 3)
