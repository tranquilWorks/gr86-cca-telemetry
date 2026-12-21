"""Recheck selected AC and switched extrema at alternate R183 and C177 values."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from csv import DictReader
from itertools import product
from tempfile import TemporaryDirectory

from b_sweep import deck,digest,require,table,HERE
from crossed import batches
import switching as s

DYNAMIC=("low_mV","high_mV","lower_guard_mV","upper_guard_mV","unity_recovery_mV")
LOOP=("phase_reserve_deg","gain_reserve_dB")
OPTIONS=list(product((16500.,17400.,18200.,19100.,20000.),(1500.,1800.,2200.)))


def select(ac):
    tag="ac" if ac else "step"
    options=deck(ac)
    with (HERE/("forced-"+tag+"-extrema-HOLD.csv")).open() as f:
        records=list(DictReader(f))
    # Include every witnessed old 16.5 k failure and new signed extrema.
    ids={r["id"] for r in records if r["family"]=="R183-16k5" and r["metric"]=="FAIL"}
    for k in LOOP if ac else DYNAMIC:
        ordered=sorted((r for r in records if r["required"]=="True" and r["metric"]==k),
                       key=lambda r:float(r[k]))
        ids.update(r["id"] for r in ordered[:4])
    return [(key,options[key][2]) for key in sorted(ids)]


def adjust(samples,resistance,capacitance):
    for key,config in samples:
        old=config.get("setting",s.FITTED)
        base=16500. if key.endswith("P") else s.FITTED[0]
        values=(old[0]*resistance/base,old[1]*capacitance/s.FITTED[1],*old[2:])
        yield key,config|dict(setting=values,age=.002)


def solve(jobs):
    rows=[]
    dynamic,ac=select(False),select(True)
    with ProcessPoolExecutor(jobs) as pool,TemporaryDirectory() as tmp:
        exe=s.build(tmp,s.pulsed())
        for rc,cc in OPTIONS:
            tests=adjust(dynamic,rc,cc)
            time=[r for part in pool.map(s.compile_and_run,((exe,q) for q in batches(tests,4))) for r in part]
            loop=list(pool.map(s.characterize,adjust(ac,rc,cc)))
            row=dict(R183_ohm=rc,C177_pF=cc,drift_ppm=2000.)
            for tag,sub,flag,metrics in (("step",time,"all_pads",DYNAMIC),("ac",loop,"ac",LOOP)):
                row[tag+"_sha256"]=digest(sub)
                row[tag+"_count"]=len(sub)
                row[tag+"_misses"]=sum(not r[flag] for r in sub)
                for k in metrics:
                    low=min(sub,key=lambda z:z[k])
                    row[k]=low[k]
                    row[k+"_case"]=low["id"]
            rows.append(row)
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    ap.add_argument("--write",action="store_true")
    ap.add_argument("--readback",action="store_true")
    args=ap.parse_args()
    if not args.readback:
        table("retune",solve(args.jobs),args.write)
    else:
        require(not args.write,"readback")
    with (HERE/"retune-HOLD.csv").open() as f:
        rows=list(DictReader(f))
    require([(float(r["R183_ohm"]),float(r["C177_pF"])) for r in rows]==OPTIONS,"compensation grid")
    sizes={k:len(select(flag)) for k,flag in (("step",False),("ac",True))}
    require(all(int(r[k+"_count"])==n for k,n in sizes.items() for r in rows),"coverage")
    fitted=rows[OPTIONS.index(s.FITTED[:2])]
    old=rows[OPTIONS.index((16500.,1800.))]
    require(int(old["step_misses"])>0 and int(fitted["ac_misses"])==int(fitted["step_misses"])==0 and
            min(float(fitted[k]) for k in LOOP+DYNAMIC)>0,"joint recovery")
    print("Compensation recheck",sizes,"prior misses",old["step_misses"],
          "selected low/high mV",fitted["low_mV"],fitted["high_mV"])


if __name__=="__main__":
    main()
