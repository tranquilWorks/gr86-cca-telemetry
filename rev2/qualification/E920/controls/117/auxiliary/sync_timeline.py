"""Bridge charge, PG, automatic-mode, external-lock and sensor startup tests."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from math import floor,isclose
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import csv
from packet import source,stimulus_packet,one,batches
from report import table,require,HERE


def read(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def windows(write):
    startup=read(HERE/"sync-filter-HOLD.csv")
    lead=min(float(r["lead_ms"]) for r in startup if float(r["startup_ratio"])<=100.)
    # The internal soft-start timer starts at EN. PG is NOT the end of
    # PFM eligibility. Fixed and independent unfavorable extrema included.
    t=[]
    for delay,ramp,pickup,pg,ss,reset,host,phase in product((0.,1.),(1.,2.2),(.921,.975),
                   (2.,5.),(5.,11.),(0.,12.,28.),(180.,420.),(0.,1./.44)):
        final=delay+ramp
        core=delay+pickup*ramp+pg
        begin=core+reset-phase/1000.
        t.append(dict(EN_delay_ms=delay,Tss_ms=ramp,PG_frac=pickup,PG_delay_ms=pg,
            SS_DONE_ms=ss,supervisor_ms=reset,host_hold_ms=host,early_cycle_us=phase,
            clock_lead_to_EN_ms=lead,full_ms=final,CORE_earliest_ms=core,
            charge_to_CORE_ms=core-final,PFM_full_ms=ss-final,
            after_PG_PFM_ms=max(0.,ss-core),U1401_earliest_ms=begin,
            U1401_spare_after_auto_ms=begin-ss,U1401_after_CORE_only_ms=reset-phase/1000.-ss,
            CPU_spare_ms=host-ss,SD_unarmed=True,postlock_verified=False))
    table("sync-windows",t,write)
    fitted=[r for r in t if r["supervisor_ms"]>0]
    require(lead>0 and min(r["U1401_after_CORE_only_ms"] for r in fitted)>.99 and
            min(r["U1401_spare_after_auto_ms"] for r in fitted)>3.9 and
            min(r["PFM_full_ms"] for r in t)>1.79 and
            any(r["U1401_spare_after_auto_ms"]<0 for r in t),"startup sequencing controls")
    print("PFM post-charge ms",min(r["PFM_full_ms"] for r in t),max(r["PFM_full_ms"] for r in t),
          "minimum modeled U1401 separation ms",min(r["U1401_spare_after_auto_ms"] for r in fitted))
    train={r["case"]:r for r in read(HERE/"sync-train-HOLD.csv") if r["interval"]=="0"}
    counts=[]
    for label,r in train.items():
        for width in (1800.,10000.):
            repeat=float(r["repeat_us"])
            zero=float(r["zero_us"])
            ccm=r["ccm"]=="True"
            counts.append(dict(packet=label,full_PFM_us=width,period_us=repeat,
               peak_A=float(r["peak_A"]),load_A=float(r["load_A"]),CCM_fallback=ccm,
               duration_us=zero,first_packet_fits=zero<=width and not ccm,
               whole_per_window="" if ccm else floor(width/repeat),
               late_phase_pending="" if ccm else True))
    table("sync-fit",counts,write)
    require(len(train)==256 and all(r["first_packet_fits"] or r["CCM_fallback"] for r in counts)
            and any(r["whole_per_window"]==0 for r in counts),"pulse timing")
    return train


def connected(paths,train,jobs,write,pilot):
    # Map every measured postcharge bound back into the packet solver.
    # This iterates the envelope once. No claim of a coupled control law.
    meta=[]
    stimuli=[]
    seen={}
    for path in paths:
        rows=read(path)
        count=Counter(r["kind"] for r in rows)
        require(count["train"]==256 and count["latest"]==count["prior"]==64,
                "coupled waveform coverage")
        for r in rows:
            kind=r["kind"]
            if kind not in ("train","latest","prior"):continue
            name=r["packet"]
            stimulus=train[name]
            require(all(isclose(float(stimulus[k]),float(r[dest]),rel_tol=2.e-7)
                  for k,dest in zip(("peak_A","load_A","Y_V","L_uH","kHz","repeat_us"),
                    ("burst_peak_A","burst_load_A","directed_V","L_uH","start_kHz","repeat_us"),
                    strict=True)) and stimulus["ccm"]==r["ccm"],("mispaired pulse",name))
            require((path.name,kind,name) not in seen,"duplicate pulse")
            seen[path.name,kind,name]=True
            base=dict(path=path.name,kind=kind,packet=name,
                      cap_uF=float(r["startup_uF"]),Y_charging=float(r["chargingFloor"]),
                      Y_post_low=float(r["idleFloor"]),Y_post_high=float(r["postMax"]),
                      Vclock_low=float(r["vclock"]),supervisor_us=float(r["U1402_us"]),
                      applied_us=float(r["oilWait_us"]),r128_mA=float(r["shunt_spare_mA"]),
                      PAST_mV=float(r["minimum_guard_mV"]),upstream=r["conditional_screen"],
                      CCM_fallback=r["ccm"])
            meta.append(base)
            if kind=="prior":continue
            for side,offset in product(("min","max"),(0.,.030)):
                y=(base["Y_post_low"]-offset) if side=="min" else (base["Y_post_high"]+offset)
                data,line=stimulus_packet(len(stimuli),125,y,float(r["start_kHz"]),float(r["L_uH"]),
                    .010,.002,float(r["burst_peak_A"]),float(r["burst_load_A"]),dt=.0025)
                stimuli.append((dict(**base,side=side,error_V=offset,**data),line))
        local=[r for r in meta if r["path"]==path.name]
        fitted=[r for r in local if r["kind"]!="prior"]
        require(len(fitted)==320 and min(r["applied_us"] for r in fitted)>=11997.7 and
                min(r["Vclock_low"] for r in fitted)>2.25 and all(r["upstream"]=="True" for r in fitted)
                and set(r["packet"] for r in fitted if r["kind"]=="train")==set(train)
                and any(r["upstream"]=="False" for r in local if r["kind"]=="prior"),"PFM and delayed sensor controls")
        print(path.name,"guarded idle bracket V",min(r["Y_post_low"] for r in fitted),
                 max(r["Y_post_high"] for r in fitted),"upstream margins",
                 min(r["r128_mA"] for r in fitted),min(r["PAST_mV"] for r in fitted))
    if not pilot:table("sync-replayed",meta,write)
    with TemporaryDirectory() as folder:
        exe=Path(folder)/"packet"
        src=exe.with_suffix(".cpp")
        src.write_text(source())
        run(["g++","-O3","-ffp-contract=off","-std=c++17",src,"-o",exe],check=True)
        with ProcessPoolExecutor(jobs) as pool:
            data=[r for b in pool.map(one,((exe,s) for s in batches(stimuli,48))) for r in b]
    index=defaultdict(list)
    for r in data:
        index[r["path"],r["side"],r["error_V"],r["minimum_peak_A"],r["load_A"]].append(r)
    summary=[]
    for group,records in index.items():
        picked=min(records,key=lambda r:r["local_guard_mV"])
        h=sha256()
        for r in records:
            h.update((",".join(format(k,".10g") if isinstance(k,float) else str(k)
                            for k in r.values())+"\n").encode())
        summary.append(dict(count=len(records),CCM_controls=sum(r["CCM_fallback"]=="True" for r in records),
            local_miss=sum(r["local_guard_mV"]<0 for r in records),
            remote_miss=sum(r["remote_guard_mV"]<0 for r in records),
            worst_remote_mV=min(r["remote_guard_mV"] for r in records),
            hash=h.hexdigest(),**picked))
    if not pilot:table("sync-coupled",summary,write)
    for peak,offset in product((.373,.65,.7,1.),(0.,.030)):
        subset=[r for r in data if r["minimum_peak_A"]==peak and r["error_V"]==offset and r["CCM_fallback"]=="False"]
        print("coupled PFM",peak,offset,len(subset),sum(r["local_guard_mV"]<0. for r in subset),
              min(r["local_guard_mV"] for r in subset),min(r["remote_guard_mV"] for r in subset))
    require(any(r["local_guard_mV"]<0 and r["minimum_peak_A"]==1. and r["error_V"]==0.
                and r["CCM_fallback"]=="False" for r in data) and
            all(r["local_guard_mV"]>0. for r in data if r["minimum_peak_A"]==.373),"adverse lock entry")


if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--write",action="store_true")
    a.add_argument("--jobs",choices=range(1,6),type=int,default=2)
    a.add_argument("--connected",action="store_true",help="also require independent buck replay")
    a.add_argument("--pilot",type=Path)
    args=a.parse_args()
    require(not args.pilot or (not args.write and not args.connected),"pilot is a read-only challenge")
    train=windows(args.write)
    if args.connected or args.pilot:
        paths=[args.pilot] if args.pilot else [HERE.parent/"buck"/(k+"-pfm-HOLD.csv") for k in ("pwm","pwm80")]
        connected(paths,train,args.jobs,args.write,bool(args.pilot))
