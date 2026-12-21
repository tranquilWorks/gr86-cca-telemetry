#!/usr/bin/env python3
"""Reproduce E9.19 U151 loop findings on 74590327284b6c1cb43ce57abe78d63b55b50256.

Run python3 -B /path/to/aux_repro.py from rev2/qualification/E919.
This is a historical witness. Exit zero requires the stated misses and controls.
All calculations are in memory, using the checked-in proxy model on a trusted checkout.
"""
import sys
from pathlib import Path

def main():
    sys.dont_write_bytecode = True
    here = Path.cwd() / "auxiliary"
    if not (here / "frequency.py").is_file():
        raise SystemExit("Run in rev2/qualification/E919")
    sys.path.insert(0, str(here))
    from frequency import linearize, trial
    # Hold reference sign, gain, copper, ESR, ESL, clock and capacitance fixed.
    # First row reconstructs the published rounded minimum on the finer grid.
    rows = [
        # Vin, L151, total switched C, C170, expected minimum GM in dB
        (4.55, 8.16, 34.476, 336.6, 6.0735),
        (4.55, 8.16, 12.000, 336.6, 6.0892),
        (4.55, 6.80, 12.000, 336.6, 5.8738),
        (4.55, 6.80, 12.000, 330.0, 5.9225),
        (4.55, 5.44, 12.000, 336.6, 5.7247),
        (4.67, 5.44, 12.000, 336.6, 5.9827),
        (4.67, 5.44, 34.476, 336.6, 5.9781),
        # Hypothetical 270 pF + 2% only. This cannot qualify a BOM change.
        (4.55, 5.44, 34.476, 275.4, 6.2272),
    ]
    print("Vin_V,L151_uH,Csd_uF,C170_pF,gain_dB,phase_deg,model_screen")
    for vin, coil, card, cff, expected in rows:
        cfg, _ = trial("audit", temperature=125, level=1, link=.108, freq=360.,
                       esr=.001, esl=.00025, cs=40., cb=38., vin=vin, L=coil,
                       card=card, cff=cff)
        result, _ = linearize(cfg, .6586, 2800)
        gm, pm = result["gain_margin_dB"], result["phase_margin_deg"]
        ok = result["screen"]
        print(f"{vin},{coil},{card},{cff},{gm:.6f},{pm:.3f},{ok}")
        if not (abs(gm - expected) < .0005 and pm >= 45 and ok == (expected >= 6)):
            raise SystemExit("Historical model outcome changed")
    print("Reproduced E9.19 loop misses. No physical or manufacturing acceptance.")

if __name__ == "__main__":
    main()
