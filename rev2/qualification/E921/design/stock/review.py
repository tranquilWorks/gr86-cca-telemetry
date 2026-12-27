"""Reconstruct the unissued stack comparison. Never writes the selected board."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from native import build, digest, E, EXTRACT, geometry, PCB, SOURCE, TRIAL

P = Path(__file__).resolve().parent
H = E / "checks/si"


def replay(work):
    # Only the standalone --full invocation reruns these expensive alternatives.
    # Do not spend four full jobs on each child. Maximum three simultaneous tools.
    cores = max(1, int(os.environ.get("GR86_THREADS", 3)))
    n = max(1, min(3, cores // 3))
    env = dict(
        os.environ,
        GR86_THREADS=str(max(1, min(4, cores // n))),
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
    )

    def run(name, *args):
        subprocess.run([env["CAM"], "-B", P / name, *args], cwd=E, env=env, check=True)

    def analysis():
        run("copper.py", "films", work)
        run("copper.py", "heat", work)
        run("copper.py", "oil", work)

    def transients():
        run("power.py", work)

    def signals():
        run("field.py", work)
        for case in ("clock", "spi", "usb"):
            run("signals.py", work, case)

    with ThreadPoolExecutor(max_workers=n) as pool:
        tasks = [pool.submit(task) for task in (analysis, transients, signals)]
        for future in tasks:
            future.result()


def readback(work):
    b = geometry(work)
    assert len(b["v"]) == 903 and len(b["t"]) == 4991
    assert digest(E / PCB) == SOURCE and digest(work / PCB) == TRIAL != SOURCE
    assert (
        json.loads((E / "quote/readback-HOLD.json").read_bytes())["pcb_sha256"]
        == SOURCE
    )

    def rows(label):
        with (H / f"stock-{label}-HOLD.csv").open(newline="") as f:
            return list(csv.DictReader(f, strict=True))

    def doc(label):
        r = json.loads((H / f"stock-{label}-HOLD.json").read_bytes())
        assert r["artwork_sha256"] == TRIAL and r["status"] == "UNSELECTED HOLD"
        return r

    films = doc("films")
    assert (
        films["ground_stitches"] == 356
        and films["returns"]["primary_USB_nonlaunch_mm"] == 0
    )
    for v in ("k9", "k10"):
        assert films[v]["nets"] == 324 and films[v]["plated_barrels"] == 955
    clock, usb, spi = (doc(k) for k in ("clock", "usb", "spi"))
    assert len({r["fields"] for r in (clock, usb, spi)}) == 1
    assert all(r["extraction_sha256"] == EXTRACT for r in (clock, usb, spi))
    assert all(spi[key]["step_cases"] == 1920 for key in ("50", "70"))
    c = clock["gates"]
    assert c["cases"] == 1440 and c["fine"] == 15
    assert (
        max(c["victim_excursion_V"], c["victim_other_end_V"]) + c["fine_change_V"]
        < 0.14
    )
    u = usb["gates"]
    assert u["cases"] == 1056 and u["fine"] == 18
    for k in ("rx_A", "rx_B"):
        assert (
            u["screen"][k]["receiver_3p60_spare_V"]
            > 0
            > u["screen"]["low_R_" + k]["receiver_3p60_spare_V"]
        )
    corners = rows("dielectric")
    assert len(corners) == 70
    for group in ("nominal", "request", "adverse"):
        tests = 2 if group == "nominal" else 6
        for name, w in [("USB", v) for v in ("0.18", "0.182", "0.183", "0.185")] + [
            ("INT", "0.18")
        ]:
            v = [
                float(r["value_" + i])
                for r in corners
                if (r["screen"], r["trace"], r["nominal_mm"]) == (group, name, w)
                for i in "23"
            ]
            assert len(v) == 2 * tests
            if name == "INT":
                assert 0 < min(v) <= max(v) < 140
            else:
                assert (81 <= min(v) <= max(v) <= 99) == (group != "adverse")
                if group == "adverse" and w == "0.18":
                    assert min(v) < 81 and max(v) > 99
                    print("Conditional stack USB endpoints", min(v), max(v))
    mesh = rows("mesh")
    (branch,) = [
        r
        for r in mesh
        if r["source"] == "R177.2" and r["port1"] == r["port2"] == "C801.1"
    ]
    assert float(branch["sheet_nH"]) > 0 and float(branch["mOhm"]) > 0
    control = doc("control")
    assert len(control["inputs"]) == 7
    for key, size, refine in [("ac", 4264, 24), ("step", 8688, 162)]:
        r = control[key]
        assert r["rows"] == size and r["refined"] == refine
        assert sum(int(x["count"]) for x in r["groups"]) == size and not any(
            int(x["misses"]) for x in r["groups"]
        )
    sd = rows("socket")
    matched = []
    for candidate in ("issued", "stock"):
        r = [x for x in sd if x["trial"] == candidate]
        i = [float(x["peak_feed_mA"]) for x in r]
        drop = [float(x["peak_drop_mV"]) for x in r]
        matched.append({x["ref"] for x in r})
        assert (
            len(r) == len(matched[-1]) == 24
            and min(i) > 244
            and sum(v > 50 for v in drop) == 6
        )
        print(
            candidate,
            "min current and differential spare",
            244 - max(i),
            50 - max(drop),
        )
    assert matched[0] == matched[1]
    thermal = rows("wall")
    assert len(thermal) == 27
    (good,) = [
        r
        for r in thermal
        if r["model"] == "local_duct"
        and float(r["wall_K_W"]) == 0.5
        and float(r["D_K_W"]) == 65
    ]
    assert float(good["spare_K"]) > 0 > min(float(r["spare_K"]) for r in thermal)
    oil = doc("oil")["projection"]
    assert len(oil) == 4 and {
        int(r["delta_K"]) for r in oil if float(r["spare_ppm"]) < 0
    } == {85, 125}
    print("Unissued stack only. Adverse cases reproduced in the comparison. HOLD.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--full",
        action="store_true",
        help="Include fresh alternative mesh and transient solves",
    )
    args = cli.parse_args()
    with TemporaryDirectory() as d:
        work = Path(d).resolve() / "trial"
        build(work)
        if args.full:
            replay(work)
        readback(work)
