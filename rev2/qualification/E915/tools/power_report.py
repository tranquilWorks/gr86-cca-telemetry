"""Read every solver and phase result. Keep negative witnesses. No simulation or approval."""
from collections import defaultdict
import csv
import io
import json
import math
from pathlib import Path
import sys

from timing import HOME, F, REPLAY, SCREEN, PIN, WRITE
from bindings import valid, RON, POLY
from windings import check, digest, thermal, LEADS, CONTROL

P=HOME/"power"
GROUPS=dict(match=13,corners=72,reserve=41,poly=29,isolate=19,small=27,challenge=32,refine=10,legs=16)
LENGTH=dict(startup=5850,pre=150,step=1000,write=1000,release=750,settled=250,sag=29000,recovered=4000)
METERS=("9f376324310907cfc0f3d410493d6a7364351cc57e6c407072572e4f0265c60f",
        "6b6045ae7404828365993a60d8ca2dda8aefc9af9a69bb37ca481269a037142e",
        "7d0de47e260cdcb584ebd68b02e5b6152e5b3a000d72fcddf180c967c312ed53")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def emit(path,rows,write):
    buf=io.StringIO()
    w=csv.DictWriter(buf,rows[0],lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow({k:round(x,9) if type(x)==float else x for k,x in row.items()})
    if write:
        path.write_bytes(buf.getvalue().encode())
    check(path.read_bytes()==buf.getvalue().encode(),path)


def near(x,y):
    return str(x)==str(y) or math.isclose(float(x),float(y),abs_tol=1e-9,rel_tol=1e-8)


def screen(rows,phases):
    original=read(SCREEN)
    out=[]
    for i,(x,y) in enumerate(zip(rows[1:],original,strict=True),1):
        names=("L121_MPN case R121_nominal_ohm dt_ns R121_simulated_ohm startup_early_ends startup_peak_A "
               "step_margin_mA write_margin_mA write_early_ends max_settled_Hz min_period_ns feedback_mV "
               "regulated_four_min_V regulated_four_max_V").split()
        fields=("mpn case ron dt_ns actual_R startup_cuts startup_A step_margin_mA write_margin_mA cuts "
                "max_Hz min_period_ns fb_mV four_low_V four_high_V").split()
        z=dict(zip(names,(x[k] for k in fields),strict=True))
        z["step_early_ends"]=phases[6*i+2]["early"]
        check(set(y)==set(z)|{"basis","disposition"} and y["basis"]=="native-only" and
              y["disposition"]=="HOLD" and all(near(v,y[k]) for k,v in z.items()),("screen",i))
        out.append(dict(incoming_line=i+1,**z,comparison="MATCH",disposition="HOLD"))
    check(len(out)==12 and float(rows[0]["cuts"])==138 and float(rows[0]["periods"])==566,"controls")
    return out


def worst(rows,key,op=max):
    return op(float(row[key]) for row in rows)


def summarize(key,rows):
    group,scope,phase=key
    w=max(rows,key=lambda r:float(r["max_IL_A"]))
    lo=worst(rows,"min4_V",min)
    hi=worst(rows,"max4_V")
    reg=phase not in ("startup","crank5")
    pg=[r for r in rows if "pg5_count" in r]
    return dict(configuration=group,scope=scope,phase=phase,samples=len(rows),peak_case=w["id"],
        peak_A=float(w["max_IL_A"]),reserve_mA=float(w["min_to_1250_mA"]),
        max_detect=worst(rows,"detected"),max_cuts=worst(rows,"early"),
        cut_cases=sum(float(r["early"])>0 for r in rows),
        max_advance_ns=worst(rows,"cut_advance_max_ns"),max_blocked_us=worst(rows,"blocked_ns")/1000,
        min4_V=lo,max4_V=hi,upper_mV=(5.0995-hi)*1000,lower_mV=(lo-4.9005)*1000 if reg else "",
        period_ns=worst(rows,"period_ns",min),period_reserve_ns=worst(rows,"period_reserve",min),
        off_ns=worst(rows,"off_ns",min),off_slack_ns=worst(rows,"slack_ns",min),
        max_guard_from_us=worst(rows,"guard_from_us"),max_drawdown_mV=worst(rows,"rise_drawdown_mV"),
        max_raw_drawdown_mV=worst(rows,"raw_drawdown_mV"),max_raw_PG_falls=worst(rows,"pg_typ_down"),
        pg5_samples=len(pg),max_pg5_falls=worst(pg,"pg5_falls") if pg else "",
        max_U121_reset_us=worst(rows,"reset_us"),max_pg5_rise_us=worst(pg,"pg5_last_us") if pg else "",
        max_input_A=worst(rows,"input_peak_A"),max_input_rms_A=worst(rows,"input_rms_A"),status="HOLD")


def intervals():
    # Same envelope as E912 rectifier.current_bound. Test continuous duty separately.
    result=[]
    for mpn,rons in ((CONTROL,[23700]),("7443551181",list(RON))):
        for r in rons:
            loss=thermal(LEADS[mpn][0]*1e-6*.8*(1 if mpn==CONTROL else .8),r)
            for load in (WRITE+.018,.930):
                for i in range(24):
                    lo=10+i*.25
                    hi=lo+.25
                    _,pp,extra=loss(hi,load,False)
                    watts=(load**2+pp**2/12)*(.6+.6*(5+.6*load)/(lo-.6*load))+extra
                    amps=(5.1*load+watts+.10)/lo+.010
                    check(all(loss(v,load,False)[0]<=watts+1e-12 for v in (lo,(lo+hi)/2,hi)),"thermal bound")
                    result.append(dict(mpn=mpn,R121_ohm=r,load_A=load,low_V=lo,high_V=hi,pp_A=pp,
                        internal_W=watts,max_path_K_W=65/watts,theta43_margin_K=65-43.4*watts,
                        theta70_margin_K=65-70*watts,F101_A=amps,F101_run_mA=(.600-amps)*1000,
                        F101_peak_mA=(.800-amps)*1000,F1_with_screen_mA=(1.8-.9-amps)*1000,status="HOLD"))
    return result


def main(write=False):
    check(__debug__ and all(digest(p)==h for p,h in PIN.items()),"control input changed")
    ref=json.loads(REPLAY.read_text())
    sealed=json.loads((F/"power/trial-HOLD.json").read_text())
    groups=defaultdict(list)
    configs=defaultdict(list)
    pins={}
    legs=[]
    count=0
    all_ids=set()
    for group,n in GROUPS.items():
        cases=read(P/f"{group}-cases-HOLD.csv")
        phases=read(P/f"{group}-phases-HOLD.csv")
        raw=json.loads((P/f"{group}-solver-HOLD.json").read_text())
        variant=2 if group in ("refine","legs") else int(group in ("small","isolate","challenge"))
        check(raw["inputs"]==ref["inputs"] and raw["replay"]==digest(REPLAY)
              and raw["original"]==ref["source_sha256"] and raw["parent"]==sealed["solver_sha256"]
              and raw["solver"]==METERS[variant] and raw["status"]=="HOLD" and raw["group"]==group
              and n==len(cases),group)
        if group=="match":
            emit(P/"independent-HOLD.csv",screen(cases,phases),write)
            res,expected=raw["cases"][0]["solver"],ref["cases"][0]["result"]
            check(res.keys()==expected.keys() and all(near(v,expected[k]) for k,v in res.items()),"meter control")
        pi=iter(phases)
        for c,d in zip(cases,raw["cases"],strict=True):
            mpn=c["mpn"]
            ron,can=int(c["ron"]),int(c["can"])
            key=f"{mpn}-{ron}-{can}"
            v=raw["bindings"][key]
            check(pins.setdefault(key,v)==v and v["timing"]==list(RON[ron]) and v["polymer"]==list(POLY[can]),key)
            valid(dict(v,C131=2*can*1e-6,C136=can*1e-6,R121=ron),(mpn,ron,can),
                  v["original"]["catalog"],"C861245" if ron==23700 else "",tuple(v["options"]))
            r=d["solver"]
            h=float(c["dt_ns"])
            env=d["env"]
            scale=float(c["ton_scale"])
            check(near(ron*(1.0092 if scale>1 else .9908 if scale<1 else 1.),r["R121"])
                  and near(c["pair_uF"],66*r["cf"]) and near(c["requested_A"],r["load_A"])
                  and all(near(env[k],c[f]) for k,f in (("I_PEAK","peak_A"),("I_VALLEY","valley_A"),
                      ("BLANK_NS","delay_ns"),("PROP_NS","prop_ns")))
                  and (env["VDEPEND"]=="1")== (c["dynamic"]=="True")
                  and env.get("U121_SAG","")==c["sag_V"],"case / environment mismatch")
            label=f'{group}/{c["case"]}/{h:g}'
            check((key,label) not in all_ids and all(str(d[k])==c[k] for k in ("case","mpn","ron","can"))
                  and near(r["dt_ns"],h) and near(c["actual_R"],r["R121"])
                  and near(r["C131_uF"]+r["C136_uF"],c["poly_uF"])
                  and near(float(c["lf"])*float(c["bias"])*LEADS[mpn][0],c["effective_uH"])
                  and r["residual"]<1e-7 and c["status"]=="HOLD",label)
            all_ids.add((key,label))
            if group=="legs":
                a=d["env"]
                check(near(float(a["CAN_A_UF"])+float(a["CAN_B_UF"]),c["poly_uF"]) and
                      min(r["C131_rms_A"],r["C136_rms_A"],r["CAN_peak_A"])>0,"branches")
                legs.append(dict(case=label,**{k:a[k] for k in ("CAN_A_UF","CAN_B_UF","CAN_A_R","CAN_B_R","A_NH","B_NH")},
                    C131_rms_A=r["C131_rms_A"],C136_rms_A=r["C136_rms_A"],peak_A=r["CAN_peak_A"],
                    rms_to_474mA_A=.474-max(r["C131_rms_A"],r["C136_rms_A"]),status="HOLD"))
            scope="extension" if float(c["requested_A"])>.912 else "reserved"
            modes=list(LENGTH)[:8 if c["sag_V"] else 6]
            phases_here={}
            for phase in modes:
                p=next(pi)
                count+=1
                check(all(p[k]==c[k] for k in ("case","mpn","ron","can","dt_ns")) and p["phase"]==phase
                      and near(p["us"],LENGTH[phase]) and 0<=float(p["early"])<=float(p["detected"])
                      and near(1250-1000*float(p["max_IL_A"]),p["min_to_1250_mA"])
                      and float(p["period_ns"])>0 and float(p["off_ns"])>0,(label,phase))
                p.update(id=label,period_reserve=float(p["period_ns"])-1001-2*h)
                phases_here[phase]=p
                name=phase if phase!="sag" else "crank"+str(int(float(c["sag_V"])))
                groups[key,scope,name].append(p)
            a,w=phases_here["startup"],phases_here["write"]
            final=phases_here[modes[-1]]
            rec=(float(final["starts"])>=2 and float(final["min4_V"])>=4.9005 and
                 float(final["max4_V"])<=5.0995 and not float(final["early"]))
            check(near(c["startup_A"],a["max_IL_A"]) and near(c["startup_cuts"],a["early"])
                  and near(c["cuts"],w["early"]) and near(c["periods"],float(w["starts"])-1)
                  and near(c["fb_mV"],r["ripple_mV"]) and near(c["max_Hz"],r["settled_max_Hz"])
                  and near(c["four_low_V"],min(r["lo"+k] for k in "PAST"))
                  and near(c["four_high_V"],max(r["hi"+k] for k in "PAST"))
                  and float(w["shunt_A"])+float(w["leak_A"])<.008 and str(rec)==c["recovery_ok"],label)
            configs[key,scope].append(c)
        check(next(pi,None) is None,group)
    out=[]
    for (key,scope),cs in configs.items():
        regular=[c for c in cs if c["sag_V"]!="5.0"]
        out.append(dict(configuration=key,scope=scope,cases=len(cs),final_pass=sum(c["recovery_ok"]=="True" for c in cs),
            interruptions=sum(x["sag_V"]=="5.0" for x in cs),other_judge_flags=sum(bool(x["judge_flags"]) for x in regular),
            min_rail_mV=worst(regular,"rail_margin_mV",min),min_fb_mV=worst(regular,"fb_mV",min),
            min_fb_margin_mV=worst(regular,"fb_margin_mV",min),max_Hz=worst(regular,"max_Hz"),
            min_period_ns=worst(regular,"min_period_ns",min),min_off_slack_ns=worst(regular,"off_slack_ns",min),
            min_sat_margin_A=worst(cs,"delay_to_Isat_A",min),min_winding_rms_margin_A=worst(cs,"rms_margin_A",min),
            min_I10_margin_A=worst(cs,"I10_margin_A",min),max_winding_mW=worst(cs,"copper_loss_mW"),
            max_external_mA=1000*worst(cs,"external_A"),max_write_IL_mean_mA=1000*worst(cs,"inclusive_A"),
            requested_reserve_mA=912-1000*worst(cs,"requested_A"),status="HOLD"))
    emit(P/"limits-HOLD.csv",out,write)
    emit(P/"worst-HOLD.csv",[summarize(k,v) for k,v in groups.items()],write)
    emit(P/"branches-HOLD.csv",legs,write)
    emit(P/"supply-HOLD.csv",intervals(),write)
    design=[]
    for ron,(mpn,_) in RON.items():
        slope=(16-4.9005)*ron*1.0092*1.15/(2.5e3*16)
        for effective in (14.4,12.96,12.24,11.52):
            design.append(dict(mpn=mpn,R121_ohm=ron,lower_R=ron*.9908,upper_R=ron*1.0092,
                dissipation_bound_mW=256000/(ron*.9908),ideal_L_min_uH=slope/.64,effective_uH=effective,
                ideal_pp_A=slope/effective,ideal_930_reserve_mA=320-500*slope/effective,status="HOLD"))
    emit(P/"slope-HOLD.csv",design,write)
    print("PASS 12 matched rows, control, bindings",len(pins),"cases",len(all_ids),"windows",count,"HOLD")


if __name__=="__main__":
    check(sys.argv[1:] in ([],["--write"]),"usage")
    main(bool(sys.argv[1:]))
