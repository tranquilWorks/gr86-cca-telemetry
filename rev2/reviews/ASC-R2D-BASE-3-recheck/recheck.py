"""Replay the c6b4b31 station review in a temporary directory. No hardware."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent / "ASC-R2D-U121-E4-native/base-logger/base-3-follow-up"
PYTHON = sys.executable
GAPS = {"test_esp_en_escapes_reset", "test_no_reset_at_sustained_undervoltage",
        "test_impossible_mount_after_reset"}


def extract(path, digest, dest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Expected the reviewed c6b4b31 package for {path.name}")
    with ZipFile(path) as z:
        z.extractall(dest)


def replay(base, tmp):
    station, crank = tmp / "station", tmp / "crank"
    extract(base / "H2-service-station.zip",
            "0a1e552fb7239636551111f641a9c8488e630dd5cb924bd9d724f91d8674b2ef", station)
    extract(base / "crank-replays.zip",
            "47f893f1ceca89212e4a15a88c2cd46be9204b5049b5dd19d2aed7dfc83660cc", crank)

    def run(*args, expect=0):
        p = subprocess.run(args, cwd=station, text=True, capture_output=True)
        if p.returncode != expect:
            raise RuntimeError(f"{args} returned {p.returncode}\n{p.stdout}\n{p.stderr}")
        return p

    s = crank / "synthetic"
    capture = [PYTHON, "tools/crank_capture.py", s/"spec.json", s/"scope.csv", s/"bus.csv",
               s/"before/00000001.GR1", s/"card/00000001.GR1",
               s/"card/00000002.GR1", s/"card/00000003.GR1"]
    run(*capture, tmp/"before.json")
    if json.loads((tmp/"before.json").read_text()) != json.loads((s/"expected.json").read_text()):
        raise ValueError("Baseline CLI result differs from the reviewed archive")
    print("Original CLI matches the archived synthetic report")
    patch = HERE / "station.patch"
    run("git", "apply", "--exclude=tools/crank_capture.py", patch)
    failures = run(PYTHON, "tools/test_crank_capture.py", expect=1).stderr
    if (set(re.findall(r"^FAIL: (\w+)", failures, re.M)) != GAPS or
            failures.count("ValueError not raised") != 3 or "FAILED (failures=3)" not in failures):
        raise ValueError(failures)
    print("Reproduced all three false passes on the shipped analyzer")
    run("git", "apply", "--include=tools/crank_capture.py", patch)
    for test in sorted((station/"tools").glob("test_*.py")):
        run(PYTHON, test)
        print(f"PASS {test.name}")
    run(PYTHON, crank/"review/test_reducer_gap.py", station)
    if "New header outside measured startup" not in run(*capture, tmp/"old.json", expect=1).stderr:
        raise ValueError("Wrong disposition for the archived 5 ms mount")
    print("PASS prior rail faults and rejection of the archived early header")
    # Exercise the corrected fixture via the actual station command and
    # require the on-disk report to agree with the in-process analysis.
    sys.path.insert(0, str(station/"tools"))
    from test_crank_capture import Crank
    fixture = Crank()
    try:
        fixture.setUp()
        with fixture.active.open("ab") as f:
            f.write(b"part")
        expected = fixture.analyze()
        output = tmp/"after.json"
        run(PYTHON, "tools/crank_capture.py", fixture.config, fixture.trace, fixture.bus,
            fixture.saved, fixture.closed, fixture.active, fixture.new, output)
        result = json.loads(output.read_text())
        if (result != expected or result["interrupted"]["observed_torn_tail_bytes"] != 4
                or abs(result["header_scope_s"] - 1.110) > 1e-6):
            raise ValueError("Corrected fixture mismatch")
        print("PASS revised boot fixture via CLI, 1.110 s header and four torn bytes")
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        replay(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT, Path(tmp).resolve())
