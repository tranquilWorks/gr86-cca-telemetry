#!/usr/bin/env python3
"""E9.13 write sensitivity, never qualification. Only write a new scratch directory."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

PRODUCT = Path(__file__).resolve().parents[4] / "rev2/qualification/E913"
INPUT = PRODUCT / "checks/power"
CONTROL = "25484addd753d04f937ffcc335bfea589e0b58a2b63a4865b3c217e644e3a03c"
EDGE = "ae4cf40175c008115758e801e930ab0d6b419d584e006a64f66fa48c0f65130b"
# The independent KiCad 10.0.8 native-only geometry is NOT the controlled CAM export.
NATIVE = "51228916c39bb4cd62205beff2adc0d8f70da6877764d33b287497f313618932"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, reason):
    if not ok:
        raise SystemExit(reason)


def pinned(path, sha):
    check(digest(path) == sha, f"Unexpected input {path}")
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("board", type=Path)
    parser.add_argument("--native-review-only", action="store_true",
                        help="Only for the exact independent review export, never for CAD acceptance")
    parser.add_argument("--control-only", action="store_true")
    opts = parser.parse_args()
    work, board = opts.scratch.resolve(), opts.board.resolve()
    check(__debug__ and Path.cwd().resolve() == PRODUCT, "Run from E913, assertions enabled")
    check(not work.exists() and not work.is_relative_to(PRODUCT.parents[2])
          and not work.is_relative_to(board), "Need an absent external scratch path")
    control = pinned(INPUT / "u121.json", CONTROL)
    edge = pinned(INPUT / "edge-resolution.json", EDGE)
    diag = pinned(INPUT / "diagnosis.json", edge["initial_sha256"])
    check(diag["control_sha256"] == CONTROL, "Unrelated control")
    inputs = dict(control["inputs"])
    pcb = "cad/GR86_Rev1.kicad_pcb"
    check(digest(board / pcb) == inputs[pcb], "Wrong board")
    if opts.native_review_only:
        inputs["board/geometry.json"] = inputs["board/evidence/board.json"] = NATIVE
    for path, expected in inputs.items():
        source = board / path[6:] if path.startswith("board/") else PRODUCT / path
        check(digest(source) == expected, f"Hash mismatch {path}. Rebuild the matching E913 export.")
    scope = "native-only" if opts.native_review_only else "issued E913 geometry"
    print("HOLD. Exploratory replay using", scope, flush=True)
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    sys.path.insert(0, str(PRODUCT / "tools"))
    sys.argv = [sys.argv[0], str(work), str(board)]
    from power import prepare, retrofit
    prepare(work)
    import split_pair as model

    # Reuse the same two accounting corrections as E913/tools/edge_resolution.py.
    check(digest(model.cpp) == diag["solver_sha256"], "Unexpected solver source")
    src = model.cpp.with_name("write_review.cpp")
    src.write_bytes(model.cpp.read_bytes())
    retrofit(src, "demand[1]=.035*x", "demand[1]=.027*x")
    retrofit(src, "demand[3]=(initial-.090)*x", "demand[3]=(initial-.082)*x")
    check(digest(src) == edge["uninstrumented_source_sha256"], "Solver accounting mismatch")
    model.iso.exe = src.with_suffix("")
    subprocess.run(["g++", "-std=c++17", "-O3", "-ffp-contract=off", src,
                    "-o", model.iso.exe], check=True)
    stock = model.run
    model.run = lambda trial, paths: stock(trial, dict(paths, I_PEAK="1.25", I_VALLEY=".95"))
    source = model.sets["main"]
    seed = source[0]
    prior = [r for r in diag["results"] if r["case"] == "write-room-min"][-1]
    original = model.parts.copy()
    check(seed == control["seed"] and prior["scale"] == 1 and original["MPN"] == "7443551600"
          and float(seed["L_fraction"]) == .8, "Unexpected winding or seed")
    rows = []

    def case(label, voltage, scale, dt, revised=False, *, uh=6, r20=None, rms=None, sat=None):
        args = copy.deepcopy(prior["stimulus"])
        args[2] = dt
        if revised:
            # A fixed external load estimated from the nominal solve, not a dynamic converter model.
            oil = .085 * 5.10 / (.80 * (4.9320 - .030))
            args[9] = .655 * 3.46 / (.80 * (4.8208 - .030)) + oil + .082
            args[7] = 1 - oil / (args[9] - .15)
        source.append(dict(seed, source_V=str(voltage), ton_scale=str(scale)))
        args[0]["line"] = len(source) + 1
        try:
            model.parts["L121"] = uh * 1e-6
            if r20 is not None:
                # Estimate DCR max at 25 C from 20 C, +10% and a 2% temperature allowance.
                # Retain E913's issued DCR multiplier. No thermal/bias curve claimed.
                model.parts.update(DCR_max_25C_ohm=r20 * .001 * 1.10 * 1.02,
                                   Irms_A=rms, Isat_A=sat)
            r = model.one(tuple(args))
            flags = list(model.judge(r))
            if r["delayed_peak_ceiling_A"] >= model.parts["Isat_A"] or r["loaded_rms_A"] >= model.parts["Irms_A"]:
                flags.append("winding-screen")
            summary = dict(label=label, source_V=voltage, scale=scale, dt_ns=dt, external_A=args[9],
                           nominal_uH=uh, fraction=.8, dcr25_input_ohm=model.parts["DCR_max_25C_ohm"],
                           cuts=r["cut_load"], periods=r["periods"], whole_peak_A=r["whole_peak_A"],
                           rms_A=r["loaded_rms_A"], feedback_mV=r["ripple_mV"],
                           low_V=min(r["lo"+p] for p in "PAST"), high_V=max(r["hi"+p] for p in "PAST"),
                           other_flags=flags)
        finally:
            source.pop()
            model.parts.update(original)
        rows.append(dict(summary=summary, stimulus=args, result=r))
        print(json.dumps(summary, allow_nan=False), flush=True)
        report = dict(status="HOLD", scope=scope, source_sha256=digest(src), inputs=inputs, cases=rows)
        (work / "write-review.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
        return r

    first = case("E913-control", 14, 1., 1.25)
    for field in ("periods", "cut_load", "dcXmin", "loO", "ripple_mV", "whole_peak_A"):
        check(math.isclose(first[field], prior["result"][field], rel_tol=1e-7, abs_tol=1e-9),
              "Stop and explain control mismatch in "+field)
    check(not rows[0]["summary"]["other_flags"], "Control solver check failed")
    if not opts.control_only:
        for voltage, scales in ((14, (1., 1.05, 1.15)), (15, (1., 1.05))):
            for scale in scales:
                case("E913-estimate", voltage, scale, .625, True)
        for voltage in (14, 15):
            for revised in (True, False):
                case("15uH-L-only", voltage, 1.15, .625, revised, uh=15)
        # Separate hypothetical overlays. Do not change the issued BOM or expand the validated range.
        for name, uh, r20, rms, sat in (("7443551151", 15.4, 14.8, 9., 8.),
                                       ("7443551181", 18., 22., 7.5, 7.5)):
            case(name+"-estimate", 15, 1.15, .625, uh=uh, r20=r20, rms=rms, sat=sat)
    check(all(not x["summary"]["other_flags"] and x["summary"]["periods"] > 0 for x in rows),
          "One or more solver checks failed. Inspect write-review.json")
    print("HOLD. Cutoffs are counted separately. Exit zero means replay completed, never release.")


if __name__ == "__main__":
    main()
