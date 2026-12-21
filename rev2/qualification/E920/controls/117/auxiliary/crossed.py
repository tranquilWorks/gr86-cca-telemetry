"""Break all of the clock/inductor/temperature/input associations in E9.19.
Retain compact group summaries and complete worst cases. --raw-dir exports every
row in a new directory external to the repository. No random sampling or fitting.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import islice,product
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import csv
import os
import sys

import frequency
from report import HERE,require
from witness import admit,simulator,solve,loop_ok
from experiment import trial
from limits import LINK_MIN,LINK_MAX,FMIN,FMAX,FSW_KHZ,PROTECTION_A

COILS=(4.352,5.44,6.8,8.16)
CLOCKS=(FMIN,FSW_KHZ,FMAX)
TEMPS=(-40,125)
INPUTS=(4.55,5.10)
SIGNS=(-1,1)
LINKS=(LINK_MIN,LINK_MAX)
ESR=(.001,.010)
ESL=(.00025,.002)
BANKS=(0.,8.,12.,34.476)
CFF=(323.4,336.6)
BULK=(40.,38.)
TAPS=("L151.2","C155.1","C157.1")


def batches(source,n):
    a=iter(source)
    while True:
        group=list(islice(a,n))
        if not group:return
        yield group


def base():
    # Full rectangular product. The two temperatures apply to copper,
    # switch losses and switch RON. None select VIN, L151, RT or R153.
    for t,v,f,L,link,rs,ls,card,ff,sign in product(
            TEMPS,INPUTS,CLOCKS,COILS,LINKS,ESR,ESL,BANKS,CFF,SIGNS):
        yield dict(temperature=t,level=sign,vin=v,freq=f,L=L,link=link,
                   esr=rs,esl=ls,card=card,cff=ff)


def unequal():
    # Keep charge and local differential limits separate. A high main rail
    # during operation is not an authorization to exceed the startup budget.
    for cs,cb,t,v,coil,f,sign,card,esr,esl,link in product(
          (40.,66.1,103.116),(38.,60.7,94.692,94.848),TEMPS,INPUTS,(4.352,8.16),
          (FMIN,FMAX),SIGNS,BANKS,ESR,ESL,LINKS):
        if (cs,cb)==BULK:
            continue
        yield dict(cs=cs,cb=cb,temperature=t,vin=v,L=coil,freq=f,level=sign,
                   card=card,esr=esr,esl=esl,link=link)


def step_grid():
    for cfg in base():
        for phase in (.05,.5):
            kind="simultaneous" if cfg["card"] else "standby"
            yield "corner",dict(cfg,phase=phase,kind=kind)
    # Search a denser switching phase grid around both cold boundaries.
    # Compare geometry proxy taps without silently changing the circuit.
    for t,sign,card,rs,phase,fs,tap in product((-40,),SIGNS,(8.,12.),ESR,
               (x/20 for x in range(20)),(450.,451.,455.,460.,475.,480.,FMIN,491.,495.,500.,515.,520.,540.),TAPS):
        yield ("phase" if fs>=FMIN else "old-RT"),dict(temperature=t,level=sign,vin=5.10,freq=fs,L=4.352,
                    link=LINK_MIN,esr=rs,esl=.00025,card=card,cff=323.4,phase=phase,
                    source=tap,kind="simultaneous")
    for t,v,L,f,sign,card,phase in product(TEMPS,INPUTS,COILS,(FMIN,FMAX),SIGNS,
                                           (0.,8.,12.,34.476),(.05,.5)):
        p=dict(temperature=t,vin=v,L=L,freq=f,level=sign,card=card,phase=phase,
               cff=323.4,link=LINK_MIN,esr=.01 if sign>0 else .001,esl=.00025)
        yield "retry",dict(p,pulses=6,hold=75.,kind="simultaneous" if card else "standby")
        yield "slow-edge",dict(p,edge=5.,base_add=True,kind="simultaneous" if card else "standby")
        if not card:
            yield "ramp-tap",dict(p,kind="start-peak")
    # Additional stresses and alternative designs are reported separately.
    for t,v,L,f,sign,card,ff,age in product(TEMPS,INPUTS,(4.352,8.16),
                 (FMIN,FSW_KHZ),SIGNS,(8.,12.),(264.6,323.4,336.6),(.001,.0015)):
        tag="damp" if age>.001 else "alternate-C170" if ff<300 else "fitted"
        yield tag,dict(temperature=t,vin=v,L=L,freq=f,level=sign,card=card,cff=ff,
                       link=LINK_MIN,age=age,esr=.010 if sign>0 else .001,esl=.00025,
                       phase=.5,kind="simultaneous")
    for sign,t,esr,clk,cap in product(SIGNS,TEMPS,(.010,.030,.050),CLOCKS,(12.,34.476)):
        for cs,cb,mode in ((25.,25.,"floor"),(40.,30.,"intermediate"),
                           (40.,38.,"high-ESR" if esr>.01 else "fitted"),
                           (66.1,60.7,"nameplate"),(103.116,94.848,"upper")):
            yield mode,dict(level=sign,temperature=t,esr=esr,freq=clk,card=cap,cs=cs,cb=cb,
                 L=4.352,vin=5.10,link=LINK_MIN,cff=323.4,kind="simultaneous",phase=.05)


    for kw in unequal():
        yield "unequal",dict(kw,phase=.1 if kw["level"]==1 else .55,
                          cff=323.4,kind="simultaneous" if kw["card"] else "standby")


def run_step(job):
    exe,entries=job
    cases=[]
    for i,(mode,params) in entries:
        kw=dict(kind="simultaneous",pulses=1,hold=1000.,phase=.5)
        kw.update(params)
        cases.append(trial(f"D{i:05d}",mode=mode,fitted=True,shaped=True,**kw))
    return solve(exe,cases)


def loop_grid():
    for kw in base():
        for current in (.020, .6586 if kw["card"] else .475):
            yield "corner",current+PROTECTION_A,kw
    # Additional inward points on the continuous L range around the GM minimum.
    for L,f,ff,tap,card,rs in product((x*.1 for x in range(44,82)),
                        (FMIN,FSW_KHZ),CFF,TAPS,(0.,12.,34.476),(.001,)):
        yield "takeoff",(.6586 if card else .475)+PROTECTION_A,dict(
            temperature=125,vin=4.55,level=1,L=L,freq=f,esr=rs,esl=.00025,
            cff=ff,source=tap,link=LINK_MAX,card=card)
    for t,L,clk,media,esr in product(TEMPS,COILS,CLOCKS,BANKS,(.001,.010,.03,.05)):
        for cs,cb,mode in ((25.,25.,"floor"),(40.,30.,"intermediate"),
               (40.,38.,"high-ESR" if esr>.01 else "fitted"),
               (66.1,60.7,"nameplate"),(103.116,94.848,"upper")):
            yield mode,(.6586 if media else .475)+PROTECTION_A,dict(
              temperature=t,level=1,L=L,freq=clk,card=media,esr=esr,esl=.00025,
              vin=4.55,link=LINK_MAX,cs=cs,cb=cb,cff=336.6)
    for age,ff,L,V,card in product((.001,.0015),(264.6,275.4,323.4,336.6),COILS,INPUTS,BANKS):
        tag="damp" if age>.001 else "alternate-C170" if ff<300 else "fitted"
        yield tag,(.6586 if card else .475)+PROTECTION_A,dict(
            temperature=125,level=1,L=L,vin=V,freq=FMIN,link=LINK_MAX,
            esr=.001,esl=.00025,card=card,cff=ff,age=age)


    for kw in unequal():
        yield "unequal",(.6586 if kw["card"] else .475)+PROTECTION_A,dict(kw,cff=336.6)


def loop_rows():
    # The passive network is shared by loads and operating points. Cache
    # its complete admittance including every input used in total_y().
    y0=frequency.total_y
    keys=("T_path_C","source","series_mOhm","old","ESR_mOhm","ESL_nH","remote_uF",
          "series_SD_ohm","SD_uF","local_uF")
    @lru_cache(maxsize=180000)
    def memo(arg,s):
        return y0(dict(zip(keys,arg)),s)
    try:
        for i,(mode,load,kw) in enumerate(loop_grid()):
            cfg,_=trial(f"F{i:05d}",mode=mode,fitted=True,shaped=True,**kw)
            config=tuple(cfg[k] for k in keys)
            frequency.total_y=lambda _,s:memo(config,s)
            r,_=frequency.linearize(cfg,load,350)
            yield cfg|dict(current_A=load,admitted=loop_ok(r))|r
    finally:
        frequency.total_y=y0


def summarize(rows,kind,emit,raw=None):
    # One fingerprint covers all ordered cases in each stratum. Store
    # the complete stimulus and solver extrema for every limiting point.
    group=defaultdict(list)
    writer=None
    keep={"corner","phase","retry","slow-edge","ramp-tap","takeoff","fitted","unequal"}
    for record in rows:
        group[(record["mode"],record["SD_uF"])].append(record)
        if raw:
            if writer is None:
                writer=csv.DictWriter(raw,fieldnames=record,lineterminator="\n")
                writer.writeheader()
            writer.writerow(record)
    columns=("lower_guard_mV","upper_guard_mV","steady_ripple_mV","U202_hold_mV",
             "peak_headroom_A","valley_headroom_A","initial_offset_mV","unity_recovery_mV",
             "FB_low_reserve_pct","FB_high_reserve_pct","RCB_threshold_margin_A") if kind=="step" else (
             "gain_margin_dB","phase_margin_deg","sample_reserve","Ton_margin_us","Toff_margin_us")
    summaries=[]
    danger={}
    worst={}
    for (name,sd),cases in sorted(group.items()):
        required=name in keep
        misses=[x for x in cases if not x["admitted"]]
        fields={}
        h=sha256()
        for r in cases:
            h.update((",".join(format(v,".9g") if isinstance(v,float) else str(v)
                         for v in r.values())+"\n").encode())
        for col in columns:
            valid=[r for r in cases if r[col]!=""]
            if not valid:
                fields[col]=fields[col+"_id"]=""
                continue
            w=min(valid,key=lambda r:r[col])
            danger[w["id"]]=w
            fields[col]=w[col]
            fields[col+"_id"]=w["id"]
            if required and (col not in worst or w[col]<worst[col][col]):
                worst[col]=w
        summaries.append(dict(study=name,bank_uF=sd,required=required,cases=len(cases),
                             failures=len(misses),digest=h.hexdigest(),**fields))
        if required and misses: print("UNRESOLVED",kind,name,sd,len(misses),misses[0]["id"])
    emit("rt-"+kind+"-summary",summaries)
    emit("rt-"+kind+"-limits",list(danger.values()))
    positive=[d for d in summaries if d["required"]]
    counts=[sum(d[k] for d in positive) for k in ("cases","failures")]
    print(kind,"mandatory simulations / failures",*counts,
          "all cases",sum(d["cases"] for d in summaries),
          "worst",[(k,round(row[k],7),row["id"]) for k,row in list(worst.items())[:3]])
    require(counts[0]>=10000 and counts[1]==0,"independent fitted "+kind)
    require(any(d["failures"] for d in summaries if d["study"]=="floor"),kind+" loss controls")
    return worst


def refine(groups,emit,exe):
    detail=[]
    for col,w in groups["loop"].items():
        fine,_=frequency.linearize(w,w["current_A"],2800)
        require(loop_ok(fine) and abs(fine[col]-w[col])<.08,"loop interpolation")
        detail.append(dict(domain="loop",id=w["id"],metric=col,coarse=w[col],
                          refined=fine[col],difference=fine[col]-w[col]))
    rows=groups["step"]
    by_id={w["id"]:w for w in rows.values()}
    inputs=[]
    for i,(mode,p) in enumerate(step_grid()):
        key=f"D{i:05d}"
        if key in by_id:
            kw=dict(kind="simultaneous",pulses=1,hold=1000.,phase=.5)
            kw.update(p)
            inputs.append(trial(key,mode=mode,fitted=True,shaped=True,dt=.0025,**kw))
    fine={d["id"]:d for d in solve(exe,inputs)}
    require(fine.keys()==by_id.keys(),"refinement coverage")
    for field,old in rows.items():
        new=fine[old["id"]]
        require(new["admitted"],new["id"]+" refinement")
        detail.append(dict(domain="step",id=old["id"],metric=field,coarse=old[field],
                    refined=new[field],difference=new[field]-old[field]))
    emit("rt-refinement",detail)


def run(emit,raw=None):
    if raw is not None:
        raw=raw.resolve()
        require(not raw.is_relative_to(HERE.parents[2].parent),"raw data outside repository only")
        raw.mkdir(parents=True,exist_ok=False)
    from contextlib import nullcontext
    def output(name):
        return (raw/(name+".csv")).open("x") if raw else nullcontext()
    with TemporaryDirectory() as tmp:
        exe=simulator(Path(tmp))
        workers=min(5,max(1,int(os.getenv("AUX_JOBS","4"))))
        groups={}
        with ProcessPoolExecutor(max_workers=workers) as pool:
            jobs=pool.map(run_step,((exe,chunk) for chunk in batches(enumerate(step_grid()),32)))
            with output("step") as fp:
                groups["step"]=summarize((r for rows in jobs for r in rows),"step",emit,fp)
        with output("loop") as fp:
            groups["loop"]=summarize(loop_rows(),"loop",emit,fp)
        refine(groups,emit,exe)


def readback():
    # Verify recorded bounds and row references in fast mode. --spice
    # additionally regenerates every crossing and ordered digest.
    def read(k):
        with (HERE/("rt-"+k+"-HOLD.csv")).open() as stream:
            return list(csv.DictReader(stream))
    for kind,all_count,active in (("loop",27096,25176),("step",31688,28216)):
        data=read(kind+"-summary")
        limits=read(kind+"-limits")
        by_id={d["id"]:d for d in limits}
        require(len(limits)==len(by_id),"duplicate critical case")
        req=[d for d in data if d["required"]=="True"]
        require(sum(int(d["cases"]) for d in data)==all_count and
                sum(int(d["cases"]) for d in req)==active
                and all(d["failures"]=="0" for d in req),"lost "+kind+" coverage")
        for d in data:
            require(len(bytes.fromhex(d["digest"]))==32,"stratum digest")
            for k,v in d.items():
                if k.endswith("_id") and v:
                    row=by_id[v]
                    require(row[k[:-3]]==d[k[:-3]] and row["mode"]==d["study"]
                            and row["SD_uF"]==d["bank_uF"],"critical "+v)
                    if d in req:
                        require(row["admitted"]=="True" and FMIN<=float(row["f_kHz"])<=FMAX,
                                "fitted range "+v)
                        require(LINK_MIN<=float(row["series_mOhm"])*.001<=LINK_MAX,"fitted link "+v)
        if kind=="loop":
            require(all(float(d["phase_margin_deg"])>=45 and float(d["gain_margin_dB"])>=6
                      and float(d["sample_reserve"])>0 for d in req),"stored stability")
        else:
            require(all(float(d["lower_guard_mV"])>=0 and float(d["upper_guard_mV"])>=0
                      and float(d["U202_hold_mV"])>0 for d in req),"stored switched")
        require(any(int(d["failures"]) for d in data if d["study"]=="floor"),"floor control")
        print("Recorded",kind,"required",active,"of",all_count,"verified against limiting rows")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir",type=Path,help="write all solver rows outside checkout")
    args=parser.parse_args()
    from report import table
    run(lambda name,data:table(name,data,False),args.raw_dir)
    readback()
