"""Transistor-level harness replay with one-way coupling to the switching estimator. Requires numpy & ngspice."""
import json
import d101
from decimal import Decimal
from results import BASE
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import sys
import subprocess
import tempfile
import numpy as np
from power import SOURCE
from results import HOME,require,sha,read,table,pack,fitted
from inrush import simulate,work
front=SOURCE/"power/front"
for file,digest in {"full_input.py":"70f94ff2d4815b2e46a7a97e578b3a255a11117db1c76c7c51be349f61df0b66",
        "config.json":"4c9d9171d726ae4d7cc4f3937b71235401c609bd942f1b745eebd9470dd20ddf",
        "keycycle.cir":"d599300b4ffba1964f247bcc15fce15108d2407ab685171e2430c4049e2893b3"}.items():
    require(sha(front/file)==digest,file)
sys.path.insert(0,str(front))
for k in list(os.environ):
    if k.startswith('FRONT_') or k in ('INPUT_CAP_SCALE','COORD_UV'):del os.environ[k]
os.environ.update(json.loads((front/"config.json").read_text()),FRONT_OUTPUT=str(work))
os.environ.update(FRONT_C103="2.2u",FRONT_C129="2.2u")
import full_input
parts,pins=fitted()
for r,tag in {"R102":"2M","R103":"105k","R104":"14.7k","R114":"620k","R115":"20M","R116":"20M","R101":"12.1k",
              "R106":"10R","R107":"5.1k","R109":"0R","R110":"0.033R","C102":"6.8n","C103":"2.2u","C121":"10u",
              "C122":"10u","C129":"2.2u","C123":"100n","C133":"100n","R125":"10k","R126":"10k","R132":"10k",
              "R133":"180k","R134":"11k","R135":"1.5M","C132":"4.7n","C134":"10n","C135":"470p"}.items():
    require(parts[r]["Value"].split()[0]==tag,r)
folder=work/"spice"
folder.mkdir(exist_ok=True)
base=full_input.make((12,.15,.10,1,"falling"))
require(all(base.count(line)==1 for line in (
    "C103 PROTECTED_12V 0 {2.2u*CAP_SCALE}","C129 VIN5 0 {2.2u*CAP_SCALE}",
    "R110 BUCK_FEED VIN5 0.033","R133 VIN5 SENSE 180k",
    "C121 VIN5 0 {10u*CAP_SCALE}","C122 VIN5 0 {10u*CAP_SCALE}",
    "C123 VIN5 0 {100n*CAP_SCALE}","C133 VIN5 0 100n","C135 RELEASE SENSE 470p")),"source mapping")


sys.path.insert(0,str(BASE/"bench/first-article"))
from input_path import d101_ok
require(parts["D101"]["MPN"]=="SDT15150VP5-13D" and parts["D1111"]["MPN"]=="S5JHE3_A/H","series rectifiers")


def deck(job,span,profile,curve="old",source="cable"):
    vin,gate,pull,bank,chip,width,poly,step=job
    stop=.056
    s=base[:base.index("* Average load")]
    for old,new in (("VBAT BAT breturn "+s.split("VBAT BAT breturn ")[1].splitlines()[0],
            f"VBAT BAT breturn PWL(0 0 1m 0 2m {vin} 56m {vin})"),
            ("R102 REV_BLOCKED_12V INPUT_UV 536k","R102 REV_BLOCKED_12V INPUT_UV 2Meg"),
            ("R103 INPUT_UV INPUT_OV 36.5k","R103 INPUT_UV 0 105k\nR114 REV_BLOCKED_12V INPUT_OV 620k\n"
             "R115 INPUT_GATE_DRIVE mid 20Meg\nR116 mid INPUT_UV 20Meg"),
            ("INPUT_GATE_SLEW 0 {10n*CAP_SCALE}",f"INPUT_GATE_SLEW 0 {gate}n"),
            ("CAP_SCALE=0.5",f"CAP_SCALE={bank}"),("RDS_SCALE=3.34","RDS_SCALE=1.67"),
            ("Rfuse RAW_12V FUSED_12V 0.078","Rfuse RAW_12V FUSED_12V 0.12"),
            ("CABLE_L=1e-05","CABLE_L=5e-06"),
            # Eliminate timer chatter after release. Eligibility here does not change after pickup.
            ("if(v(ptimer)<1.02,1u,0)","1u*clip(101.5-100*v(ptimer),0,1)"),
            ("if(v(pvalid)>0.5 && v(ptimer)>1,1,0)","v(pvalid)*clip(32000*(v(ptimer)-.999984375),0,1)"),
            ("v(tvs102)-40.5)/1.54","v(tvs102)-33.3)/1.81928"),
            # Numerical smoothing of the ideal driver's current step over
            # 1 % x 2 RC constants. Off-state gate discharge is retained.
            ("if(v(allow_d)>0.5,IUP*clip((v(PROTECTED_12V)+11-v(INPUT_GATE_DRIVE)),0,1),"
             "-clip(v(INPUT_GATE_DRIVE,PROTECTED_12V)/10,0,0.03))",
             "clip(100*(v(allow_d)-.495),0,1)*IUP*clip((v(PROTECTED_12V)+11-v(INPUT_GATE_DRIVE)),0,1)"
             "-clip(100*(.505-v(allow_d)),0,1)*clip(v(INPUT_GATE_DRIVE,PROTECTED_12V)/10,0,0.03)"),
            ("v(clamp105)-113.5149)/4.597517647058824","v(clamp105)-122)/6.47059"),
            ("IUP=6e-05",f"IUP={pull}u"),("TON=22m","TON=32m"),
            ("UVREF=.5 HYS=.025","UVREF=.5075 HYS=.032"),("11374.0","12100.0"),
            ("R132 VIN5 RELEASE 2.2k","R132 VIN5 RELEASE 10k"),
            ("R134 SENSE 0 10k","R134 SENSE 0 10.2k"),
            ("v(tvs103)-32.45)/0.2684","v(tvs103)-26.70)/0.31606")):
        require(s.count(old)==1,old)
        s=s.replace(old,new)
    if gate in (6.3,6.8,7.3):
        s=s.replace("R134 SENSE 0 10.2k","R134 SENSE 0 11k").replace("C133 VIN5 0 100n","C133 VIN5 0 {100n*CAP_SCALE}")
    else:
        s=s.replace("2.2u*CAP_SCALE","10u*CAP_SCALE")
    require(source in ("fixture","cable"),source)
    if source=="fixture":
        # Independent Kelvin-regulated ramp prescribed at the connector.
        # Operating endpoints are defined at F1. Keep the upstream cable
        # tests as a separate stress, including out-of-range overshoot.
        for line in ("Rcable BAT cable_r 0.06999999999999999", "Rreturn breturn 0 0.03",
                     "Lcable cable_r RAW_12V {CABLE_L}"):
            require(s.count(line)==1,line)
            s=s.replace(line,"* Kelvin source replaces "+line)
        s=s.replace("VBAT BAT breturn ","VBAT RAW_12V 0 ").replace("VIGN IG breturn ","VIGN IG 0 ")
    if curve!="old":
        old=".model d_input D(Is=1n N=1.3 Rs=.10 Cjo=1e-11)"
        require(s.count(old)==1 and gate in (6.3,6.8,7.3),curve)
        s=s.replace(old,d101.model(curve))
    # This test uses F1=12..16. Combined upper and lower pulse envelopes are separate.
    if profile is None:
        load="0"
    else:
        t,I,_,_,_=profile.T
        # The controller event and the PWL breakpoint must not differ by
        # a floating point ulp. Keep the original 100 ps scheduling grid
        # around 35 ms, but read the actual solver times at 15 digits.
        phase=round(span,10)
        require(abs(phase-span)<=5.001e-11,"PWL scheduling error")
        points=[(phase,0)]+[(phase+x,y) for x,y in zip(t,I)]
        require(points[-1][0]<stop,job)
        load="PWL(0 0\n"+"\n".join("+ %.12g %.9g"%pair for pair in points)+" )"
    return s+f"""* Switching converter input pulses, 5 us window averages from separate native run.
Iload VIN5 0 {load}
.options method=gear maxord=2 reltol=1e-4 abstol=1n vntol=1u
.tran {step}u {stop} 0 {step}u
.control
run
set numdgt=15
set wr_singlescale
set wr_vecnames
wrdata data.txt v(vin5) v(active) v(input_gate,protected_12v) i(vd101) v(fused_12v,rev_blocked_12v) v(rev_blocked_12v,protected_12v) i(vq101) v(allow) v(rev_blocked_12v) v(input_uv) v(input_gate_slew) v(raw_12v)
quit
.endc
.end
"""


def spice(td,s):
    deckfile=td/"input.cir"
    data=td/"data.txt"
    data.unlink(missing_ok=True)
    deckfile.write_text(s)
    probe=subprocess.run([os.environ["NGSPICE"],"-b","input.cir"],cwd=td,timeout=140,capture_output=True,text=True)
    require(data.exists(),probe.stderr[-1200:])
    a=np.loadtxt(data,skiprows=1)
    require(a[-1,0]>=.056-1e-9 and np.isfinite(a).all(),(a[-1,0],probe.stderr[-1100:]))
    return a


def one(job,curve="old",source="cable"):
    vin,gate,pull,bank,chip,width,poly,step=job
    control=gate not in (6.3,6.8,7.3)
    anchor=.85 if curve=="old" else d101.vf(curve,.6)
    args=(vin-anchor,gate,pull,bank,5,.40,chip,width,poly,5,.15)
    preserve=(job in keep and curve=="old" and source=="cable") or (
        job==(12,6.3,60,1.56,"fast",1.75,316.8,1.) and source=="fixture" and curve in ("old","cold","reject"))
    with tempfile.TemporaryDirectory(dir=folder) as tm:
        td=Path(tm)
        record=simulate(args,td/"drive.csv",control)
        profile=np.loadtxt(td/"drive.csv")
        def enabled(a):
            ix=np.flatnonzero(a[:,2]>.5)
            require(len(ix)>0,(job,a[-1,:]))
            return a[ix[0],0]
        try: onset=enabled(spice(td,deck(job,0,None,curve,source)))
        except ValueError as e:raise ValueError((job,str(e))) from e
        full=deck(job,onset,profile,curve,source)
        a=spice(td,full)
        label=f"{vin}V-{gate}n-{pull}u-{chip}-{step}us"
        if curve!="old" or source!="cable":label+="-"+curve+"-"+source
        if preserve:
            (HOME/"checks/protection"/(label+".cir")).write_text(full)
    t,local,enable,vgs,diode,drop,vds,drain,permit,rect,uv,slew,f1=a.T
    ix=np.flatnonzero(t<onset)
    draw=np.argmax(diode)
    power=np.maximum(0,vds*drain)
    active=np.nonzero(enable>.5)[0]
    window=(t>=onset) & (t<=onset+profile[-1,0])
    dv=local[window]-np.interp(t[window]-onset,profile[:,0],profile[:,2])
    require(np.min(permit[active])>.5 and np.max(np.abs(np.diff(t)))<=step*1.0001e-6,(job,"resolution or gate fault"))
    # Before 56 ms, ISO_PG + 140 ms minimum delay cannot have expired.
    # Read the actual connector node. Count even a marginal
    # gate permit or conducting FET. A genuine SENSE is still absent.
    # No tolerance on d101_ok. A separate analytic guard covers uncertainty.
    active_gate=(permit>.5)|(vgs>=1.)
    armed=active_gate|(f1>=12.)|((t>=.002)&(vin>=12))
    require(np.any(armed) and np.max(t)<.140,"before supervisor")
    prior=np.r_[False,active_gate[:-1]]
    low=f1<12.5
    ceiling=np.where(low,.75,1.15)
    bad=armed&((drop<=0)|(drop>ceiling)|(f1<=0)|(f1>16.))
    tight=np.nonzero(armed)[0]
    worst=tight[np.argmin((ceiling-drop)[tight])]
    def accepted(i):
        return d101_ok(Decimal(str(float(f1[i]))),Decimal(str(float(drop[i]))),bool(prior[i]),False)
    pin_good=np.flatnonzero(f1>=12.)
    stays_good=bool(len(pin_good)>0 and np.min(f1[pin_good[0]:])>=12.)
    late_min=np.min(f1[t>=.002])
    probe=set(map(int,[tight[0],tight[-1],worst,tight[np.argmin(drop[tight])],tight[np.argmax(f1[tight])],np.argmin(np.where(t>=.002,f1,np.inf))]))
    if np.any(bad):probe.add(int(np.flatnonzero(bad)[0]))
    require(all(accepted(i)==(not bad[i]) for i in probe),("inspector",job,curve))
    if preserve:
        # One point per ~10 us plus the recorded extrema, never a substitute for an oscilloscope.
        mask=np.unique(np.r_[np.searchsorted(t,np.arange(0,.056,1e-5)),np.argmax(diode),np.argmax(power),active[0],list(probe)])
        np.savetxt(HOME/"checks/protection"/(label+".csv"),a[mask],delimiter=",",fmt="%.9g",comments="",
             header="t_s,local_V,EN,gate_Vs,D101_A,D101_V,Q101_V,Q101_A,allow,rect_V,UV_pin_V,C102_V,F1_pin_V")
    pk=diode[draw]
    label+=f"-{bank}bank-{poly:g}p"
    return dict(job=label,revision="intermediate" if control else "candidate",command_V=vin,C102_nF=gate,Q101_pull_uA=pull,bank_fraction=bank,chip=chip,
           setup=source,continuous_good=stays_good,min_F1_plateau_V=late_min,
           drop_outside_samples=int(np.count_nonzero(armed&((drop<=0)|(drop>ceiling)))),
           window_ok=stays_good and not np.any(bad),curve=curve,profile_drop_V=anchor,pre_sense_margin_V=ceiling[worst]-drop[worst],
           worst_drop_ms=t[worst]*1000,peak_F1_terminal_V=np.max(f1[armed]),min_drop_V=np.min(drop[armed]),
           outside_samples=int(np.count_nonzero(bad)),through_buck_start_ok=not np.any(bad),
           soft_ms=width,per_poly_uF=record["per_poly_uF"],step_us=step,gate_ms=t[permit>.5][0]*1000,EN_ms=enabled(a)*1000,
           start_delta_us=(enabled(a)-onset)*1e6,EN_edges=np.count_nonzero(np.diff(enable>.5)),
           raw_peak_A=pk,pre_EN_peak_A=np.max(diode[ix]),peak_ms=t[draw]*1e3,initial_D101_high_V=np.max(drop[ix]),
           run_D101_high_V=np.max(drop),Q101_Vgs=np.max(vgs),Q101_peak_W=np.max(power),
           Q101_J=np.trapezoid(power,t),Q101_10W_us=np.trapezoid((power>10).astype(float),t)*1e6,
           I2t_A2s=np.trapezoid(diode**2,t),plateau_V=local[-1],first_limit=pk<=.80,
           coupled_solver_A=record["F101_peak_A"],mean_abs_deviation_V=np.mean(np.abs(dv)),
           max_abs_deviation_V=np.max(np.abs(dv)))
keep=((12,6.3,60,1.56,"fast",1.75,264,1.),(16,7.3,60,1.56,"fast",1.75,264,1.),
      (12,10,60,1.47,"fast",1.75,264,1.),(16,4.7,60,1.47,"fast",1.75,264,1.))

if __name__=="__main__":
    jobs=[(v,g,p,b,c,ss,q,dt) for v,g,(p,b,c,ss,q),dt in product((12,16),(4.7,6.,10,13.),
        ((60,1.47,"fast",1.75,264),(20,.35,"hot",4.75,160),(20,1.47,"fast",1.75,264),
         (35,1.,"room",3.,220)),(1.,2.))]
    jobs.extend((v,g,p,b,c,ss,q,dt) for v,g,(p,b,c,ss,q),dt in product((12,16),(6.3,6.8,7.3),
        ((60,1.56,"fast",1.75,264),(20,.35,"hot",4.75,160),(20,1.56,"fast",1.75,264),
         (35,1.,"room",3.,220),(35,1.56,"fast",1.75,264)),(1.,2.)))
    # Keep the initial in-circuit values in the original replay above.
    # Apply the endurance limits independently of the MLCC bank state.
    jobs.extend((v,g,p,b,c,ss,q,dt) for v,g,(p,b,c,ss,q),dt in product((12,16),(6.3,6.8,7.3),
        ((60,1.56,"fast",1.75,316.8),(20,.35,"hot",4.75,140.8),(20,1.56,"fast",1.75,316.8),
         (60,.35,"fast",1.75,316.8),(35,1.56,"fast",1.75,140.8)),(1.,2.)))
    from checkpoint import compute
    controls=[(job,"old","cable","generic") for job in jobs]
    paired=jobs[64:]
    require(len(controls)==184 and len(paired)==120,"rectifier coverage")
    for job in paired:
        if job[0]==12:
            for curve in ("old","reject"):controls.append((job,curve,"fixture","drop control"))
        for curve in ("low","cold"):controls.append((job,curve,"cable","harness endpoint"))
    fits=("nominal","hot","cold","low")
    issued=[(job,c,"fixture","regulated") for c in fits for job in paired]
    issued.extend((((12.25 if job[0]==12 else 15.75),*job[1:]),c,"cable","harness")
                  for c in ("low","cold") for job in paired)
    # Exercise both sides of the exact 12.500 V rule and refine time at the faster edges.
    issued.extend(((v,g,p,1.56,"fast",1.75,316.8,t),c,"fixture","boundary")
                  for v,g,p,c,t in product((12,12.499,12.5,16),(6.3,7.3),(20,60),("cold","low"),(.5,.25)))
    def evaluate(run):
        job,curve,source,family=run
        try:
            row=one(job,curve,source)
        except Exception as exc:
            raise RuntimeError((job,curve,source,family,str(exc))) from exc
        return dict(family=family,**{k:x.item() if isinstance(x,np.generic) else x for k,x in row.items()})
    with ThreadPoolExecutor(int(os.environ.get("JOBS","4"))) as pool:
        # Jobs in each adjacent pair differ only in maximum ngspice timestep.
        data=compute(work,pool,evaluate,controls+issued)
    table("checks/protection/branch-spice.csv",data)
    require(len(data)==1328 and len({r["job"] for r in data})==len(data),"control identity")
    require(all(r["EN_edges"]==1 for r in data),"gate transition count")
    for family in sorted({r["family"] for r in data}):
        a=[r for r in data if r["family"]==family]
        print(family,len(a),"Ipeak",max(r["raw_peak_A"] for r in a),
              "drop violations",sum(r["drop_outside_samples"]>0 for r in a),
              "source + diode accepts",sum(r["window_ok"] for r in a))
    # Keep old failed C102/MLCC controls and isolate the cold diode failure
    # even when a source excursion independently invalidates the same sample.
    generic=data[:184]
    require(len(generic)==184 and len({r["job"] for r in generic})==184,"old controls")
    for label in ("candidate","intermediate"):
        group=[r for r in generic if r["revision"]==label]
        require((max(r["raw_peak_A"] for r in group)<=.79)==(label=="candidate"),label)
    old=[r for r in generic if r["revision"]=="candidate" and r["command_V"]==12]
    require(len(old)==60 and sum(r["drop_outside_samples"]>0 for r in old)==30 and
            max(r["initial_D101_high_V"]for r in old)<.75 and max(r["run_D101_high_V"] for r in old)>.761,
            "missed pre-SENSE transfer")
    rejected=[r for r in data if r["family"]=="drop control"]
    require(all(any(r["curve"]==m and not r["window_ok"] and r["continuous_good"] and
            r["drop_outside_samples"]>0 for r in rejected) for m in ("old","reject")),"VF controls")
    edge=[r for r in data if r["family"]=="harness endpoint"]
    require(len(edge)==240 and all(not r["window_ok"] and not r["drop_outside_samples"]for r in edge),
            "uncontrolled harness ends")
    actual=data[len(controls):]
    def twin(rows):
        from collections import defaultdict
        by_case=defaultdict(list)
        for r in rows:
            key=tuple(r[k]for k in ("family","command_V","C102_nF","Q101_pull_uA","bank_fraction","chip",
                                     "soft_ms","per_poly_uF","setup","curve"))
            by_case[key].append(r)
        require(all(len(pair)==2 and pair[0]["step_us"]!=pair[1]["step_us"]for pair in by_case.values()),"pairs")
        return max(abs(a["raw_peak_A"]-b["raw_peak_A"])for a,b in by_case.values())
    step=twin(data)
    print("maximum current timestep delta",step)
    require(step<.01,"step sensitivity")
    require(len(actual)==784 and all(r["window_ok"] and r["raw_peak_A"]<=.79 and
            r["pre_sense_margin_V"]>=.02 for r in actual),"D101 and fuse")
