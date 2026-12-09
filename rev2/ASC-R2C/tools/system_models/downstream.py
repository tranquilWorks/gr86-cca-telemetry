"""Exercise the fitted downstream power network across explicit input and component sensitivities."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def run(work, ngspice):
    template = (HERE / "downstream.inc").read_text()
    cold = dict(ref3=.985, fbscale=.997, lscale=.64, dcrscale=1.5, ceramic=.5, bulk=.8,
                esr=.06, soft3=.0024, gain3=7.2, trip=3.091, resetdelay=.42, rsource=.15)
    fast = dict(ref3=1.015, fbscale=1.003, lscale=1.2, dcrscale=1, ceramic=1.2, bulk=1.2,
                esr=.01, soft3=.001, gain3=21.6, trip=3.047, resetdelay=.18, rsource=.03)
    typ = dict(ref3=1, fbscale=1, lscale=1, dcrscale=1, ceramic=1, bulk=1, esr=.025,
               soft3=.0016, gain3=14.4, trip=3.07, resetdelay=.30, rsource=.08)

    def one(case):
        (label, params), rail = case
        folder = work / f"cascade-{label}-{rail}"
        folder.mkdir()
        shutil.copyfile(HERE / "averaged-buck.lib", folder / "averaged-buck.lib")
        header, network = template.split("\n", 1)
        line = ".param " + " ".join(f"{key}={value}" for key,value in dict(params,rail=rail).items())
        (folder / "case.cir").write_text(header + "\n" + line + "\n" + network)
        proc = subprocess.run([ngspice, "-b", "case.cir"], cwd=folder, text=True, capture_output=True)
        log = proc.stdout + proc.stderr
        (folder / "spice.log").write_text(log)
        proc.check_returncode()
        names = re.findall(r"^\.meas tran (\w+)", network, re.M)
        data = {key: float(v) for key,v in re.findall(r"^(\w+)\s*=\s*([-+\d.eE]+)",log,re.M) if key in names}
        if set(data) != set(names) or "aborted" in log.lower():
            raise ValueError(f"Missing cascade measurements in {folder}: {set(names)-data.keys()}")
        data["rail_window_and_restart"] = (data["load_min"] >= 3.0 and data["release_max"] <= 3.6
                                           and .94 < data["second_ready"] < 1.48 and data["ready_after"] > .9)
        return folder.name, data

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(one, product((("slow",cold),("fast",fast),("nominal",typ)), (4.78,5.0,5.18))))
