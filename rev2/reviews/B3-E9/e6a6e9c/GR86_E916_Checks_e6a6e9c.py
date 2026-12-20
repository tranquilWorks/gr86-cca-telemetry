"""Independent offline review of the GR86 e6a6e9c E9.16 qualification record.

Run python3 -B /path/to/this.py from the root of the trusted project checkout.
Add --fixtures to run discarded synthetic CLI challenges using project tools.
No hardware, supplier access or changes to the repository. This is a baseline
reproducer, not a release test. Exit 1 means at least one finding reproduced.
A traceback means a mismatch or test setup error. Requires Python 3.11+ and,
for --fixtures, the same tools as E916 bench.py sequence and gate_test.py.
"""
from pathlib import Path
import argparse
import csv
import io
import math
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
ROOT = Path.cwd()
E = ROOT / "rev2/qualification/E916"
T = E / "tools"
CHARGE = E / "power/charge"
TREE = "ad009727fb0bfd46efc80de2678464ca8cef4569"


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def pulses():
    with (CHARGE / "timing-HOLD.csv").open(newline="") as stream:
        summary = list(csv.DictReader(stream))
    require(len(summary) == 10, "Expected ten additional runs")
    for case in summary:
        tag = case["case"]
        dt = float(case["dt_ns"])
        origin = float(case["origin_us"]) * 1000
        guard = float(case["guard_us"]) * 1000
        ends = complete = limited = shorts = post = core = 0
        with zipfile.ZipFile(CHARGE / "pulses" / (tag + ".zip")) as z:
            with z.open("pairs.csv") as raw:
                for row in csv.DictReader(io.TextIOWrapper(raw)):
                    a = int(row["tick"]) * dt
                    b = int(row["next"]) * dt
                    cut = int(row["cut"])
                    if 7e6 <= a + float(row["end_ns"]) - origin < 8e6:
                        ends += cut
                    if 7e6 <= a - origin < b - origin < 8e6:
                        complete += 1
                        limited += cut
                    if 24e6 < a - origin < b - origin < 29e6 and b - a < 1000:
                        shorts += 1
                        post += a > guard
                        core += bool(int(row["state"]) & 16)
        observed = ends, complete, shorts, post, core
        reported = tuple(int(float(case[k])) for k in
                         ("write_cuts","write_periods","sub_1us","post_guard","core_on"))
        require(observed == reported, (tag, observed, reported))
        print(f"{tag:9} early ends {ends:3}, limited pairs {limited}/{complete}, "
              f"sub-1us {shorts}, after guard {post}, CORE high {core}")
        if tag == "issued":
            require((ends, limited, complete) == (189, 187, 566), "write recount")


def sensitivity():
    # Response about a settled DC operating point with fixed leakage.
    # dVcap/dt = slope * Rb/(Rb+Rs) * (1-exp(-t/tau)).
    print("C206 hypothetical 1 mV rise in 1 ms during traffic, no measurement error")
    rs, rb, time = .33, 997.5, .001
    for uf in (544, 680, 816):
        tau = (rs * rb / (rs + rb)) * uf * 1e-6
        gain = tau / (rs * time) * (-math.expm1(-time/tau))
        print(f"  {uf} uF, end charging {gain:.4f} mA, "
              f"0.5 mA reached by {0.5/gain:.4f} mV in 1 ms")
    for bleed in (990, 997.5):
        # Alternative budget replacing 0.5 mA leakage allowance by 428.4 + 11 uA.
        room = 5000 - 3.46e6 / bleed - 428.4 - 11 - 500 - 500
        print(f"  {bleed:g} ohm, 5 mA allocation spare {room:.2f} uA, "
              f"double C206 leakage {room-428.4:.2f} uA")


def edited(source, old, new):
    require(source.count(old) == 1, "Fixture anchor mismatch")
    return source.replace(old, new)


def discarded_fixtures():
    # Only the generated dry test fixtures are varied. Real validators stay intact.
    sys.path.insert(0, str(T))
    import bench
    stage = bench.stage_code
    staged = []

    def challenge(path):
        stage(path)
        tmp = (path / "dry_unit.py").resolve()
        require(not tmp.is_relative_to(ROOT) and not tmp.samefile(T / "dry_unit.py"),
                "Expected an isolated temporary fixture outside checkout")
        anchor = '        name=f"{family:08X}.GR1"'
        extra = '''        if key == "A":
            add(b"GC1",3155000,64,0,0)
        if key == "B":
            add(b"GC1",60000000,64,0,0)
'''
        tmp.write_text(edited(tmp.read_text(), anchor, extra + anchor))
        staged.append(True)

    bench.stage_code = challenge
    try:
        bench.scope["main"](["sequence"])
    except SystemExit as end:
        require(end.code in (0, None), "Unexpected staged test exit")
    finally:
        bench.stage_code = stage
    require(staged, "No temporary fixture staged")
    print("FINDING. Out-of-window synthetic CAN samples survived staged sequence review.", flush=True)
    test_path = T / "gate_test.py"
    text = test_path.read_text()
    old = r'''            raw.write_bytes(b"\xff"*((mb<<20)-1))
            cmd("preflight",*opt,why="full dump length")'''
    new = r'''            raw.write_bytes(b"\x00" + b"\xff"*((mb<<20)-2))
            cap.write_bytes(encode(dict(acquisition,initial_sha256=sha256(raw.read_bytes()).hexdigest())))
            cmd("preflight",*opt,why="full dump length")
            check(not list(folder.glob(k+"-quarantine*")), "partial read quarantined")
            cap.write_bytes(encode(acquisition))'''
    program = edited(text, old, new)
    subprocess.run([sys.executable, "-B", "-c",
                    "__file__=" + repr(str(test_path)) + "\n" + program], cwd=T, check=True)
    print("FINDING. Same request reached pack after partial nonblank first reads on both targets.")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--fixtures", action="store_true")
    args = options.parse_args()
    require(__debug__, "Disable optimization")
    tree = subprocess.check_output(["git","rev-parse","HEAD:rev2/qualification/E916"], text=True)
    require(tree.strip() == TREE, "Wrong E9.16 tree")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=E, check=True)
    pulses()
    sensitivity()
    print("FINDING. Recurrent limiting during the issued 14 V write simulation.", flush=True)
    if args.fixtures:
        discarded_fixtures()
    sys.exit(1)
