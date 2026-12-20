"""Run with Python 3.11+ from the root of GR86 E9.16. No hardware or network.
Exit 1 if the impossible synthetic outage is accepted, 0 if the regression is fixed.
An exception indicates a baseline mismatch or a test setup error.
"""
import csv
import io
import json
from math import exp
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
E = ROOT / "rev2/qualification/E916"
sys.dont_write_bytecode = True


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def table(file):
    with file.open(newline="") as stream:
        return list(csv.DictReader(stream))


def pulses():
    # One row is one complete adjacent pair. Do not form pairs between rows.
    for d in table(E / "power/decision-HOLD.csv"):
        name = d["case"]
        origin_ns = float(d["origin_us"]) * 1000
        dt = float(d["dt_ns"])
        with zipfile.ZipFile(E / "power/pulses" / (name + ".zip")) as archive:
            pairs = csv.DictReader(io.StringIO(archive.read("pairs.csv").decode()))
            cuts = short = guarded = core = 0
            for row in pairs:
                start = int(row["tick"]) * dt
                nxt = int(row["next"]) * dt
                end = start + float(row["end_ns"])
                cuts += int(row["cut"]) and 7e6 <= end - origin_ns < 8e6
                if 24e6 < start - origin_ns < nxt - origin_ns < 29e6 and nxt - start < 1000:
                    short += 1
                    guarded += start > float(d["guard_us"]) * 1000
                    core += d["model"] == "stateful" and bool(int(row["state"]) & 16)
            observed = cuts, short, guarded, core
            expected = tuple(int(float(d[k] or 0)) for k in ("write_cuts", "sub_1us", "post_guard", "core_on"))
            check(observed == expected, (name, observed, expected))
            print(name, "write cuts, short, after guard, with CORE", observed)


def margins():
    print("Proposed LM76002-Q1 divider sensitivity, V")
    print("typical PWM", 1.006 * 4.99, "with illustrative +2% offset", 1.006 * 4.99 * 1.02)
    lower = (4.9005 - .987) / (.987 / (10000 * 1.001) - 60e-9) / .999
    upper = (5.0995 / 1.02 - 1.006) / (1.006 / (10000 * .999) + 60e-9) / 1.001
    print("Top resistor bounds, ohms, worst low PWM ≥", lower, "illustrative auto ≤", upper)
    print("Ideal nominal boundary at 14 V, mA", 1000 * 5 * (1 - 5 / 14) / (2 * 18e-6 * 500e3))
    for cap in (680, 816, 1432.08):
        spares = [float(x["spare_ms"]) for x in table(E / "power/discharge-HOLD.csv")
                  if float(x["bulk_uF"]) == cap]
        print("C206", cap, "uF. Min ms spare", min(spares), "misses", sum(x < 0 for x in spares), "/", len(spares))
    original = [x for x in table(E.parent / "E912/checks/power/FMR-cycles.csv")
                if float(x["on_s"]) == 300 and float(x["off_s"]) == 1800]
    print("First retention misses", sum(x["retained_first"] == "False" for x in original), "/", len(original))
    # Uniform additional drain during both charging and storage, unlike off-only leakage.
    cap, r, esr, rtc, board = .2961, 189.6, .60, 45e-6, 10e-6
    charged_fraction = 1 - exp(-298 / (r * cap))
    max_drain = (3.42 * charged_fraction - rtc * 103.3 - 2.05) / (r * charged_fraction + 1800 / cap + esr)
    print("Candidate capacitor leakage sensitivity at lower capacitance, uA", (max_drain - rtc - board) * 1e6)


def gap():
    # Reuse the same synthetic card family and decoder as the published positive test.
    sys.path.insert(0, str(E / "tools"))
    from gap_test import generate, run
    with tempfile.TemporaryDirectory() as scratch:
        dest = Path(scratch)
        source, out, plan = dest / "card", dest / "out", dest / "trip.json"
        source.mkdir()
        generate(source)
        run(source.glob("*.GR1"), out, 100)
        manifest = json.loads((out / "trip-template.json").read_text())
        base = json.loads((E / "checks/synthetic-gap-HOLD.json").read_text())
        manifest.update(trip=base["trip"], unit=base["unit"])
        first, second = manifest["sessions"]
        for session in (first, second):
            session["trip"] = base["trip"]
        plan.write_text(json.dumps(manifest))
        def probe(start, end):
            return subprocess.run([sys.executable, "-B", str(E / "operator/gap.py"), str(source),
                                   str(plan), "--unit", base["unit"], "--before", first["boot"],
                                   "--after", second["boot"], "--edge-us", "100", "--utc-start",
                                   str(start), "--utc-end", str(end)], text=True, capture_output=True, timeout=30)
        valid = probe(1797206421500000, 1797206421700000)
        check(valid.returncode == 0, valid.stderr)
        witness = json.loads(valid.stdout)["gap"]["first_verified"]
        boot = witness["utc_us"] - witness["boot_us"]
        check(boot == 1797206422000000, "Changed boot epoch, re-evaluate fixture")
        early = probe(1797206421000000, 1797206421700000)
        check(early.returncode != 0, "Existing out-of-window rejection failed")
        invalid = probe(1797206428700000, 1797206429200000)
        print("Inferred restart epoch in us", boot, "invalid outage starts 6.7 s later")
        if invalid.returncode == 0:
            check(json.loads(invalid.stdout)["gap"] == base["intervals"][0], "Unexpected CLI response")
            print("FAIL. The gap checker accepted an impossible reset attribution in review-only mode.")
            return 1
        print("Invalid attribution refused. Confirm the reason in stderr.", invalid.stderr[-360:])
        return 0


if __name__ == "__main__":
    check(E.exists(), "Run from the repository root with the reviewed E9.16 files present")
    print("HEAD", subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
    pulses()
    margins()
    sys.exit(gap())
