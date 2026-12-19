"""Held U121 study using the issued CAM export. Run from E913, never edit it."""
from copy import deepcopy
import csv
import json
import math
from pathlib import Path
import sys

from windings import B, D, HERE, CONTROL, LEADS, check, digest, bind_trial, judge_for, thermal, refuse
from meter import compile_meter, read_windows

OUT = HERE/"power"
FROZEN = "c86669ae021b219a9b6e173f3a81fd9aea3e728e"
WRITE = .655*3.46/(.8*4.55)+.085*5.10/(.8*4.65)+.082
PAIRS = {"min":(1.25,.95), "typ":(1.50,1.20), "max":(1.75,1.40)}


def save(path, rows):
    with path.open("w") as f:
        writer=csv.DictWriter(f,rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def cases():
    # A compact witness set. Not a factorial, production campaign or extrapolation.
    return [
        ("control",{}),
        ("nominal-typ",dict(pair="typ")),
        ("dynamic",dict(dynamic=True)),
        ("dynamic-long",dict(dynamic=True,v=16,t=1.15)),
        ("inlet-low",dict(v=10,corner="hot")),
        ("dip",dict(v=8,corner="hot")),
        ("high",dict(v=16)),
        ("high-long",dict(v=16,t=1.15)),
        ("high-long-hot",dict(v=16,t=1.15,corner="hot",loss=.0229845)),
        ("long-typ",dict(v=16,t=1.15,pair="typ")),
        ("guarded-write",dict(v=16,t=1.15,amp=WRITE+.010)),
        ("limit-budget",dict(v=16,t=1.15,amp=.912)),
        ("limit-external",dict(v=16,t=1.15,amp=.930)),
        ("limit-typ",dict(v=16,t=1.15,amp=.930,pair="typ")),
        ("bias-write",dict(v=16,t=1.15,bias=.9,corner="fast",loss=.012375)),
        ("bias-limit",dict(v=16,t=1.15,bias=.9,corner="fast",loss=.012375,amp=.930)),
        ("late-limit",dict(v=16,t=1.15,bias=.9,corner="fast",delay=150,amp=.930)),
        ("early-limit",dict(v=16,t=1.15,bias=.9,corner="fast",delay=50,amp=.930)),
        ("small-bank",dict(v=16,t=1.15,corner="fast",bias=.9,loss=.012375,bank="fast",cf=.25,soft=1.75,tol=-1)),
        ("large-bank",dict(v=10,t=.85,corner="hot",lf=1.2,loss=.024605625,bank="slow",cf=1.47,ref=1.218,tol=1)),
        ("short-command",dict(v=16,t=.85,ref=1.218,corner="fast",lf=1.2,loss=.012375,tol=1,pair="max")),
        ("sag-8",dict(sag=8.,dt=2.5)),
        ("crank-5",dict(sag=5.,dt=2.5)),
    ]


def frontier():
    # Resolve the sign INSIDE the inclusive 930 mA limit. Exact minimum
    # inductance is unknown. The 15% and 20% droop rows are adverse controls.
    w=dict(v=16,t=1.15,bias=.9,corner="fast",loss=.012375,amp=.912)
    return [
        ("reserved",w),
        ("edge",dict(w,amp=.926)),
        ("low-pair",dict(w,bank="fast",cf=.20,soft=1.75,tol=-1)),
        ("high-pair",dict(w,bank="slow",cf=1.56,soft=1.75,tol=1)),
        ("extra-15",dict(w,bias=.85)),
        ("extra-20",dict(w,bias=.80)),
        ("edge-15",dict(w,bias=.85,amp=.926)),
        ("edge-20",dict(w,bias=.80,amp=.926)),
    ]


def verify_plan(v,t,corner,pair,dt,lf,bias,amp,cf,delay,dynamic,sag,loss,extra=False):
    biases=(1.,.95,.9,.85,.8) if extra else (1.,.95,.9)
    ceramic=(.20,1.56,.6) if extra else (.25,.6,1.47)
    check(8<=v<=16 and .85<=t<=1.15 and corner in ("room","hot","fast")
          and pair in PAIRS and dt in (.3125,.625,1.25,2.5) and lf in (.8,1.2)
          and bias in biases and cf in ceramic and delay in (50,100,150)
          and loss in (.012375,.0165,.0229845,.024605625) and sag in (None,5.,8.)
          and WRITE<=amp<=.930 and (not dynamic or (amp==WRITE and sag is None)), "trial bounds")


def main():
    step=sys.argv[4:]==["step"]
    extra=sys.argv[4:]==["frontier"] or step
    check(extra or len(sys.argv)==4,"arguments")
    prefix="step-" if step else "frontier-" if extra else ""
    work,board,report=map(lambda x:Path(x).resolve(),sys.argv[1:4])
    check(__debug__ and Path.cwd()==B and not work.exists() and
          not work.is_relative_to(HERE.parents[2]) and not work.is_relative_to(board),"fresh external scratch")
    review=HERE.parents[1]/"reviews/B3-E9/66abbcd"
    replay=json.loads(report.read_text())
    check(replay["scope"]=="issued E913 geometry" and len(replay["cases"])==12,"requires full guarded replay")
    for key,h in replay["inputs"].items():
        check(digest(board/key[6:] if key.startswith("board/") else B/key)==h,key)
    ctrl=replay["cases"][0]
    check(ctrl["result"]["periods"]==566 and ctrl["result"]["cut_load"]==138,"control")
    indep=list(csv.DictReader((review/"native-screen-HOLD.csv").open()))
    for native,issued in zip(indep,replay["cases"],strict=True):
        for key,val in issued["summary"].items():
            if key=="other_flags":
                check(not val and not native[key],"flags")
            elif isinstance(val,str):
                check(native[key]==val,key)
            else:
                check(math.isclose(float(native[key]),val,rel_tol=1e-7,abs_tol=1e-9),key)
    sys.path.insert(0,str(B/"tools"))
    from power import prepare
    prepare(work)
    import split_pair as model
    edge=json.loads((B/"checks/power/edge-resolution.json").read_text())
    check(replay["source_sha256"]==edge["uninstrumented_source_sha256"],"wrong source")
    evidence=dict(status="HOLD",parent_tree=FROZEN,guarded_replay_sha256=digest(report),
                  solver_sha256=compile_meter(model,edge),bindings={})
    stock=model.parts.copy()
    source=model.sets["main"]
    original=model.run
    meter=work/"phase.txt"
    results=[]
    readings=[]
    full=[]
    generated={mpn:bind_trial(work,mpn,stock,model.iso.bind) for mpn in LEADS}
    for mpn in LEADS:
        if step and mpn!="7443551181":
            continue
        values,contract=generated[mpn]
        evidence["bindings"][mpn]=contract
        judge=judge_for(model,values)

        def run_case(name,*,v=14,t=1.,corner="room",pair="min",dt=1.25,lf=.8,bias=1.,amp=WRITE,
                     cf=.6,bank="nom",ref=1.181,tol=0,soft=4.75,delay=100,dynamic=False,sag=None,loss=.0165):
            verify_plan(v,t,corner,pair,dt,lf,bias,amp,cf,delay,dynamic,sag,loss,extra)
            args=deepcopy(ctrl["stimulus"])
            args[0].update(corner=corner,line=len(source)+2)
            args[2],args[6],args[9],args[11]=dt,bank,amp,cf
            args[7]=1-(.085*5.10/(.8*4.65))/(amp-.15)
            ip,iv=PAIRS[pair]
            knobs=dict(METER14=str(meter),VDEPEND=str(int(dynamic)),I_PEAK=str(ip),I_VALLEY=str(iv),
                       BLANK_NS=str(delay),PROP_NS=str(delay))
            if sag is not None:
                knobs.update(U121_SAG=str(sag),U121_RAMP_MS="1",U121_SAG_LOAD=".15")
            model.run=lambda trial,paths:original(trial,{**paths,**knobs})
            # Bias multiplier is independent of the exact nominal model binding.
            model.parts.update(values,L121=values["L121"]*bias)
            source.append(dict(source[0],source_V=str(v),ton_scale=str(t),coil_DCR_ohm=str(loss),
                               L_fraction=str(lf),reference_V=str(ref),soft_start_ms=str(soft),
                               RA_sign=str(tol),CA_sign=str(tol),CB_sign=str(tol)))
            meter.unlink(missing_ok=True)
            try:
                r=model.one(tuple(args))
            finally:
                source.pop()
                model.run=original
                model.parts.update(stock)
            m=read_windows(meter,sag)
            steady=m["write"]
            check(steady["early"]==r["cut_load"] and steady["starts"]==r["periods"]+1 and
                  0<steady["shunt_A"]<.008 and abs(steady["leak_A"]-.00096)<1e-8,"allocation or counts")
            if not dynamic:
                check(abs(steady["external_A"]-amp)<2e-5,"PWM average")
            if name=="control":
                if mpn==CONTROL:
                    for k,value in r.items():
                        saved=ctrl["result"][k]
                        check(math.isclose(value,saved,rel_tol=1e-8,abs_tol=1e-10)
                              if type(saved) in (int,float) else value==saved,("control",k,value,saved))
                check("cycle" not in judge(r),"invalid cycle control")
                for key,limit in (("delayed_peak_ceiling_A","Isat_A"),("loaded_rms_A","Irms_A")):
                    check("cycle" in judge(dict(r,**{key:values[limit]})),key)
                for bad in [dict(v=16.01),dict(t=1.151),dict(amp=.931),dict(lf=.79),
                            dict(bias=.899),dict(loss=0),dict(delay=151),dict(pair="other")]:
                    refuse(lambda: run_case("must-refuse",**bad))
            if extra:
                check(r["R121"]==23700*1.0092 and steady["mean_IL_A"]<.930 and
                      (amp>.912 or steady["mean_IL_A"]+.010<.930),"inclusive ceiling")
            flags=judge(r)
            if mpn==CONTROL:
                check(flags==model.judge(r),"judge changed")
            for phase,reading in m.items():
                readings.append(dict(mpn=mpn,case=name,phase=phase,**reading))
            full.append(dict(mpn=mpn,case=name,env={k:x for k,x in knobs.items() if k!="METER14"},
                             solver=r,sag_extra=Path(str(meter)+".sag").read_text() if sag else None))
            low=min(r["lo"+p] for p in "PAST")
            high=max(r["hi"+p] for p in "PAST")
            # Use conservative maximum of every corner including drift and extension.
            thermal_A=min(.930,amp+.008+.010)
            tj,pp,overhead=thermal(values["L121"]*.8*bias,values["R121"])(v,thermal_A,False)
            dcr=values["DCR_max_25C_ohm"]*{.012375:.75,.0165:1.,.0229845:1.393,.024605625:1.49125}[loss]
            margin=steady["peak_headroom_mA"]
            recovered=m.get("recovered",m["settled"])
            rec_ok=(recovered["starts"]>=2 and recovered["min4_V"]>=4.9005
                    and recovered["max4_V"]<=5.0995 and recovered["early"]==0)
            check(0<r["periods"] and math.isfinite(margin),"empty window")
            row=dict(mpn=mpn,case=name,vin_V=v,ton_scale=t,corner=corner,peak_A=ip,valley_A=iv,
                     delay_ns=delay,dt_ns=dt,lf=lf,bias=bias,effective_uH=LEADS[mpn][0]*lf*bias,
                     dcr_mOhm=1000*dcr,pair_uF=round(66*cf,4),bank=bank,soft_ms=soft,tol_sign=tol,
                     ref_V=ref,external_A=steady["external_A"],inclusive_A=steady["mean_IL_A"],
                     cuts=r["cut_load"],periods=r["periods"],detect=steady["detected"],
                     veto_ns=steady["blocked_ns"],write_margin_mA=margin,step_margin_mA=m["step"]["peak_headroom_mA"],
                     four_low_V=low,four_high_V=high,rail_margin_mV=1000*min(low-4.9005,5.0995-high),
                     fb_mV=r["ripple_mV"],fb_margin_mV=r["ripple_mV"]-13,
                     min_period_ns=r["short_ns"],off_slack_ns=r["regulated_off_slack_ns"],
                     max_Hz=r["settled_max_Hz"],whole_peak_A=r["whole_peak_A"],rms_A=r["loaded_rms_A"],
                     delay_to_Isat_A=values["Isat_A"]-r["delayed_peak_ceiling_A"],
                     rms_margin_A=values["Irms_A"]-r["loaded_rms_A"],I10_margin_A=LEADS[mpn][-1]-r["whole_peak_A"],
                     copper_loss_mW=r["loaded_rms_A"]**2*dcr*1000,thermal_A=thermal_A,
                     tj_room_path_margin_C=125-60-43.4*tj,tj_adverse_margin_C=125-60-70*tj,
                     recovery_ok=rec_ok,judge_flags=" ".join(flags),status="HOLD")
            results.append(row)
            print(mpn,name,round(margin,3),r["cut_load"],flags,rec_ok,flush=True)
            return row
        if step:
            # Isolate the short excursion on the best steady-state trial.
            point=dict(frontier())["low-pair"]
            for title,kw in [("step-625",dict(dt=.625)),("step-312",dict(dt=.3125)),
                             ("step-fast-trip",dict(dt=.625,delay=50)),
                             ("step-real",dict(amp=WRITE)),("step-vdep",dict(amp=WRITE,dynamic=True)),
                             ("step-nobias",dict(bias=1.)),("step-at25",dict(corner="room",loss=.0165)),
                             ("step-hot",dict(corner="hot",loss=.0229845))]:
                run_case(title,**dict(point,**kw))
            continue
        plan=frontier() if extra else cases()
        for name,params in plan:
            run_case(name,**params)
        # Only refine the nearest unsettled peak decision for each physical part.
        pool=[r for r in results if r["mpn"]==mpn and r["dt_ns"]==1.25 and r["peak_A"]==1.25]
        nearest=min(pool,key=lambda r:abs(r["write_margin_mA"]))
        if abs(nearest["write_margin_mA"])<35:
            for dt in (.625,.3125):
                run_case(nearest["case"]+"-refine-"+str(dt),dt=dt,**dict(plan)[nearest["case"]])
    save(OUT/(prefix+"cases-HOLD.csv"),results)
    save(OUT/(prefix+"phases-HOLD.csv"),readings)
    evidence.update(cases=full,negative_controls="binding only" if extra else
                    "per binding and control, see windings.py and compare.py")
    (OUT/(prefix+"trial-HOLD.json")).write_text(json.dumps(evidence,indent=1,allow_nan=False)+"\n")
    print(len(results),"cases",len(readings),"phases HOLD")


if __name__=="__main__":
    main()
