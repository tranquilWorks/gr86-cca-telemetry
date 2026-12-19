"""Targeted CAM-bound E9.15 comparisons. Run from E913 in fresh external scratch."""
from copy import deepcopy
import csv
import json
import math
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parents[1]
F = HOME.with_name("E914")
sys.path.insert(0, str(F/"tools"))
from windings import B, CONTROL, LEADS, check, digest, bind_trial, judge_for, thermal
from compare import save, frontier, WRITE, PAIRS, verify_plan
from meter import compile_meter, read_windows
from bindings import bind, LEAD
from observe import equip, collect

REVIEW = HOME.parents[1]/"reviews/B3-E9/3747ddd"
REPLAY = REVIEW.parent/"66abbcd/controlled-replay-HOLD.json"
SCREEN = REVIEW/"timing-screen-HOLD.csv"
PIN = {
    F/"tools/compare.py": "7dea9e39f5308713d144f277e3cec1b3dbfbf8fd8e9f7bd235ea12af2470b344",
    F/"tools/meter.py": "0d9e5c23ab3180715c1de6d8afb6a1c6b15907b6fbb845f570729fdac4fea89f",
    F/"tools/windings.py": "8689a08a3bafc66c4ac8bd0d387a73a414c12e332af7e0c0b255f5943ff4e68f",
    REPLAY: "61b81dcb8aa5ebf57de803bb063152a966bab2a7d568bafed9307a953770bc45",
    SCREEN: "5aa9d41825545ff47f2c7610328fa1b5fc1e5815e6996165e2b65c37fafdc701",
}


def plan(group, r):
    f = dict(frontier())
    lo, hi = f["low-pair"], f["high-pair"]
    if group == "match":
        for name, base, fine in (("high-pair",hi,.625),("low-pair",lo,.3125)):
            for dt in (1.25, fine):
                yield name, dict(base, dt=dt)
    elif group == "corners":
        for name, base in (("low",lo), ("high",hi)):
            for title, alt in [
                    ("forced",dict(amp=WRITE)), ("dynamic",dict(amp=WRITE,dynamic=True)),
                    ("hot-lowline",dict(v=10,loss=.024605625,corner="hot")),
                    ("hot-highline",dict(loss=.0229845,corner="hot")),
                    ("short",dict(t=.85,ref=1.218,lf=1.2,bias=1.)),
                    ("slow-rise",dict(soft=4.75)), ("delay50",dict(delay=50)),
                    ("delay150",dict(delay=150)), ("bias20",dict(bias=.8)),
                    ("typ",dict(pair="typ")), ("maximum",dict(pair="max"))]:
                yield name+"-"+title, dict(base, **alt)
        yield "hot-restart",dict(hi,sag=5.,dt=2.5,corner="hot",loss=.024605625)
        yield "hot-dip",dict(lo,sag=8.,dt=2.5,corner="hot",loss=.024605625)
    elif group == "reserve":
        for title, base in (("low",lo),("high",hi)):
            for name, kw in [
                ("command-early",dict(t=.85,bias=.8)),
                ("room",dict(corner="room",loss=.0165)),
                ("no-bias",dict(bias=1.)), ("bias15",dict(bias=.85,dt=.625)),
                ("blank-fast",dict(delay=50,prop=150)), ("prop-fast",dict(delay=150,prop=50)),
                ("boundary",dict(amp=.926)), ("over",dict(amp=.930)),
                ("delay-refine",dict(delay=50,dt=.3125)),
                ("full-ceramics",dict(other=1.2,ref=1.218)), ("cold-short",dict(t=.85,ref=1.218)),
                ("two-nominal",dict(poly=220)), ("new-max",dict(poly=264)),
                ("aged",dict(poly=316.8,esr=.120)), ("aged-low",dict(poly=140.8,esr=.03237)),
                ("stress",dict(poly=380.16,esr=.120)),
                ("new-max-real",dict(poly=264,amp=WRITE,dynamic=True)),
                ("new-max-hot",dict(poly=264,v=10,corner="hot",loss=.024605625))]:
                yield title+"-"+name,dict(base,**kw)
        for cf in (.25,.6,1.47):
            yield "legacy-"+str(cf),dict(lo if cf<1 else hi,cf=cf)
        yield "nominal", {}
        yield "hot-restart-charge",dict(hi,sag=5.,dt=2.5,corner="hot",loss=.024605625,poly=264)
    elif group=="legs":
        # Independently integrate the two polymer branches. The inherited separate-leg
        # solver takes its drive from S rather than A. Keep these as sensitivities.
        for label,point in (("low",lo),("high",hi)):
            for name,kw in [
                    ("balanced",dict(poly=220,dt=.625)),
                    ("unequal",dict(poly=220,skew=True,dt=.625)),
                    ("maximum",dict(poly=264,ref=1.218,other=1.2,bias=.8,dt=.625)),
                    ("minimum",dict(poly=176,esr=.03237,bias=.8,soft=4.75,dt=.625)),
                    ("dynamic-write",dict(poly=264,amp=WRITE,dynamic=True,dt=.625)),
                    ("restart",dict(poly=264,sag=5.,dt=1.25,**dict(v=10,corner="hot",other=1.2,loss=.024605625))),
                    ("restart-slow",dict(poly=264,sag=5.,dt=1.25,soft=4.75,v=10,corner="hot",other=1.2,loss=.024605625)),
                    ("restart-short",dict(poly=264,sag=5.,dt=.625,t=.85,v=10,corner="hot",other=1.2,loss=.024605625))]:
                yield label+"-"+name,dict(point,**dict(dict(esr=.098),**kw))
    elif group=="refine":
        for title, point in (("high",hi),("low",lo)):
            for dt in (1.25,.625):
                yield title+"-crank",dict(point,v=10,corner="hot",loss=.024605625,esr=.098,poly=264,other=1.2,sag=5.,dt=dt)
        for dt in (.625,.3125):
            yield "low-slow-soft",dict(lo,poly=176,esr=.03237,soft=4.75,dt=dt)
            yield "low-reserve",dict(lo,bias=.8,poly=264,esr=.098,other=1.2,delay=50,dt=dt)
        yield "high-short-crank",dict(hi,v=10,corner="hot",loss=.024605625,esr=.098,poly=264,other=1.2,sag=5.,dt=1.25,t=.85)
        yield "high-short-dip",dict(hi,v=10,corner="hot",loss=.024605625,esr=.098,poly=264,other=1.2,sag=8.,dt=1.25,t=.85)
    elif group=="challenge":
        # Challenge the smallest nominal bank with fast PWM, shortened transitions,
        # maximum additional L loss and independent delay extremes. Hold the ceiling.
        for label,base in (("low",lo),("high",hi)):
            for title,kw in [
                ("fast-edges",dict(move=15,edge=10,pwm=2,dt=.3125)),
                ("bias20-edges",dict(move=15,edge=10,pwm=2,dt=.3125,poly=176,bias=.80)),
                ("dip-refine",dict(poly=160,esr=.040,dt=.3125)),
                ("slow-soft",dict(poly=176,esr=.03237,soft=4.75,dt=.625)),
                ("hot-soft",dict(poly=264,esr=.098,soft=4.75,v=10,loss=.024605625,corner="hot")),
                ("long-max",dict(poly=316.8,ref=1.218,other=1.2,esr=.120,bias=.80,dt=.3125)),
                ("combined-high",dict(poly=380.16,ref=1.218,other=1.2,esr=.120,bias=.8,dt=.625)),
                ("short-max",dict(t=.85,ref=1.218,lf=1.2,bias=1.,dt=.625,other=1.2,poly=264)),
                ("short-hot",dict(t=.85,corner="hot",loss=.024605625,v=10,ref=1.218,dt=.625)),
                ("low-late",dict(delay=50,prop=150,bias=.80,dt=.625,poly=264,other=1.2)),
                ("fast-trip",dict(delay=50,prop=50,bias=.8,dt=.625,poly=264,other=1.2)),
                ("vdep-hot",dict(v=10,corner="hot",loss=.024605625,amp=WRITE,dynamic=True,move=15,edge=10,pwm=2,dt=.3125)),
                ("cold12",dict(v=12,ref=1.218,poly=264,other=1.2)),
                ("room14",dict(v=14,t=1.,corner="room",loss=.0165,ref=1.218,poly=220)),
                ("cold-dip",dict(v=16,sag=8.,dt=2.5)),
                ("hot-restart",dict(v=10,corner="hot",loss=.024605625,poly=264,other=1.2,sag=5.,dt=2.5))]:
                yield label+"-"+title,dict(base,**dict(dict(esr=.098),**kw))
    elif group=="isolate":
        # Same current allocation, fitted geometry. Vary only one parameter at a time before combining.
        for label,base in (("low",lo),("high",hi)):
            for title,kw in [
                ("matched",dict(dt=.3125 if label=="low" else .625)),
                ("rated",dict(poly=220,dt=.625)), ("max",dict(poly=264,dt=.625)),
                ("ref",dict(ref=1.218,poly=264)), ("other",dict(other=1.2,poly=264)),
                ("both",dict(ref=1.218,other=1.2,poly=264,dt=.625)),
                ("hot10",dict(v=10,corner="hot",loss=.024605625,poly=264,dt=.625)),
                ("loaded",dict(v=10,corner="hot",loss=.024605625,poly=264,amp=WRITE,dynamic=True)),
                ("bias",dict(bias=.85,dt=.3125))]:
                yield label+"-"+title,dict(base,**kw)
        yield "restart",dict(hi,poly=264,corner="hot",loss=.024605625,dt=2.5,sag=5.)
    elif group=="small":
        for label,base in (("low",lo),("high",hi)):
            for title,kw in [
                ("matched",dict(dt=.625)), ("rated",dict(poly=220,esr=.098,dt=.625)),
                ("max",dict(poly=264,esr=.098,dt=.625)), ("min",dict(poly=176,esr=.03237,dt=.3125)),
                ("bias20",dict(bias=.8,poly=176,esr=.098,dt=.625)),
                ("aged",dict(poly=316.8,esr=.120)), ("stress",dict(poly=380.16,esr=.120)),
                ("both",dict(ref=1.218,other=1.2,poly=264,esr=.098,dt=.625)),
                ("fast",dict(ref=1.218,t=.85,other=1.2,poly=176,esr=.098,dt=.625)),
                ("hot10",dict(v=10,corner="hot",loss=.024605625,poly=264,esr=.098)),
                ("aged-hot",dict(v=10,corner="hot",loss=.024605625,poly=316.8,esr=.120,other=1.2)),
                ("forced",dict(poly=220,amp=WRITE,esr=.098)),
                ("loaded",dict(poly=264,amp=WRITE,dynamic=True,esr=.098))]:
                yield label+"-"+title,dict(base,**kw)
        yield "restart",dict(hi,poly=264,corner="hot",loss=.024605625,dt=2.5,sag=5.,esr=.098)
    elif group == "poly":
        for title, base in (("low",lo),("high",hi)):
            for name, kw in [
                ("match",dict(dt=.625)), ("forced",dict(amp=WRITE)),
                ("dynamic",dict(amp=WRITE,dynamic=True)), ("new-min",dict(poly=176,esr=.03237,dt=.3125)),
                ("new-max",dict(poly=264,esr=.063,dt=.625)), ("nominal",dict(poly=220,esr=.063)),
                ("aged",dict(poly=316.8,esr=.120)), ("aged-low",dict(poly=140.8,esr=.120)),
                ("short",dict(t=.85,ref=1.218)), ("hot",dict(v=10,corner="hot",loss=.024605625)),
                ("delay",dict(delay=50,poly=264,esr=.063)),
                ("combined",dict(poly=264,esr=.063,other=1.2,ref=1.218,dt=.625)),
                ("bias20",dict(bias=.80,poly=176,esr=.063)),
                ("stress",dict(poly=380.16,esr=.120))]:
                yield title+"-"+name,dict(base,**kw)
        yield "hot-restart",dict(hi,sag=5.,dt=2.5,corner="hot",loss=.024605625,poly=264,esr=.063)
    else:
        raise ValueError(group)


def main():
    work, board = map(lambda x: Path(x).resolve(),sys.argv[1:3])
    group, = sys.argv[3:]
    check(__debug__ and Path.cwd()==B and not work.exists() and
          not work.is_relative_to(HOME.parents[2]) and not work.is_relative_to(board),"fresh external scratch")
    for path,h in PIN.items():
        check(digest(path)==h, path)
    replay=json.loads(REPLAY.read_text())
    for key,h in replay["inputs"].items():
        check(digest(board/key[6:] if key.startswith("board/") else B/key)==h,key)
    ctrl=replay["cases"][0]
    check(ctrl["result"]["periods"]==566 and ctrl["result"]["cut_load"]==138,"control")
    sys.path.insert(0,str(B/"tools"))
    from power import prepare
    prepare(work)
    import split_pair as model
    edge=json.loads((B/"checks/power/edge-resolution.json").read_text())
    check(replay["source_sha256"]==edge["uninstrumented_source_sha256"],"wrong source")
    parent=compile_meter(model,edge)
    check(parent==json.loads((F/"power/trial-HOLD.json").read_text())["solver_sha256"],"meter14")
    detail=group in ("refine","legs")
    delayed=detail or group in ("small","isolate","challenge")
    evidence=dict(status="HOLD", group=group, replay=digest(REPLAY), inputs=replay["inputs"],
                  original=replay["source_sha256"], parent=parent, solver=equip(model,delayed,detail), bindings={})
    stock=model.parts.copy()
    source=model.sets["main"]
    original=model.run
    meter=work/"phase.txt"
    results=[]
    readings=[]
    full=[]
    generated={mpn:bind_trial(work,mpn,stock,model.iso.bind) for mpn in (CONTROL, LEAD)}
    selections=[(LEAD,r,100) for r in (23700,22100,21500)]
    if group=="match":
        selections.insert(0,(CONTROL,23700,100))
    if detail or group in ("reserve","poly","isolate","small","challenge"):
        selections=[(LEAD,21500,{"poly":47,"small":10,"challenge":10,"refine":10,"legs":10}.get(group,100))]
    for key in selections:
        mpn,ron,can=key
        values,contract=bind(work,key,generated[mpn],model.iso.bind)
        evidence["bindings"]["-".join(map(str,key))]=contract
        judge=judge_for(model,values)

        def run_case(name,*,v=14,t=1.,corner="room",pair="min",dt=1.25,lf=.8,bias=1.,amp=WRITE,
                     cf=.6,bank="nom",ref=1.181,tol=0,soft=4.75,delay=100,dynamic=False,sag=None,loss=.0165,
                     poly=160,esr=.040,other=.5,prop=None,move=100,edge=50,pwm=50,skew=False):
            verify_plan(v,t,corner,pair,dt,lf,bias,amp,cf,delay,dynamic,sag,loss,cf in (.20,1.56) or bias<.9)
            check(prop in (None,50,100,150) and 140.8<=poly<=380.16 and .03237<=esr<=.120
                  and other in (.5,1.2) and soft in (1.75,3.,4.75), 'limits')
            args=deepcopy(ctrl["stimulus"])
            args[0].update(corner=corner,line=len(source)+2)
            args[2],args[6],args[9],args[11]=dt,bank,amp,cf
            if group=="challenge":
                check(move>=15 and edge>=10 and pwm>=2,"slew scope")
                args[0].update(move=move)
                args[0]["pwm"][2]=pwm
                args[10]=edge
            args[7]=1-(.085*5.10/(.8*4.65))/(amp-.15)
            ip,iv=PAIRS[pair]
            knobs=dict(METER14=str(meter),VDEPEND=str(int(dynamic)),I_PEAK=str(ip),I_VALLEY=str(iv),
                       BLANK_NS=str(delay),PROP_NS=str(prop or delay))
            if sag is not None:
                knobs.update(U121_SAG=str(sag),U121_RAMP_MS="1",U121_SAG_LOAD=".15")
            if group=="legs":
                u=can*poly/220
                legs=(8,12,.03237,.098,15,15) if skew else (u,u,esr,esr,15,15)
                check(8<=min(legs[:2])<=max(legs[:2])<=12 and sum(legs[:2])==2*u,"split population")
                knobs.update(zip(("CAN_A_UF","CAN_B_UF","CAN_A_R","CAN_B_R","A_NH","B_NH"),map(str,legs),strict=True))
            model.run=lambda trial,paths:original(trial,{**paths,**knobs})
            # Bias multiplier is independent of the exact nominal model binding.
            model.parts.update(values,L121=values["L121"]*bias)
            source.append(dict(source[0],source_V=str(v),ton_scale=str(t),coil_DCR_ohm=str(loss),
                               L_fraction=str(lf),reference_V=str(ref),soft_start_ms=str(soft),
                               poly_uF=str(poly),poly_ESR=str(esr),C_fraction=str(other),
                               RA_sign=str(tol),CA_sign=str(tol),CB_sign=str(tol)))
            meter.unlink(missing_ok=True)
            try:
                r=model.one(tuple(args))
            finally:
                source.pop()
                model.run=original
                model.parts.update(stock)
            m=read_windows(meter,sag)
            collect(meter,m,delayed,detail)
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
            check(math.isclose(r["R121"],ron*(1.0092 if t>1 else .9908 if t<1 else 1.))
                  and math.isclose(r["C131_uF"]+r["C136_uF"],2*can*poly/220) and
                  (skew or r["C131_uF"]==r["C136_uF"]), "wrong effective binding")
            if group=="legs":
                # Keep solver output untouched. It labels the lumped input values even
                # when CAN_A/B override them. Record active overrides explicitly.
                check(min(r["C131_rms_A"],r["C136_rms_A"],r["CAN_peak_A"])>0,"leg integration")
            flags=judge(r)
            if mpn==CONTROL:
                check(flags==model.judge(r),"judge changed")
            for phase,reading in m.items():
                readings.append(dict(mpn=mpn,ron=ron,can=can,case=name,dt_ns=dt,phase=phase,**reading))
            full.append(dict(mpn=mpn,ron=ron,can=can,case=name,env={k:x for k,x in knobs.items() if k!="METER14"},
                             settings=source[0]["bank_start"],solver=r,sag_extra=Path(str(meter)+".sag").read_text() if sag else None))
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
            row=dict(mpn=mpn,ron=ron,can=can,case=name,vin_V=v,ton_scale=t,corner=corner,peak_A=ip,valley_A=iv,
                     delay_ns=delay,prop_ns=prop or delay,dt_ns=dt,other=other,poly_uF=2*can*poly/220,esr_ohm=esr,
                     actual_R=r["R121"],requested_A=amp,dynamic=dynamic,sag_V=sag,lf=lf,bias=bias,effective_uH=LEADS[mpn][0]*lf*bias,
                     dcr_mOhm=1000*dcr,pair_uF=round(66*cf,4),bank=bank,soft_ms=soft,tol_sign=tol,
                     ref_V=ref,external_A=steady["external_A"],inclusive_A=steady["mean_IL_A"],
                     startup_cuts=m["startup"]["early"],startup_A=m["startup"]["max_IL_A"],cuts=r["cut_load"],periods=r["periods"],detect=steady["detected"],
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
            print(mpn,ron,can,name,round(margin,3),r["cut_load"],flags,rec_ok,flush=True)
            return row

        if mpn==CONTROL:
            run_case("control")
        else:
            for name,kw in plan(group,ron):
                run_case(name,**kw)
    save(work/"cases-HOLD.csv",results)
    save(work/"phases-HOLD.csv",readings)
    evidence.update(cases=full)
    (work/"solver-HOLD.json").write_text(json.dumps(evidence,indent=1,allow_nan=False)+"\n")
    print(group,len(results),"cases",len(readings),"phases HOLD")


if __name__=="__main__":
    main()
