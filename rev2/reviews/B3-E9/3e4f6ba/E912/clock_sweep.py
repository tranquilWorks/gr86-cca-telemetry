#!/usr/bin/env python3
"""Extra clock, load and capacitor challenges on the issued solver.

Pass two absolute paths, a new scratch directory and the board directory
from a clean E912 run. Use the CAM interpreter listed in VERIFICATION.md.
The stimuli and readback are independent. The switching kernel is shared.
"""
import hashlib
from itertools import product
import math
import os
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parents[4] / "qualification/E912"
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
os.environ.setdefault("JOBS", "2")
sys.path.insert(0, str(HOME / "tools"))


def radical(index, base):
    result, scale = 0., 1.
    while index:
        index, digit = divmod(index, base)
        scale /= base
        result += digit*scale
    return result


def cases():
    """Two searches around the former ripple and overvoltage failures, then loaded recovery."""
    for k in range(1,769):
        a,b,c,d,e,f,g,h,i,j,l,m,n = (
            radical(k,r) for r in (2,3,5,7,11,13,17,19,23,29,31,37,41))
        amp = (.99, .93, .839142, .918815)[k % 4]
        pf = "reactive" if m < .5 else "fast"
        # Test non-grid frequencies and phase shifts near the original controls.
        rate = 360000+int(80000*a)
        v = 4.55+.55*b
        ns = 10+40*c
        ratio = .35+.30*d
        esr,esl = 1.,.5
        slope = (.15,.35,.55,.75,1.)[int(5*l)]
        if k<=384:
            line = 1457 if k<=288 else 1328
            suite,corner = "uvlo","hot"
            cf = .20+.15*e
            if k<=144:
                rate,ns,v,amp = 360000+int(5000*a),50.,5.1,.99
                ratio = .40
                slope = .75
                pf = "fast"
                cf = .235+.03*e
            r = 48. if k<=144 else round(6.+42.*n,4)
            trace = f"foil@{r}@10.35@{slope}@0.5"
        elif k<=640:
            line = 230 if k<=544 else 231
            suite,corner = "timing","fast"
            cf = ((.20+.15*e),(.35+.4*e),(1.+.56*e))[int(3*j)]
            r = 6. if k<=544 else round(6.+42.*n,4)
            trace = f"foil@{r}@10.35@{slope}@0.5"
        else:
            line,suite,corner = 2488,"main","hot"
            cf = .20+.40*e
            trace = "highL" if l<.5 else "hot"
            pf = "dry" if m<.5 else "quiet"
            esr,esl = 5.+3.*j, 2.+n
        row = dict(suite=suite, line=line, corner=corner, pwm=(rate,v,ns,f),
                   flip=k<=144 or (k<=384 and i<.50))
        yield row,trace,2.5,esr,esl,ratio,pf,.8,1000.*g,amp,10.+90.*h,cf


def screen(sample):
    return dict(low_V=min(sample["lo"+port] for port in "PAST"),
                high_V=max(sample["hi"+port] for port in "PAST"),
                ripple_mV=sample["ripple_mV"], GPS_V=sample["loG"],
                U151_V=sample["loX"], U151_window_V=sample["dcXmin"],
                U152_V=sample["loY"], off_ns=sample["regulated_off_slack_ns"])


def check(flag, detail):
    if not flag:
        raise ValueError(detail)


def run():
    work, board = map(Path, sys.argv[1:])
    check(work.is_absolute() and board.is_absolute() and not work.exists() and
          not work.resolve().is_relative_to(HOME.parents[2]), "use a new directory outside the checkout")
    for file,sha in (("evidence/board.json","f695f05fa4dc72a38a3f147166dbff62abd1370ad9daaf54afb6f78ef602256d"),
                     ("geometry.json","e299068a23a8eafdb48bc2d20c1a28d3126dd373773d7cbd960deb5a7ef36083")):
        check(hashlib.sha256((board/file).read_bytes()).hexdigest()==sha, file)
    import power
    power.prepare(work)
    import split_pair as model
    from results import table, output, pack
    base = list(cases())
    check(len(base)==len(set(map(str,base)))==768,"stimuli")
    test = model.exercise(base)
    picks = {}
    for key in screen(test[0]):
        select = max if key == "high_V" else min
        k = select(range(len(test)), key=lambda k:screen(test[k])[key])
        picks[key] = k
    for k,row in enumerate(test):
        row.update(sample=k+1)
    table(work/"results/initial.csv",test)
    ids = list(product(sorted(set(picks.values())),(1.25,.625,.3125)))
    extra = model.exercise([(*base[k][:2],h,*base[k][3:]) for k,h in ids])
    for (k,h),row in zip(ids,extra,strict=True):
        check(row["dt_ns"]==h, k)
        row.update(sample=k+1)
    records = test+extra
    for r in records:
        r["faults"]=" ".join(model.judge(r))
    table(work/"results/extra.csv",records)
    pack(work/"results/extra.csv",work/"extra.csv.gz")
    summary = dict(original=len(test), refined=len(extra), limits={}, paired={},
                   faults=sum(bool(r["faults"]) for r in records))
    for key,k in picks.items():
        select = max if key == "high_V" else min
        limiting = select(records,key=lambda r:screen(r)[key])
        summary["limits"][key] = dict(sample=limiting["sample"], dt_ns=limiting["dt_ns"],
                                       value=screen(limiting)[key])
        summary["paired"][key] = dict(sample=k+1, values=[screen(r)[key] for r in records if r["sample"]==k+1])
    output(work/"extra.json",summary)
    print(summary,flush=True)
    for r in records:
        v = screen(r)
        check(not r["faults"] and r["installed"] and r["expected"] and r["pass"] and
              all(math.isfinite(x) for x in v.values()) and
              4.9005<=v["low_V"]<=v["high_V"]<=5.0995 and v["ripple_mV"]>=13. and
              v["GPS_V"]>=4.83 and 3.53<=v["U151_V"]<=r["hiX"]<=35.97 and
              v["U151_window_V"]>=4.58 and 3.53<=v["U152_V"]<=r["hiY"]<=5.67 and
              v["off_ns"]>=-.0001 and r["short_ns"]>=1001+2*r["dt_ns"],
              (r["sample"],r["dt_ns"],r["faults"],v))


if __name__=="__main__":
    run()
