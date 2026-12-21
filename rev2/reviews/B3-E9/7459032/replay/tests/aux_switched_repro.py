#!/usr/bin/env python3
"""Run from rev2/qualification/E919 on trusted commit 7459032 with Python 3.11 and GNU C++17.
Exit zero reproduces the historical control and counterexamples, including failed margins.
Only the checked-in solver and data are used. Outputs go to a private temporary directory.
"""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

def main():
    sys.dont_write_bytecode = True
    src = Path.cwd() / "auxiliary"
    if not (src / "pcmc.cpp").is_file():
        raise SystemExit("Run in rev2/qualification/E919")
    sys.path.insert(0, str(src))
    from experiment import trial, margins
    cases = [
        # Clock kHz, effective SD bank uF, phase, L uH, R153 ohm, C170 pF, high margin mV
        (440., 8., .05, 4.352, .092, 323.4, .44250),
        (360., 8., .05, 4.352, .092, 323.4, -.95873),
        (440., 12., .05, 4.352, .092, 323.4, 1.34224),
        (360., 12., .05, 4.352, .092, 323.4, -.02378),
        (360., 12., .50, 4.352, .092, 323.4, -.10920),
        (360., 8., .50, 5.440, .100, 323.4, -.04756),
        (360., 12., .50, 5.440, .100, 323.4, .87319),
        # Hypothetical 270 pF at minus 2% for the same 12 uF model challenge.
        (360., 12., .50, 4.352, .092, 264.6, -.25549),
    ]
    data = []
    lines = []
    for n, (freq, card, phase, coil, link, cff, expected) in enumerate(cases):
        cfg, line = trial(f"X{n}", temperature=-40, level=1, vin=5.10, freq=freq, L=coil,
                          esr=.010, esl=.00025, link=link, cs=40., cb=38., card=card,
                          cff=cff, phase=phase, edge=.1, kind="simultaneous", pulses=1,
                          hold=1000., dt=.0025)
        data.append((cfg, expected))
        lines.append(line)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "in").write_text("\n".join(lines) + "\n")
        subprocess.run(["g++", "-std=c++17", "-O3", "-ffp-contract=off", str(src / "pcmc.cpp"),
                        "-o", "sim"], cwd=d, check=True, timeout=90)
        subprocess.run(["./sim", "in", "out", "trace"], cwd=d, check=True, timeout=90)
        with (d / "out").open() as f:
            records = list(csv.DictReader(f))
    print("f_kHz,SD_uF,phase_fraction,L_uH,R153_mOhm,Cff_pF,source_hi_V,upper_guard_mV,screen")
    for (cfg, expected), obs in zip(data, records, strict=True):
        if obs.pop("id") != cfg["id"]:
            raise SystemExit("Stimulus and response IDs differ")
        cfg.update({k:float(v) for k,v in obs.items()})
        result = margins(cfg)
        guard = result["upper_guard_mV"]
        ok = result["rail_screen"]
        print(*(cfg[k] for k in ("f_kHz", "SD_uF", "phase_fraction", "L_uH", "R153_mOhm",
                                "Cff_pF", "source_hi")), f"{guard:.6f}", ok, sep=",")
        if not (abs(guard - expected) < .0005 and ok == (expected >= 0.)):
            raise SystemExit("Historical model outcome changed")
    print("Reproduced E9.19 model misses against 3.460 V less 5 mV. Hardware remains untested.")

if __name__ == "__main__":
    main()
