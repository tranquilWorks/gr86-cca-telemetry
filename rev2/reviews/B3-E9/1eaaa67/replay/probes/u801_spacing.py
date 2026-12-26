"""Reproduce the issue 257 eight-port service cases and separate the two load releases.

From rev2/qualification/E920, run python3 -B /path/to/u801_spacing.py.
Uses Python 3.10+ and g++ with C++17. All writes go to a temporary folder.
This varies the two numerical load groups independently. Their actual timing and
the dynamic card impedance still need measurements. No hardware is exercised.
"""
import csv
import subprocess
import sys
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.dont_write_bytecode = True
home = Path.cwd()
mesh = home / "experiments" / "ten-mesh"
sys.path.insert(0, str(mesh))
import transfer as tr
import switching as s


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def tracks():
    return tuple(float(r["screen_pF"]) for r in read(home / "auxiliary/comp-wire-HOLD.csv"))


# Use the published eight-port command encoder with direct component values.
# Avoid loading the unrelated 17-port geometry, SciPy and CAD dependencies.
model = NS(s=s, tracks=tracks)
narrow = dict(integrator=NS(m=model), routes=NS(m=model), tens=NS(), opening=NS())
seed = dict(sg=1, f=570., L=8.16, age=.002, esr=.001, esl=.00025, phase=.05,
            shape="sheet", k=2., transfer=True)
bias = {int(r["degC"]): float(r["series_uF"])
        for r in read(home / "experiments/bias-HOLD.csv")
        if r["MPN"] == "MCAST32MSB7226KPNA01"
        and float(r["Hz"]) == 100000 and float(r["V"]) == 3.46}


def command(i, temp=25, source=4.84, ohm=.09, shape="middle", dt=.01, extra=0., phase=.05):
    # Reconstruct eight-port allocations directly from the capacitor bias table.
    u = bias[temp] * (1. if temp == 25 else 1.1)
    small = .8 * .85 * .60
    caps = (u + .1*small, u, u, u, u + 6.4*small, u, .80*6.87760634, u + .1*small)
    cmd = seed | dict(temp=temp, copper={25:.78, -40:.542, 125:1.1}[temp],
                      v=source, step=dt, phase=phase)
    if shape == "middle":
        cmd.update(f=750., L=6.80, sg=0, esr=.005, esl=.0007)
    params = dict(case="ceramics", name="room", amp=1., ohm=ohm+.0065,
                  switch=caps[7]+extra, hold=1250., current=.18367, rise=.1)
    with patch.dict(sys.modules, narrow):
        line, meta = tr.command(8, None, "s"+str(round(100*source)), cmd,
                                NS(t=NS(cap=caps, temp=temp)), params, f"8x{i:04d}")
    assert abs(float(line.split()[45])-.230) < 1e-9
    assert abs(float(line.split()[46])-.22793) < 1e-9
    return line, meta


def split_source(code):
    # Keep both rising edges. Until the delayed edge hold that group high.
    # Positive spacing means the 230 mA group unloads first.
    def change(old, new):
        nonlocal code
        assert code.count(old) == 1, old
        code = code.replace(old, new)

    change("bool held=false;", """bool held=false;
        double spacing=stod(name.substr(name.find('#')+1));
        int last=spacing>=0.?2:1;
        spacing=abs(spacing);
        double saved=delta[last];
        bool armed=false;""")
    change("if(!simultaneous)keep_card();", """if(!simultaneous)keep_card();
        if(spacing>0.){base[last]+=delta[last];delta[last]=0.;}""")
    change("double h=min(dt,stop-t);", """if(spacing>0.){
        const double start_fall=first+hold+spacing-edge;
        if(t<start_fall-1.e-9)stop=min(stop,start_fall);
        else if(t<start_fall+edge-1.e-9){
            if(!armed){armed=true; base[last]-=saved;delta[1]=delta[2]=0.;delta[last]=saved;}
            a=clamp((start_fall+edge-t)/edge,0.,1.);
            da=-1./edge;
            stop=min(origin+period,start_fall+edge);
        }
    }
    double h=min(dt,stop-t);""")
    return code


def simulate(folder, code, lines):
    exe = s.build(folder, code)
    (folder/"input").write_text("\n".join(lines)+"\n")
    subprocess.run([exe, "input", "output"], cwd=folder, check=True)
    with (folder/"output").open() as f:
        rows = list(csv.DictReader(f, fieldnames=tr.FIELDS))
    assert [r["id"] for r in rows] == [x.split()[0] for x in lines]
    return [float(r["peak_feed_mA"]) for r in rows]


def main(folder):
    with patch.dict(sys.modules, narrow):
        original = tr.code(8)
    lines, expected = [], []
    for i, r in enumerate(read(mesh/"transfer-service8-HOLD.csv")):
        if r["clears_cap_floors"] != "True":
            continue
        line, meta = command(i, int(r["path_C"]), float(r["source_V"]),
                             float(r["RON_mOhm"])/1000, r["panel"].split("-")[0])
        assert meta["stimulus"] == r["stimulus"], r["id"]
        lines.append(line)
        expected.append(float(r["peak_feed_mA"]))
    peaks = simulate(folder, original, lines)
    assert len(peaks) == 24 and min(peaks) > 244
    assert max(abs(a-b) for a,b in zip(peaks,expected)) < .0001
    print(f"24 matching service stimuli. Peaks {min(peaks):.6f} to {max(peaks):.6f} mA.")

    scenarios = list(product((.010, .005, .0025), ("middle",), (0.,), (.05,),
                             (-25,-15,-1,0,15,25)))
    scenarios += list(product((.010,), ("slow",), (3.12,), (.05,.25,.5,.75), (-25,25)))
    lines = []
    for i, (dt, profile, extra, phase, spacing) in enumerate(scenarios):
        line, _ = command(i, dt=dt, shape=profile, extra=extra, phase=phase)
        lines.append(f"case{i}#{spacing} "+line.split(" ", 1)[1])
    out = simulate(folder, split_source(original), lines)
    print("dt_ns,profile,extra_uF,phase,spacing_us,peak_mA,spare_mA")
    for (dt, profile, extra, phase, spacing), peak in zip(scenarios, out):
        print(f"{1000*dt:g},{profile},{extra},{phase},{spacing},{peak:.6f},{244-peak:+.6f}")
    for k in (0,6,12):
        assert max(abs(a-b) for a,b in zip(out[:6],out[k:k+6])) < .002
        assert max(out[k],out[k+5]) < 244 < min(out[k+1:k+5])
        assert abs(out[k+3]-277.9327) < .002
    assert len(out[18:]) == 8 and min(out[18:]) > 244
    print("HOLD. The simulation reproduced the overcurrent with separated releases.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
