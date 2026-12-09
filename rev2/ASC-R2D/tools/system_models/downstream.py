"""Exercise the fitted downstream power network across explicit input and component sensitivities."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def run(work, ngspice, *, focus=False, cap_uF=22, trim_ohm=60.4):
    template = (HERE / "downstream.inc").read_text()
    cold = dict(ref3=.985, fbscale=.997, lscale=.64, dcrscale=1.5, ceramic=.5, bulk=.8,
                esr=.06, soft3=.0024, gain3=7.2, trip=3.11605, resetdelay=.42, rsource=.15)
    fast = dict(ref3=1.015, fbscale=1.003, lscale=1.2, dcrscale=1, ceramic=1.2, bulk=1.2,
                esr=.01, soft3=.001, gain3=21.6, trip=3.02395, resetdelay=.18, rsource=.03)
    typ = dict(ref3=1, fbscale=1, lscale=1, dcrscale=1, ceramic=1, bulk=1, esr=.025,
               soft3=.0016, gain3=14.4, trip=3.07, resetdelay=.30, rsource=.08)

    def one(case):
        (label, params), rail, trip, hyst_frac, delay = case
        folder = work / f"cascade-{label}-{rail}-{trip}-{hyst_frac}-{delay}"
        folder.mkdir()
        shutil.copyfile(HERE / "averaged-buck.lib", folder / "averaged-buck.lib")
        header, network = template.split("\n", 1)
        line = ".param " + " ".join(f"{key}={value}" for key,value in dict(params,rail=rail,trip=trip,hyst=trip*hyst_frac,resetdelay=delay,load_cap_u=cap_uF,trim_ohm=trim_ohm).items())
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
                                           and data["normal_en_min"] > .75*data["normal_rail_max"]
                                           and data["normal_reset_low_s"] < 1e-9
                                           and data["off_ready"] < .1 and data["ready_after"] > .9)
        data.update(trip_V=trip, hysteresis_fraction=hyst_frac, delay_s=delay, load_decoupler_uF=cap_uF,trim_ohm=trim_ohm)
        return folder.name, data

    cases = product((("slow",cold),("fast",fast),("nominal",typ)), (4.90,5.10),
                    (3.02395,3.11605), (.005,.01,.015), (.18,.42))
    if focus:
        cases = [(("slow",cold),4.78,3.11605,.01,.42)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(one, cases))
