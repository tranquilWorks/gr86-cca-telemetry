"""E9.20 paired R175 tests. The rejected strap must remain a failing control."""
from csv import DictReader
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from experiment import margins, trial
from frequency import linearize
from limits import LINK_MIN,LINK_MAX,FMIN, FMAX, FSW_KHZ, PROTECTION_A
from report import HERE, require


def simulator(work):
    exe=work/"u151"
    subprocess.run(["g++","-O3","-Wall","-ffp-contract=off","-std=c++17",
                    str(HERE/"pcmc.cpp"),"-o",exe],check=True,timeout=90)
    return exe


def admit(row):
    return (row["rail_screen"] and
        min(row["FB_low_reserve_pct"],row["FB_high_reserve_pct"],
            row["RCB_threshold_margin_A"],row["U202_hold_mV"])>0)


def solve(exe,inputs):
    rows,lines=zip(*inputs)
    with TemporaryDirectory(dir=exe.parent) as tmp:
        work=Path(tmp)
        (work/"commands").write_text("\n".join(lines)+"\n")
        subprocess.run([exe,"commands","samples.csv","trace.csv"],cwd=work,check=True,timeout=180)
        with (work/"samples.csv").open() as f:
            outputs=list(DictReader(f))
    data=[]
    for cfg,out in zip(rows,outputs,strict=True):
        require(out.pop("id")==cfg["id"],"solver ordering")
        row=cfg|{k:float(v) for k,v in out.items()}
        row.update(margins(row))
        row["admitted"]=admit(row)
        data.append(row)
    return data


def loop_ok(row):
    return (row["screen"] and row["Ton_margin_us"]>0 and row["Toff_margin_us"]>0
            and row["ILmax_A"]<3.18 and row["ILmax_A"]-row["deltaI_A"]>-.75)


def paired(emit):
    # These are measured in the simulations at the published 2,800-point resolution.
    hot=[
        (4.55,8.16,34.476,336.6,6.073492),
        (4.55,8.16,12.,336.6,6.089230),
        (4.55,6.8,12.,336.6,5.873790),
        (4.55,6.8,12.,330.,5.922473),
        (4.55,5.44,12.,336.6,5.724746),
        (4.67,5.44,12.,336.6,5.982681),
        (4.67,5.44,34.476,336.6,5.978127),
        (4.55,5.44,34.476,275.4,6.227192)]
    data=[]
    for j,(vin,ind,card,cff,old_result) in enumerate(hot):
        for mode,clock in (("strap",360.),("slow",FMIN),("nominal",FSW_KHZ),("fast",FMAX)):
            current=.6586+(0. if mode=="strap" else PROTECTION_A)
            cfg,_=trial(str(j),temperature=125,level=1,vin=vin,L=ind,freq=clock,
                  cff=cff,card=card,esr=.001,esl=.00025,link=.108 if mode=="strap" else LINK_MAX,fitted=mode!="strap")
            response,_=linearize(cfg,current,2800)
            ok=loop_ok(response)
            if mode=="strap":
                require(abs(response["gain_margin_dB"]-old_result)<.0005 and ok==(old_result>=6),
                        "E919 loop control")
            else:
                require(ok,"new hot-loop regression")
            data.append(dict(replay_row=j,variant=mode,fitted_C170=cff>300.,clock_kHz=clock,
                  input_V=vin,L_uH=ind,card_uF=card,Cff_pF=cff,load_A=current,**response))
    emit("rt-hot",data)
    # Recover the numerical control at the original 2.5 ns maximum step.
    cold=[
        (440.,8.,.05,4.352,.092,323.4,.442503),
        (360.,8.,.05,4.352,.092,323.4,-.958732),
        (440.,12.,.05,4.352,.092,323.4,1.342239),
        (360.,12.,.05,4.352,.092,323.4,-.023784),
        (360.,12.,.50,4.352,.092,323.4,-.109202),
        (360.,8.,.50,5.440,.100,323.4,-.047562),
        (360.,12.,.50,5.440,.100,323.4,.873194),
        (360.,12.,.50,4.352,.092,264.6,-.255489)]
    tasks=[]
    for i,(f,card,phase,ind,r,cff,expected) in enumerate(cold):
        for mode,clock in (("strap",f),("slow",FMIN),("nominal",FSW_KHZ),("fast",FMAX)):
            cfg,line=trial("R%02d%s"%(i,mode),temperature=-40,level=1,vin=5.10,
               freq=clock,L=ind,esr=.01,esl=.00025,link=r if mode=="strap" else LINK_MIN+(r-.092),cff=cff,phase=phase,card=card,
               kind="simultaneous",pulses=1,hold=1000.,dt=.0025,fitted=mode!="strap")
            cfg.update(variant=mode,replay_row=i,fitted_C170=cff>300.)
            tasks.append((cfg,line))
    with TemporaryDirectory() as tmp:
        records=solve(simulator(Path(tmp)),tasks)
    for r in records:
        if r["variant"]=="strap":
            expected=cold[r["replay_row"]][-1]
            require(abs(r["upper_guard_mV"]-expected)<.0005 and r["admitted"]==(expected>=0.),
                    "E919 cold control")
        else:
            require(r["admitted"],"new guarded load-release regression")
    emit("rt-cold",records)
    # Full 3,072-entry historical sensitivity is an immutable input, not repeated work.
    cases=[]
    base=HERE.parents[2]/"reviews"/"B3-E9"/"7459032"/"replay"/"evidence"
    for cap,failures in ((330,(102,5)),(270,(158,8)),(220,(190,20))):
        path=base/f"tested{cap}.0.csv"
        with path.open() as f:
            archived=list(DictReader(f))
        require(len(archived)==len({r["id"] for r in archived})==1024,path)
        for bank,n in zip((8.,12.),failures):
            g=[r for r in archived if float(r["SD_uF"])==bank]
            require(len(g)==512 and sum(r["rail_screen"]=="False" for r in g)==n,path)
            cases.append(dict(table=path.name,bank_uF=bank,count=len(g),misses=n,
                         low_mV=min(float(x["lower_guard_mV"]) for x in g),
                         high_mV=min(float(x["upper_guard_mV"]) for x in g)))
    emit("strap-summary",cases)
    print("RT paired controls and crossing checks",len(data),len(records),
          "worst fitted GM dB / cold spare mV",
          min(d["gain_margin_dB"] for d in data if d["variant"]!="strap" and d["fitted_C170"]),
          min(d["upper_guard_mV"] for d in records if d["variant"]!="strap" and d["fitted_C170"]))
