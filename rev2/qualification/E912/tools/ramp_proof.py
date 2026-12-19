"""Reproduce the failures found after the first power pass on the same stimuli as the candidate."""
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product

from isolation import parts,run,exercise,conditions,clean_env,sets,work,power
from results import require,table,pack
from model import simulate

native=parts.copy()
require((native["R121"],native["R124"],native["R122"],native["R123"],round(1e6*native["L121"]))==
        (23700,8450,22000,261000,6),"model binding")
small=dict(native,L121=5.6e-6,DCR_max_25C_ohm=.010,Irms_A=12,Isat_A=23,R121=22100,R122=22100,R124=8250)
first=dict(native,R121=23200,R124=8450)

# Under the earlier ramp network this is a three-flag hard start. A change
# in supplementary flags never permits it to pass the voltage test.
hard=[]
for name,v in (("5.6 uH",small),("selected",native)):
    for mode in ("fullIssued","fullHalf","fullCap"):
        case,paths=conditions(sets["main"][4133],"hot")
        require(case["bank_start"]=="hard_connected","4135")
        if mode=="fullHalf":case["dt_ns"]=float(case["dt_ns"])/2
        if mode=="fullCap":
            cf=float(case["C_fraction"])
            case["output_fraction"]=.20 if cf<=.35 else 1.56 if cf>=1.1 else .60
        env={**clean_env(),**{k:paths[k] for k in ("I_PEAK","I_VALLEY","LS_R")}}
        env.update(LEGS="2",LOAD_DELAY_NS="0")
        r=simulate(power/"passives",v,case,env=env)
        require(not r["pass"] and r["min_V"]<4.9 and r["short_ns"]<1000+1+2*float(case["dt_ns"]),r)
        require(r["reason"]==("rail frequency ripple" if v is small else "rail frequency"),r)
        if v is small:require(abs(r["ripple_mV"]-(12.9663559977 if mode=="fullHalf" else 12.984176688))<1e-6,r)
        hard.append(dict(design=name,mode=mode,line=4135,corner="hot",**r))
table("checks/regulator/4135.csv",hard)


def targets():
    for job in exercise():
        name,s,i,k,cf,dt,shift,bias,pol,loss,fb,*_=job
        if name=="coupled" and i==1124:yield job
        if name=="leak" and i in (2488,2500,231) and cf in (.2,.25) and fb==.0092 and bias in (25,100):yield job
    for s,i,k in (("main",1866,"hot"),("main",1867,"hot"),("uvlo",1124,"hot")):
        for cf,delay,dt,sign in product((.2,1.56),(100,150),(5.,1.25),(-1,1)):
            yield ("wave",s,i,k,cf,dt,0,25,1,.96,.0052,delay,0.,sign,-sign,.03237 if i!=1867 else .12)


data=[]
trials=list(targets())
require(Counter(t[0] for t in trials)=={"leak":24,"coupled":72,"wave":48},"grid")
with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
    for name,v in (("5.6 uH",small),("6 uH first",first),("selected",native)):
        parts.update(v)
        test=list(pool.map(run,trials))
        fails=Counter((r["family"],r["reason"]) for r in test if not r["pass"])
        data.extend(dict(prototype=name,R122=v["R122"],L_uH=1e6*v["L121"],**r) for r in test)
        print(name,len(test),fails,min(r["ripple_mV"] for r in test),
              min(r["floor_guard_mV"] for r in test),min(r["high_guard_mV"] for r in test))
path=work/"results/late-trials.csv"
table(path,data)
pack(path,"checks/regulator/late-trials.csv.gz")
early,prior,final=(data[i:i+144] for i in range(0,432,144))
require(sum(r["family"]=="coupled" and r["reason"]=="ripple" for r in early)==18 and
        any(r["family"]=="wave" and r["reason"]=="frequency" for r in early),"missed mixed-polarity controls")
require(sum(r["family"]=="leak" and r["reason"]=="rail" for r in prior)==3,"leak controls")
require(all(r["pass"] and not r["reason"] and r["original"] and r["cycles"]>=3 and
            r["floor_guard_mV"]>=0 and r["high_guard_mV"]>=0 and r["ripple_mV"]>=13 and
            r["short_ns"]>=1001+2*r["dt_ns"] and r["regulated_off_slack_ns"]>=-1.e-4 for r in final),"mixed trials")

# Another ramp attempt improved the coincident PWM case but crossed
# the lower voltage guard under the adverse shunt-current test.
runs=[]
points=[t for t in exercise() if t[0]=="leak" and t[2] in (2488,2500,231)
        and t[4]==.2 and t[7]==100 and t[10]==.0092]
require(len(points)==6,"ramp witness")
with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
    for ohm,failed in ((7870,5),(8060,1),(8250,0),(8450,0),(8660,0)):
        parts.update(native,R124=ohm)
        sample=list(pool.map(run,points))
        require(sum(not r["pass"] for r in sample)==failed,"ramp / drift interaction")
        if ohm==8060:
            bad,=[r for r in sample if not r["pass"]]
            require(bad["line"]==2500 and abs(bad["floor_guard_mV"]+.05264189)<1.e-6,"lost low corner")
        if ohm==native["R124"]:
            require(min(r["floor_guard_mV"] for r in sample)>.11 and min(r["high_guard_mV"] for r in sample)>2.2,
                    "nominal and stressed ramp")
        runs.extend(dict(R124_nominal=ohm,**r) for r in sample)
parts.update(native)
table("checks/regulator/ramp-drift.csv",runs)
