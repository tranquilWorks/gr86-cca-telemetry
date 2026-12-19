"""Independent scalar and physical readback. Only accepts the retained HOLD evidence."""
import csv
import json
import math
from pathlib import Path
import sys
from windings import HERE, LEADS, CONTROL, B, digest, check

p=HERE/"power"
raw=HERE.parents[1]/"reviews/B3-E9/66abbcd/controlled-replay-HOLD.json"


def load(f):
    return json.loads(f.read_text())


def geometry(main,left,right):
    ref=load(main/"evidence/board.json")
    seal=load(raw)["inputs"]
    out={}
    for key in ("geometry.json","evidence/board.json"):
        check(digest(main/key)==seal["board/"+key],key)
    for path,mpn in zip([left,right],list(LEADS)[1:],strict=True):
        obj=load(path/"evidence/board.json")
        check(load(main/"geometry.json")==load(path/"geometry.json"),"track or via change")
        check(obj["fp"]["L121"]["value"]==f"{LEADS[mpn][0]:g}u /20%","identity")
        obj["fp"]["L121"]["value"]=ref["fp"]["L121"]["value"]
        a,=[x for x in obj["texts"] if x not in ref["texts"]]
        b,=[x for x in ref["texts"] if x not in obj["texts"]]
        check(a[0]=="GR86 R2D TRIAL" and b[0]=="GR86 R2D E9.13" and a[1:]==b[1:],"legend")
        a[0]=b[0]
        check(obj==ref,"trial physical delta")
        out[mpn]=dict(geometry=digest(path/"geometry.json"),native_extract=digest(path/"evidence/board.json"),
                      unchanged="tracks, vias, pads, zones, poses and all text except rear ID and L121 value",
                      records={k:len(ref[k]) for k in ("fp","t","v","p","z")})
    (p/"geometry-HOLD.json").write_text(json.dumps(out,indent=2)+"\n")


def measurements():
    by={k:{} for k in LEADS}
    stats={}
    for pre,n,m in [("",75,462),("frontier-",28,168),("step-",8,48)]:
        ev=load(p/(pre+"trial-HOLD.json"))
        check(ev["guarded_replay_sha256"]==digest(raw) and len(ev["cases"])==n,pre)
        cases=list(csv.DictReader((p/(pre+"cases-HOLD.csv")).open()))
        phases=list(csv.DictReader((p/(pre+"phases-HOLD.csv")).open()))
        lookup={(r["mpn"],r["case"],r["phase"]):r for r in phases}
        check(len(lookup)==len(phases)==m,"phase count")
        for row,data in zip(cases,ev["cases"],strict=True):
            part,name=row["mpn"],row["case"]
            s=data["solver"]
            check((part,name)==(data["mpn"],data["case"]) and name not in by[part],"bad key")
            check(row["status"]=="HOLD" and data["env"]["PROP_NS"]==row["delay_ns"],"hold or timing")
            for phase,key in [("write","write_margin_mA"),("step","step_margin_mA")]:
                w=lookup[part,name,phase]
                margin=1e3*(float(row["peak_A"])-float(w["max_IL_A"]))
                check(abs(margin-float(row[key]))<1e-7 and float(w["us"])==1000.,key)
                if phase=="write":
                    check(float(w["starts"])==s["periods"]+1 and float(w["early"])==s["cut_load"],"counts")
            check((name=="crank-5")==bool(row["judge_flags"]),"unexpected guard flags")
            if name!="crank-5":
                check(all(4.9005<=s["lo"+k]<=s["hi"+k]<=5.0995 for k in "PAST") and
                      s["regulated_off_slack_ns"]>=-1e-4 and 0<s["settled_max_Hz"]<=1e6 and
                      s["ripple_mV"]>=13 and s["short_ns"]>=1001+2*s["dt_ns"],"guard")
            check(s["loaded_rms_A"]<LEADS[part][3] and s["delayed_peak_ceiling_A"]<LEADS[part][4],
                  "component limits")
            by[part][name]=row
        stats[pre or "base"]={"runs":n,"windows":m,
            "veto_ns":sum(float(r["blocked_ns"]) for r in phases),
            "max_advance_ns":max(float(r["cut_advance_max_ns"]) for r in phases)}
    ctrl=by[CONTROL]["control"]
    check(float(ctrl["cuts"])==138 and float(ctrl["periods"])==566 and
          float(ctrl["write_margin_mA"])< -170,"missing control")
    check(float(by["7443551151"]["low-pair-refine-0.3125"]["write_margin_mA"])<0,"15.4 boundary")
    check(-17<float(by["7443551181"]["step-312"]["step_margin_mA"])< -16,"18 boundary")
    # Independent ideal CCM on-slope screen. Excludes transient offsets, so cannot authorize any winding.
    k=(16-4.9005)*23700*1.0092*1.15*1e6/(2.5e9*16)
    results=dict(status="HOLD",studies=stats,ideal_uH_A=k,ideal_min_uH_at_930mA=k/(2*(1.25-.930)),
                 local_path_budget_V=12-10-.720,windings={})
    for part,table in by.items():
        u=LEADS[part][0]
        valid=[r for r in table.values() if r["case"]!="crank-5"]
        checks={}
        for key in ("write_margin_mA","step_margin_mA","fb_margin_mV","rail_margin_mV","off_slack_ns",
                    "min_period_ns","delay_to_Isat_A","rms_margin_A","I10_margin_A","tj_room_path_margin_C",
                    "tj_adverse_margin_C","max_Hz","copper_loss_mW","veto_ns","cuts"):
            fn=max if key in ("max_Hz","copper_loss_mW","veto_ns","cuts") else min
            r=fn(valid,key=lambda r:float(r[key]))
            checks[key]=[round(float(r[key]),6),r["case"]]
        results["windings"][part]=dict(ideal_margin_mA_at_930mA={
            str(b):round(1000*(1.25-.930-k/(2*u*.80*b)),5) for b in (1,.9,.85,.8)},
            recovery_screen_misses=[r["case"] for r in valid if r["recovery_ok"]!="True"],
            numerical_guard_excluding_crank_only=checks)
    return json.dumps(results,indent=2,allow_nan=False)+"\n"


if __name__=="__main__":
    if len(sys.argv)==4:
        geometry(*map(Path,sys.argv[1:]))
        (p/"decision-HOLD.json").write_text(measurements())
    else:
        check(len(sys.argv)==1 and (p/"decision-HOLD.json").read_text()==measurements(),"decision drift")
    print("PASS readback of 111 runs, 678 windows. No qualified winding.")
