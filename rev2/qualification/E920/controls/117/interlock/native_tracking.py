"""Measure U804B tracking under the new clock and completed route matrix."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
import csv
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from check import BASE,require,save
from tracking import instrument
from crossed import batches
from pickup import cpp,stimulus,guards
from witness import solve
from limits import FMIN,FMAX


def grid():
    for i,(v,t,L,cf,es,el,dc,card,shift,cb) in enumerate(product(
              (4.55,5.1),(-40,125),(4.352,8.16),(FMIN,FMAX),(.001,.01),(.00025,.002),(-1,1),
              (8.,12.,34.476,34.632),(.05,.5),(38.,94.848))):
        opt=dict(temperature=t,vin=v,level=dc,freq=cf,L=L,card=card,
                 cff=323.4,esr=es,esl=el,kind="simultaneous",cb=cb,phase=shift,
                 pulses=1,hold=1000.)
        for variant,shape,scale in ((0,"line",.2),(1,"sheet",2.)):
            info,row=stimulus(f"V{variant}{i:04d}",opt,shape,scale,.542 if t<0 else 1.,
                    .00025*dc,.04,"mesh")
            tokens=row.split()
            start=28+7
            require(abs(float(tokens[start+4])-.0036)<1e-12 and
                    abs(float(tokens[start+7+2])-.228)<1e-12,"distributed load tap order")
            tokens[start+4]=str(float(tokens[start+4])+70.e-6)
            tokens[start+7+2]=str(float(tokens[start+7+2])-70.e-6)
            info["low_A"]+=70e-6
            yield info," ".join(tokens)


def run(work):
    exe,items=work
    rows=solve(exe,items)
    guards(rows)
    return rows


def verify():
    with (BASE/"tracking-native-HOLD.csv").open() as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==160 and len(set(r["solver_sha256"] for r in rows))==16 and
           {float(r["f_kHz"]) for r in rows}=={FMIN,FMAX} and
           {r["shape"] for r in rows}=={"line","sheet"} and
           all(int(r["cases"])==256 and r["all_pads"]=="True" for r in rows),"native tracking coverage")
    low=lambda k:min(float(r[k]) for r in rows)
    peak=lambda k:max(float(r[k]) for r in rows)
    print("Native tracking",len(rows),"limits, spare mV",
         [(k,low(k)*1000.) for k in ("ref_min","ref_life","ref_raw","ref_cond")],
         "worst gap mV",peak("gap")*1e3,"peak mA",peak("imax")*1e3)
    require(max(peak("gap"),peak("imax")*.2065)<=.05,"socket loss budget")
    require(low("ref_min")>0 and low("ref_life")>0 and low("ref_raw")>0 and low("ref_cond")<0,
            "U804B differential margins")
    require(min(low(k) for k in ("low_mV","high_mV","upper_guard_mV","lower_guard_mV"))>0,
            "native limits")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write",action="store_true")
    ap.add_argument("--readback",action="store_true")
    ap.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    args=ap.parse_args()
    if args.readback:
        require(not args.write,"no write in readback mode")
        verify()
        return
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        src=path/"tracking.cpp"
        exe=path/"tracking"
        src.write_text(instrument(cpp()))
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(src),"-o",exe],check=True)
        with ProcessPoolExecutor(args.jobs) as pool:
            rows=[r for part in pool.map(run,((exe,g) for g in batches(grid(),16))) for r in part]
    groups=defaultdict(list)
    for r in rows:
        groups[r["shape"],r["SD_uF"],r["f_kHz"]].append(r)
    data=[]
    for key,samples in sorted(groups.items()):
        require(len(samples)==256 and all(r["all_pads"] for r in samples),("routed trial",key))
        digest=sha256()
        for row in samples:
            digest.update((",".join(format(v,".9g") if isinstance(v,float) else str(v)
                                    for v in row.values())+"\n").encode())
        for metric in ("ref_min","ref_life","ref_raw","ref_cond","lower_guard_mV","upper_guard_mV",
                       "imax","gap","low_mV","high_mV"):
            worst=(max if metric in ("imax","gap") else min)(samples,key=lambda r:r[metric])
            data.append(dict(metric=metric,cases=len(samples),solver_sha256=digest.hexdigest(),**worst))
    save("tracking-native",data,args.write)
    verify()


if __name__=="__main__":
    main()
