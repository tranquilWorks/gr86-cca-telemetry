"""Resolve the two N-channel switching edges with finer time steps and independent leakage.

Use the companion 650 µs gate survey for the long settling checks. Exercise the
first 220 µs here, including the RUN slew, brownout and high-Z cases.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from gates import case,p,n
from results import HOME,table,read,require

for ref,name,gate,drain in (
    ("Q152","DMG2302UKQ-7","3V3_DISCHARGE_GATE","3V3_DISCHARGE_DRAIN"),
    ("Q153","DMN2056U-7","3V3_ENABLE","3V3_DISCHARGE_GATE")):
    require(p[ref]["MPN"]==name and n[ref]=={"1":gate,"2":"GND","3":drain},ref)

def survey():
    # Slow, high-Z, Vth, Cgs, Ciss, load. Split physical ground, gate leakage,
    # EN leakage, pull voltage and passive ratio rather than switching as a unit.
    for i,a in enumerate(((0,0,1.,305,130,100),(1,0,.4,305,130,25),
                           (1,1,1.,2700,1500,100),(0,0,1.,2700,1500,25),
                           (0,1,.4,305,1500,100),(1,0,.4,305,130,100))):
        slow,opened,vg,ciss,tc,ce=a
        for corner,leak,ground,ib in product((-1,1),repeat=4):
            series,lower,up=((-1,1,-1),(1,-1,1),(1,-1,1),(-1,1,-1),
                             (-1,-1,1),(1,1,1))[i]
            spec=(2200,6800,ce,bool(opened),bool(slow),corner,leak,vg,ciss,tc)
            loads=(.050*ground,3.5 if i in (1,2,5) else 4.65,.3 if ib>0 else -.1,10*ib)
            yield spec,(series,lower,up),loads

def run(job):
    k,(spec,tol,loads),step=job
    r=case((*spec,step,*tol),independent=loads,stop=220)
    return dict(id=k,**r,bias_V=loads[1],EN_uA=loads[2],bleed_uA=loads[3])

if __name__=="__main__":
    priors=[r for r in read(HOME/"checks/power/gates.csv") if r["divider_ohm"]=="2200"]
    require(len(priors)==1664 and all(r["passes"]=="True" for r in priors),"gate survey")
    jobs=list(survey())
    with ThreadPoolExecutor(max_workers=int(os.getenv("JOBS","4"))) as pool:
        out=list(pool.map(run,((i,x,step)for i,x in enumerate(jobs) for step in (25,5))))
        fine=out[1::2]
        # Refine the critical edges, both extremes of Q152 drive and the weakest EN.
        picks=set()
        for k,sign in (("overlap_us",-1),("bleed",1),("peak",1),("emax",1),
                       ("endgate",-1),("strong",-1)):
            picks.update(q["id"] for q in sorted(fine,key=lambda row:(sign*row[k],row["id"]))[:6])
        extra=list(pool.map(run,((i,jobs[i],1) for i in sorted(picks))))
    rows=out+extra
    table("checks/power/handoff.csv",rows)
    bad=[x for x in rows if not x["passes"]]
    print("Refinement",len(out),len(extra),"misses",len(bad),"first",bad[:1])
    require(len(jobs)==96 and len(extra)>=6 and not bad,"retest N-channel handoff")
    error=max(abs(q["overlap_us"]-fine[q["id"]]["overlap_us"]) for q in extra)
    peak=max(r["overlap_us"] for r in rows)
    print("maximum overlap µs",peak,"5 to 1 ns difference µs",error)
    require(error<.005 and peak+error<.1,"timing resolution")
