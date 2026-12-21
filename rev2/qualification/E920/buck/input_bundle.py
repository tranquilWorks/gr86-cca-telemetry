"""Independent ngspice challenges with a bounded process budget."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys


STUDIES = (
    ("restore",),
    ("restore", "fresh"),
    ("display",),
    ("display", "limit"),
    ("barrier",),
    ("condition",),
    ("keyed",),
    ("guard",),
    ("slew",),
    ("protected",),
    ("uvbranch",),
    ("barrier", "long"),
    ("bodies",),
)


def launch(case):
    name = case[-1]
    script = Path(__file__).with_name("input_" + case[0] + ".py")
    target = Path(sys.argv[1]).resolve()
    log = target / ("run-" + name + ".log")
    args = [os.environ["CAM"], "-B", "-u", script, target, target / ("run-" + name), *case[1:]]
    if os.environ.get('E920_DEEP_STAGE'):
        driver = script.resolve().parents[1]/'thermal/staged.py'
        args = [sys.executable, '-B', driver, '--step', name, target, *args]
    print("Inlet control started", name, flush=True)
    with log.open("x") as output:
        ret = subprocess.run(args, stdout=output, stderr=subprocess.STDOUT, env=dict(os.environ, SD_JOBS="1"))
    if ret.returncode:
        print(log.read_text(errors="replace")[-3000:], file=sys.stderr, flush=True)
        ret.check_returncode()
    print("Inlet control verified", name, flush=True)


if __name__ == "__main__":
    jobs = int(os.environ.get("SD_JOBS", "1"))
    if not 1 <= jobs <= 4:
        raise ValueError("worker bound")
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tuple(pool.map(launch, STUDIES))
