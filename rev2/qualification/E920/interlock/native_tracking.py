"""Measure U804B tracking under the fitted regulator and completed route matrix."""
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
from tracking import instrument,POLES
from crossed import batches
from switching import cpp,sample,guards,CSMIN,CSMAX,CBMAX,FLO as FMIN,FHI as FMAX
from witness import solve



def grid(aged=False):
    for i,(v,t,L,cf,es,el,dc,card,shift,coords) in enumerate(product(
              (4.55,5.1),(-40,125),(4.352,8.16),(FMIN,FMAX),(.001,.01),(.00025,.002),(-1,1),
              (8.,12.,34.632,34.788),(.05,.5),
              ((CSMIN,38.),(CSMIN,94.848),(CSMIN,CBMAX),(CSMAX,CBMAX),(CSMAX,38.)))):
        cs,cb=coords
        for variant,shape,scale in ((0,"line",.2),(1,"sheet",2.)):
            yield sample(f"V{variant}{i:04d}",t,dc,f=cf,v=v,L=L,bank=card,
                cs=cs,cb=cb,age=.002 if aged else .001,esr=es,esl=el,phase=shift,shape=shape,k=scale,
                copper=.542 if t<0 else 1.1,transfer=True)


def run(work):
    exe,items=work
    rows=solve(exe,items)
    guards(rows)
    return rows


MEASURES=("ref_min","ref_life","ref_raw","ref_cond","ref_severe","legacy","lower_guard_mV","upper_guard_mV",
          "imax","gap","low_mV","high_mV")+tuple(k+str(i) for k in ("lat","off","delta","minimum") for i in range(len(POLES)))


def verify(aged=False):
    key="tracking-extended" if aged else "tracking-native"
    with (BASE/(key+"-HOLD.csv")).open() as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==len(MEASURES)*16 and len(set(r["solver_sha256"] for r in rows))==16 and
           {float(r["f_kHz"]) for r in rows}=={FMIN,FMAX} and
           {r["shape"] for r in rows}=={"line","sheet"} and
           all(float(r["drift_ppm"])==(2000. if aged else 1000.) and int(r["cases"])==640 and r["all_pads"]=="True" for r in rows),"native tracking coverage")
    low=lambda k:min(float(r[k]) for r in rows)
    peak=lambda k:max(float(r[k]) for r in rows)
    print("Native tracking",len(rows),"limits, spare mV",
         [(k,low(k)*1000.) for k in ("ref_min","ref_life","ref_raw","ref_cond")],
         "worst gap mV",peak("gap")*1e3,"peak mA",peak("imax")*1e3)
    for i,rc in enumerate(POLES):
        hold,clear,ref=(low(k+str(i)) for k in ("lat","off","minimum"))
        print("U804B trial tau",rc,"us hold / 300mV isolation / reference / slew",
              hold,clear,ref,peak("delta"+str(i)),flush=True)
        if rc<=4.25:
            require(min(hold,clear,ref-3.11605)>0,("reference RC",rc))
        if rc>=7.50:
            # The earlier 40.2 kΩ branch failed here. Recheck the original
            # negatives independently even if the new margin is positive.
            with (BASE/"controls"/"254"/(key+"-HOLD.csv")).open() as f:
                prior=list(csv.DictReader(f))
            require(len(prior)==len(rows) and min(float(r["off"+str(i)])
                    for r in prior)<0,("lost issue 254 capacitor control",rc))
    require(max(peak("gap"),peak("imax")*.2065)<=.05,"socket loss budget")
    require(low("ref_min")>0 and low("ref_life")>0 and low("ref_raw")>0 and low("ref_severe")<0 and low("legacy")<0,
            "U804B differential margins")
    require(min(low(k) for k in ("low_mV","high_mV","upper_guard_mV","lower_guard_mV"))>0,
            "native limits")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write",action="store_true")
    ap.add_argument("--readback",action="store_true")
    ap.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    ap.add_argument("--extended",action="store_true")
    args=ap.parse_args()
    if args.readback:
        require(not args.write,"no write in readback mode")
        verify(args.extended)
        return
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        src=path/"tracking.cpp"
        exe=path/"tracking"
        src.write_text(instrument(cpp()))
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(src),"-o",exe],check=True)
        with ProcessPoolExecutor(args.jobs) as pool:
            rows=[r for part in pool.map(run,((exe,g) for g in batches(grid(args.extended),16))) for r in part]
    groups=defaultdict(list)
    for r in rows:
        groups[r["shape"],r["SD_uF"],r["f_kHz"]].append(r)
    data=[]
    for key,samples in sorted(groups.items()):
        require(len(samples)==640 and all(r["all_pads"] for r in samples),("routed trial",key))
        digest=sha256()
        for row in samples:
            digest.update((",".join(format(v,".9g") if isinstance(v,float) else str(v)
                                    for v in row.values())+"\n").encode())
        for metric in MEASURES:
            worst=(max if metric in ("imax","gap") or metric.startswith("delta") else min)(samples,key=lambda r:r[metric])
            data.append(dict(metric=metric,cases=len(samples),solver_sha256=digest.hexdigest(),**worst))
    save("tracking-extended" if args.extended else "tracking-native",data,args.write)
    verify(args.extended)


if __name__=="__main__":
    main()
