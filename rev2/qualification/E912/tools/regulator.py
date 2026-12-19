"""Rescore individual model results against the immutable stimulus manifests and pack all raw rows."""
import csv
import json
import math
import sys
from pathlib import Path
from results import HOME,BASE,require,sha,read,table,pack,output
from power import SOURCE,DIGESTS,OPTIONS
from collections import Counter

MODES=("fullIssued","fullHalf","fullCap")
ROOT=HOME/'checks/regulator'
SOURCES=("timing","uvlo","main")

def manifest():
    d={}
    for s in SOURCES:
        src=f"power/issued/{s}.csv"
        require(sha(SOURCE/src)==DIGESTS[src],src)
        for i,row in enumerate(read(SOURCE/src),2):
            for k in ("hot","fast"):
                d[s,i,k]=row
    require(len(d)==13664,"changed stimulus manifest")
    return d

def check_row(r,case,mode):
    key=r["suite"],r["line"],r["corner"]
    require(",".join(r[n] for n in "ron ra cb rt rb n poly cap L".split())==OPTIONS,key)
    for k,t in r.items():
        if k not in ("suite","corner","expected","pass","reason","original","permissible_threshold_pair"):
            require(math.isfinite(float(t)),(key,k,t))
    def n(k):
        return float(r[k])
    expected=case["bank_start"]!="hard_connected"
    require(r["expected"]==str(expected) and r["pass"]==str(expected), (mode,key,r["reason"]))
    dt=float(case["dt_ns"])*(.5 if mode=="fullHalf" else 1.)
    require(n("step_ns")==dt and n("shift_ns")==0,key)
    rawlo=min(n("pre_min_V"),n("min_V"))
    rawhi=max(n("pre_max_V"),n("max_V"))
    require(abs(n("lower_mV")-1000*(rawlo-4.90))<1e-7 and abs(n("upper_mV")-1000*(5.10-rawhi))<1e-7,key)
    margin=2*dt+1.
    if not expected:
        # All hard starts must still fail the rail without using a guard band.
        # Reconstruct corroborating violations separately. The old string pair
        # discarded main 4135 hot when it also missed the ripple requirement.
        flags=["rail"]
        require(rawlo<4.9 or rawhi>5.1,key)
        require(n("cycles")>=3 and 50+margin<=n("sw_min_ns")<=n("sw_max_ns")<=10000-margin,key)
        if n("short_ns")-margin<1000:flags.append("frequency")
        if n("ripple_mV")<13:flags.append("ripple")
        require(r["reason"]==" ".join(flags),key)
        return
    require(4.9005<=rawlo<=rawhi<=5.0995 and n("cold_peak_V")<=5.10,key)
    require(n("enables")==1 and n("resets")==0 and n("cycles")>=3,key)
    phases=["pre","loaded","unloaded"]
    if case["bank_start"].startswith("controlled"):
        phases.append("late")
    require(all(n(ph+"_starts")>=2 for ph in phases),key)
    require(n("ripple_mV")>=13 and n("short_ns")>=1000+margin and 0<n("settled_max_Hz")<=1e6,key)
    require(50+margin<=n("sw_min_ns")<=n("sw_max_ns")<=10000-margin,key)
    require(50<n("regulated_ton_min_ns")<=n("regulated_ton_max_ns")<=10000,key)
    require(n("regulated_off_slack_ns")>=-1.e-4,key)
    require(.130<=n("min_shunt_mA")<=n("max_shunt_mA")<=30,key)
    require(r["permissible_threshold_pair"]=="True" and 0<n("whole_peak_A")<=n("delayed_peak_ceiling_A")<n("winding_Isat_A")==14,key)
    require(0<n("loaded_rms_A")<n("winding_Irms_A")==12,key)
    require(r["original"]=="True" and not r["reason"],key)

def audit(work):
    ROOT.mkdir(exist_ok=True)
    for name,p in [("BOM.csv","assembly/BOM.csv"),("native.xml","checks/native.xml")]:
        require(sha(work/"evidence"/name)==sha(HOME/p),p)
    cases=manifest()
    report={}
    witnesses=[]
    raw={}
    for mode in MODES:
        src=work/f"results/{mode}.csv"
        rows=read(src)
        require(len(rows)==len(cases),mode)
        for row,(key,c) in zip(rows,cases.items(),strict=True):
            require((row['suite'],int(row['line']),row['corner'])==key,(mode,key))
            check_row(row,c,mode)
        good=[r for r in rows if r["pass"]=="True"]
        controls=[r for r in rows if r["pass"]=="False"]
        require(len(good)==13632 and len(controls)==32,mode)
        require(Counter(r["reason"] for r in controls)=={"rail":8,"rail frequency":24},mode)
        # Replay 4135 hot at the rejected 5.6 uH, 22.1k and 8.25k combination
        # independently. Its third flag depends on the fitted ramp network.
        target,=[r for r in controls if (r["suite"],r["line"],r["corner"])==("main","4135","hot")]
        require(target["reason"]=="rail frequency" and float(target["ripple_mV"])>=13,mode)
        stats=dict(negative_reasons=dict(Counter(r["reason"] for r in controls)),expected_pass=len(good),negative_fail=len(controls),result_sha256=sha(src))
        for metric in ("lower_mV","upper_mV","ripple_mV","short_ns","min_shunt_mA","regulated_ton_min_ns",
                       "regulated_off_slack_ns","max_shunt_mA","loaded_rms_A","whole_peak_A","settled_max_Hz",
                       "cold_peak_V","current_limit_cutoffs","regulated_ton_max_ns"):
            fn=min if metric in ("lower_mV","upper_mV","ripple_mV","short_ns","min_shunt_mA","regulated_ton_min_ns","regulated_off_slack_ns") else max
            r=fn(good,key=lambda t:float(t[metric]))
            case=cases[r['suite'],int(r['line']),r['corner']]
            fraction=float(case["C_fraction"])
            uF=13.2 if mode=="fullCap" and fraction<=.35 else 16.5 if fraction<=.35 else 102.96 if mode=="fullCap" and fraction>=1.1 else 97.02 if fraction>=1.1 else 39.6
            stats[metric]=float(r[metric])
            witnesses.append(dict(run=mode,metric=metric,value=r[metric],C127_C128_uF=uF,Vin_V=case["source_V"],
                                  step_A=case["step_A"],start=case["bank_start"],
                                  C1401_uF=round(22*fraction,6),local_uF=round(uF+22*fraction,6),**r))
        stats["limiting_rows"]=sum(int(r["current_limit_cutoffs"])>0 for r in good)
        stats["minimum_active_ceiling_margin_A"]=min(float(r["delayed_peak_ceiling_A"])-float(r["whole_peak_A"]) for r in good)
        stats["least_rejected_control_V"]=max(float(r["min_V"]) for r in controls)
        report[mode]=stats
        raw[mode]=good
        pack(src,ROOT/(mode+".csv.gz"))
    shifts=[]
    for a,b in zip(raw["fullIssued"],raw["fullHalf"],strict=True):
        for m in ("lower_mV","upper_mV","ripple_mV"):
            shifts.append((abs(float(a[m])-float(b[m])),m,a["suite"],a["line"],a["corner"]))
    report["half_step_largest_change_mV"]={m:max(x for x in shifts if x[1]==m)
                                         for m in ("lower_mV","upper_mV","ripple_mV")}
    table(ROOT/"extremes.csv",witnesses)
    dynamic=read(work/"results/dynamic.csv")
    for test in ("phase","loop","sag","startup"):
        group=[r for r in dynamic if r["test"]==test]
        require(group and all(r["pass"]=="True" for r in group),(test,[r for r in group if r["pass"]!="True"][:2]))
        stats=dict(cases=len(group))
        for r in group:
            n=lambda k:float(r[k])
            require(0<n("first_EN_ms")<n("first_4V9_ms")<5.85,r)
            if test=="sag":
                low=n("floor_V")<6
                require(n("enables")==1+low and n("resets")==int(low) and
                    4.9005<=n("recovered_min_V")<=n("recovered_max_V")<=5.0995,r)
                require(low or 4.9005<=n("plateau_min_V")<=n("plateau_max_V")<=5.0995,r)
            else:
                require(n("enables")==1 and n("resets")==0 and 4.9005<=n("min_V")<=n("max_V")<=5.0995,r)
                require(n("FB_ripple_mV")>=13 and n("minimum_period_ns")>=1001+2*n("dt_ns")
                        and n("off_residual_ns")>=-.0001 and not r["reason"],r)
        if test=="startup":
            require(len(group)==16 and sum(r["Vin_V"]=="8.0" for r in group)==4,test)
        elif test=="sag":
            require(len(group)==160 and sum(r["resets"]=="1" for r in group)==64,test)
        else:
            require(len(group)>200,test)
        for field in ("first_4V9_ms","first_EN_ms","pre_pp_mV","load_pp_mV","unload_pp_mV",
                      "min_V","max_V","FB_ripple_mV","off_residual_ns","recovered_min_V","recovered_max_V"):
            if not group[0][field]:
                continue
            z=[float(r[field]) for r in group]
            stats[field]=[min(z),max(z)]
        report[test]=stats
    require({float(r["C127_128_uF"]) for r in dynamic}=={13.2,16.5,39.6,97.02,102.96},"effective C")
    for r in dynamic:
        f=float(cases[r["suite"],int(r["line"]),r["corner"]]["C_fraction"])
        require(abs(float(r["C1401_uF"])-22*f)<1.e-7 and
                abs(float(r["local_uF"])-float(r["C127_128_uF"])-22*f)<1.e-7,r)
    require({float(r["dt_ns"]) for r in dynamic}=={.625,1.25,2.5,5.},"timesteps")
    table(ROOT/"dynamic.csv",dynamic)
    output(ROOT/"summary.json",report)
    print("PASS",3*len(cases),"issued, half step and extended capacitance rows including 96 hard-start controls,",len(dynamic),"directed cases")
    for m in MODES:
        print(m,*(round(report[m][k],6) for k in ("lower_mV","upper_mV","ripple_mV","regulated_off_slack_ns")))

if __name__=="__main__":
    audit(Path(sys.argv[1]).resolve())
