"""Independent score of every KCL, perturbation and separate-can run. Never promote a failed CCM check."""
from collections import Counter
from pathlib import Path
import math
import sys
from results import require,read,table,HOME,sha
from regulator import manifest

def score(path,group):
    a=read(path)
    counts={
      "pilot":{"leak":960,"coupled":576,"delay":576},
      "aging":{"collapsed":12,"matched":12,"asymmetric":1920,"endurance":384,"film":192},
      "full":{"full":13664}}
    require(Counter(r["family"] for r in a)==counts[group],(group,len(a)))
    index=manifest()
    if group=="full":
        require(Counter((r["suite"],int(r["line"]),r["corner"]) for r in a)==Counter(index.keys()),group)
    def control(r):
        return r["family"]=="film" or float(r["fb_error"])>.0052
    dcm=[]
    groups=[]
    for j,r in enumerate(a):
        name=r["family"]
        key=(r["suite"],int(r["line"]),r["corner"])
        base=index[key]
        def x(k):
            z=float(r[k])
            require(math.isfinite(z),(key,k,z))
            return z
        require(r['expected']==str(base["bank_start"]!="hard_connected"),key)
        require(x("fb_error") in (.0052,.0062,.0072,.0092) and (x("fb_error")==.0052 or name=="leak"),key)
        if r["expected"]=="False":
            require(group=="full" and r["pass"]=="False" and "rail" in r["reason"]
                    and (x("low_V")<4.9 or x("high_V")>5.1),(key,r["reason"]))
            continue
        # All non-hard starts must satisfy the same electrical and timing
        # limits, including elevated drift and compounded aging extremes.
        if name=="film":
            require(51.19<=x("C131_uF")<=172.81 and 51.19<=x("C136_uF")<=172.81,key)
        require(4.9005<=x("low_V")<=x("high_V")<=5.0995 and x("cold_peak_V")<=5.1,key)
        require(x("enables")==1 and x("resets")==0 and r["original"]=="True",(key,r["reason"]))
        require(.130<=x("min_shunt_mA")<=x("max_shunt_mA")<=30,key)
        require(0<x("whole_peak_A")<=x("delayed_peak_ceiling_A")<14 and 0<x("loaded_rms_A")<12,key)
        require(0<x("settled_max_Hz")<=1e6 and x("regulated_off_slack_ns")>=-1e-4,key)
        require(50<x("regulated_ton_min_ns")<=x("regulated_ton_max_ns")<=10000,key)
        err=2*x("dt_ns")+1
        if r["reason"]=="no-CCM":
            # Low load was added as a separate experiment. It must enter DCM.
            # Keep failed CCM classification, verify all complete pulses independently.
            require(r["pass"]=="False" and name=="delay" and x("load_A") in (.4,.6) and x("cycles")<3,key)
            require(x("periods")>100 and x("loaded_zero_current_starts")>0 and x("all_mV")>=13,key)
            require(x("loaded_period_min_ns")>=1000+err and
                    50+err<=x("regulated_ton_min_ns")<=x("regulated_ton_max_ns")<=10000-err,key)
            dcm.append(r)
        else:
            require(r["pass"]=="True" and not r["reason"] and x("cycles")>=3,(key,r["reason"]))
            require(x("ripple_mV")>=13 and x("short_ns")>=1000+err,key)
            require(50+err<=x("sw_min_ns")<=x("sw_max_ns")<=10000-err,key)
        require(0<x("R124_peak_V")<25 and 0<x("R124_avg_W")<.025 and 0<x("R137_peak_W")<.025,key)
        require(0<x("C125_peak_V")<8 and 0<x("C126_peak_V")<12.5,key)
        if name in ("matched","asymmetric","endurance"):
            require(63.99<=x("C131_uF")<=144.01 and 63.99<=x("C136_uF")<=144.01,key)
            require(0<x("C131_rms_A")<.5 and 0<x("C136_rms_A")<.5 and 0<x("CAN_peak_A")<2,key)
        if name=="matched":
            u=a[j-1]
            require(u["family"]=="collapsed" and (u["suite"],int(u["line"]),u["corner"])==key,key)
            for k in ("low_V","high_V","all_mV","loaded_rms_A","whole_peak_A","cycles","short_ns","ripple_mV"):
                require(abs(x(k)-float(u[k]))<1.e-8,(key,k))
    if group=="pilot":
        require(len(dcm)==84 and sum(control(r) for r in a)==720,"independent loads")
        # The revised pair must also pass all 720 elevated drift cases.
        # paired_leak.py replays the prior 11 failures on that same grid.
        require(all(r["pass"]=="True" and not r["reason"] and
                    4.9005<=float(r["low_V"])<=float(r["high_V"])<=5.0995 and
                    float(r["short_ns"])>=1001+2*float(r["dt_ns"]) and
                    float(r["ripple_mV"])>=13 for r in a if control(r)),"drift matrix")
    if group=="full":require(sum(r["expected"]=="False" for r in a)==32,"hard start")
    for name in counts[group]:
        for tag,f in (("selected",lambda r:r["expected"]=="True" and not control(r) and not r["reason"]),
                      ("DCM no-CCM recorded",lambda r:r["reason"]=="no-CCM"),
                      ("additional sensitivity",control),("hard start",lambda r:r["expected"]=="False")):
            rows=[r for r in a if r["family"]==name and f(r)]
            if not rows:continue
            v=dict(study=name,population=tag,n=len(rows),raw_failures=sum(r["pass"]=="False" for r in rows))
            for k in ("low_V","high_V","cold_peak_V","loaded_rms_A","whole_peak_A","all_mV","loaded_period_min_ns",
                      "C131_rms_A","C136_rms_A","CAN_peak_A","R124_peak_V","R124_avg_W","C125_peak_V","C126_peak_V","R137_peak_W"):
                fn=min if k in ("low_V","all_mV","loaded_period_min_ns") else max
                v[k]=fn(float(r[k]) for r in rows)
            groups.append(v)
    require(sum(v['n'] for v in groups)==len(a),group)
    return groups

if __name__=="__main__":
    w=Path(sys.argv[1])
    totals=[]
    for group in (sys.argv[2:] or ["pilot","aging","full"]):
        for r in score(w/"results"/("coupled-"+group+".csv"),group):
            print(*list(r.values())[:4])
            totals.append(r)
    if len(sys.argv)==2:
        for f,d in [("native.xml","checks/native.xml"),("BOM.csv","assembly/BOM.csv")]:
            require(sha(w/"evidence"/f)==sha(HOME/d),f)
        table("checks/regulator/independent-bias.csv",totals)
