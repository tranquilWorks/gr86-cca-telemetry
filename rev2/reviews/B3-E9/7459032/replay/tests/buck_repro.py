#!/usr/bin/env python3
"""Targeted E9.19 replay on a trusted 7459032 checkout.

From rev2/qualification/E919 run python3 -B /path/to/buck_repro.py for the
R128 comparison, or append 'r128 en' for both groups. Needs Python 3.11+,
GNU C++17 and, for EN only, batch ngspice or NGSPICE set to a compatible
executable. All builds use temporary storage. A zero exit reproduces the
historical findings, including the failures. This is not a release test.
"""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def check(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def r128(scratch):
    import physical
    import recorder
    from comparison import table

    # Same three-attempt X load as physical.py's time-step refinement.
    # Vary the realized T-X path, reusing exactly that R in the probe.
    # Cross X bypass independently of the FB sign, after moving C408 to Y.
    source = physical.fixed(recorder.harness())
    print("R128. Currents in mA, voltage spare after uncertainty in mV.")
    print("T-X_mOhm X_uF P_uF VIN ns core_incl raw_abs startup_incl write_incl X_spare Y_spare")
    tests = [
        (25, 6.65, [(28, 16, 5, 924.173)]),
        (25, 16.44, [(28, 16, 5, 928.936)]),
        (22, 16.44, [(28, 16, 10, 932.641), (28, 16, 5, 932.815),
                     (28, 15.713, 5, None), (35, 16, 5, None)]),
    ]
    for group, (mohm, cap, cases) in enumerate(tests):
        work = scratch / f"shunt{group}"
        modeled = source
        for anchor, replacement in (
            ("double rTX=.023+.002", f"double rTX={mohm/1000}"),
            ("shunt=(w.T-w.X)/.025", f"shunt=(w.T-w.X)/{mohm/1000}"),
            ("w.rwire*=c.wire;", f"w.rwire*=c.wire; w.cin={cap};"),
        ):
            check(modeled.count(anchor) == 1, f"Unexpected source near {anchor}")
            modeled = modeled.replace(anchor, replacement)
        original = recorder.harness
        try:
            recorder.harness = lambda: modeled
            binary = recorder.compile_sim(work)
        finally:
            recorder.harness = original
        jobs = [
            recorder.case("hot16", 3, "X", forced_P_uF=p, Rpoly_plus_link_ohm=.065,
                          maxstep_us=ns/1000, digital_duty=.55, pwm_kHz=360,
                          phase_cycles=.5, local_V=vin)
            for p, vin, ns, _ in cases
        ]
        rows = recorder.solve(work, binary, jobs)
        for i, (row, case) in enumerate(zip(rows, cases, strict=True)):
            p, vin, ns, expected = case
            r = table("runs", work / str(i))[0]
            core, raw, start, write = [
                1000 * float(r[k]) for k in
                ("core_probe_A", "peak128_A", "sd_probe_A", "write_probe_A")
            ]
            x = 1000 * (float(r["minX"]) - 4.84) - 30
            y = 1000 * (float(r["minY"]) - 4.67) - 30
            print(mohm, cap, p, vin, ns, *(f"{v:.3f}" for v in (core, raw, start, write, x, y)), flush=True)
            check(recorder.good(row) and min(x, y) > 0, "Original load or guarded voltage gate changed")
            if expected is not None:
                check(abs(core - expected) < .05, "Unexpected R128 peak")
            if mohm == 22 and p == 28:
                check(min(core, raw, start) > 930 > write, "Startup miss no longer reproduced")
            else:
                check(core < 930, "Expected comparison to pass in this single case")


def en(scratch):
    import protection
    import tolerance

    # Preserve the dense.py imposed fall. Stack the +2.5% R126 corner
    # with -2.5% R140 in both populations, unlike pull.py's nominal R140.
    print("EN. R126_ohm R140_ohm KP step_ns peak_EN_minus_VIN_mV powered_spare_mV")
    for i, (resistance, kp) in enumerate(((2255, .06), (2050, .06), (2255, .10), (2050, .10))):
        scenario = list(list(protection.cases())[60])
        scenario[2], scenario[6], scenario[7] = 64, 800, .0125
        scenario[9], scenario[11] = .8, kp
        row = tolerance.solve((scratch / "enable", i, 60, scenario, (1, -1, -1, -1, 1, resistance)))
        peak = 1000 * row["above_VIN_V"]
        spare = 1000 * row["active_margin_V"]
        print(resistance, row["R140_ohm"], kp, 12.5, f"{peak:.3f}", f"{spare:.3f}", flush=True)
        check(spare > 0 and row["EN_low"] > -.3, "A different EN failure occurred")
        check((peak > 300) == (resistance == 2255), "Unexpected EN result")


def main():
    tests = {"r128": r128, "en": en}
    names = sys.argv[1:] or ["r128"]
    root = Path.cwd() / "buck"
    check((root / "physical.py").is_file(), "Run from rev2/qualification/E919")
    sys.path.insert(0, str(root))
    os.environ.setdefault("SD_JOBS", "2")
    with TemporaryDirectory(prefix="gr86-e919-buck-") as directory:
        for name in names:
            check(name in tests, "Choose r128 or en")
            tests[name](Path(directory))
    print("Reproduced the selected E9.19 engineering comparisons. Both orders remain on hold.")


if __name__ == "__main__":
    main()
