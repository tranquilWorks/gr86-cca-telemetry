"""Registered adverse controls and within-part perturbations on the native U121 design."""
from concurrent.futures import ThreadPoolExecutor
import os
import json
import itertools
from pathlib import Path
import sys

from power import HOME,clean_env,retrofit
from results import table,output,require
work=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(work/"power"))
from model import arguments,bind,simulate,read
from regulated import conditions
v=bind(work/'evidence/native.xml',work/'evidence/BOM.csv')
v['C131']+=v['C136']
issued={s:read(work/'power/issued'/(s+'.csv')) for s in ('timing','uvlo','main')}
out=HOME/"checks/regulator"
from controls import prior,earlier_model
earlier_model(work,True)
from proposal import simulate as initial


def env_for(case,k,delay):
    c,env=conditions(case,k)
    env={**clean_env(),**{key:env[key] for key in ("I_PEAK","I_VALLEY","LS_R")}}
    env.update(LEGS="2",LOAD_DELAY_NS=str(delay))
    return c,env


def controls():
    # Every escaped ordinal in the pilot, including nine distinct release phases.
    yield 120,"main",1331,"fast",.20,5,0,0
    for i in (230,246,255):
        yield 220,"timing",i,"fast",.20,5,0,0
    for d in range(0,2001,250):
        yield 120,"timing",254,"fast",.25,.625,d,0
    yield 220,"timing",238,"fast",.25,.625,1500,0
    yield 220,"timing",255,"fast",.20,1.25,0,0
    for i,bias in itertools.product((2,993),(120,220)):
        yield bias,"uvlo",i,"hot",.25,2.5,0,1


def compare(job):
    bias,s,i,k,cf,step,phase,start=job
    base=issued[s][i-2]
    c,env=env_for(base,k,phase)
    c.update(dt_ns=step,output_fraction=cf)
    old_v=prior(v,bias)
    rec=dict(suite=s,line=i,corner=k,dt_ns=step,delay_ns=phase,C127_C128_uF=round(66*cf,3),trial_R137=bias,
             trial_R121=34800,trial_R124=43200,trial_R132=2200,trial_R134=10000)
    for prefix,vals,sim in (("pilot",old_v,initial),("candidate",v,simulate)):
        if start:
            env.update({key:str(val) for key,val in dict(
                R132_OHM=vals["R132"]*1.0092,R133_OHM=180000*1.0073,R134_OHM=vals["R134"]*(1-.0092),
                R135_OHM=1.5e6*(1-.033),C134_PF=1e4*1.014,C135_PF=470*1.055,
                CMP_RISE=.413,CMP_FALL=.403,CMP_BIAS_NA=25,CMP_VOL=0,CMP_IQ_UA=15).items()})
        m=sim(work/"power/passives",vals,c,env=env)
        require(m["pass"]==(prefix=="candidate"),(job,prefix,m["reason"]))
        rec[prefix+"_pass"]=m["pass"]
        rec[prefix+"_enables"]=m["enables"]
        rec[prefix+"_resets"]=m["resets"]
        # There is no rail measurement when the comparator never enabled the buck.
        if m["enables"]:
            lo=min(m["min_V"],m["pre_min_V"])
            hi=max(m["max_V"],m["pre_max_V"])
            rec.update({prefix+"_min_V":lo,prefix+"_max_V":hi,prefix+"_high_reserve_mV":(5.1-hi)*1000})
            if prefix=="pilot":require(m["reason"]=="rail" and hi>5.0995,job)
        rec[prefix+"_reason"]=("never enabled" if not m["enables"] else m["reason"])
    return rec


def perturbations():
    # Decouple load phase, Ron/feed and R124 signs across critical witnesses.
    for s,i,k in (("timing",238,"fast"),("timing",254,"fast"),("timing",230,"fast"),("main",1331,"fast"),
                  ("uvlo",605,"hot"),("uvlo",1077,"hot"),("uvlo",993,"hot"),("timing",205,"hot"),
                  ("main",2592,"hot"),("main",3056,"hot"),("timing",246,"fast"),("timing",231,"fast"),
                  ("main",2488,"hot"),("main",2500,"hot"),("main",2488,"fast"),("main",2500,"fast")):
        for cf,sign,rs,leg in itertools.product((.2,.25,1.56),(-1,1),(-1,1),(.03237,.12)):
            for step in (1.25,2.5):
                yield ("independent",s,i,k,cf,step,sign,rs,leg,0)
        for delay,cf in itertools.product(range(0,2001,125),(.20,.25)):
            yield ("phase",s,i,k,cf,1.25,None,None,.12,delay)
        for delay,cf in itertools.product((0,167,667,1111,1771),(.20,.25,1.56)):
            yield ("refine",s,i,k,cf,.3125,None,None,.12,delay)


    for s,i,k in (("timing",230,"fast"),("timing",231,"fast"),("timing",254,"fast"),
                  ("main",2488,"hot"),("main",2500,"hot")):
        for rs,sr,delay,leg in itertools.product((-1,1),(-1,1),range(0,2001,125),(.03237,.12)):
            yield ("phase+sign",s,i,k,.20,2.5,sr,rs,leg,delay)


def challenge(job,values=None):
    family,s,i,k,cf,step,sign,rs,leg,delay=job
    c,env=env_for(issued[s][i-2],k,delay)
    c.update(dt_ns=step,output_fraction=cf,poly_ESR=leg)
    if sign:
        c.update(resistor_sign=sign,RA_sign=rs)
    if values is None:values=v
    a=arguments(values,c)
    m=simulate(work/"power/passives",values,c,env=env)
    return dict(family=family,suite=s,line=i,corner=k,C_uF=round(66*cf,3),dt_ns=step,delay_ns=delay,
                each_leg_ohm=a[20],Ron_ohm=a[11],R124_ohm=a[6],min_V=min(m["min_V"],m["pre_min_V"]),
                max_V=max(m["max_V"],m["pre_max_V"]),**{f:m[f] for f in
                ("cold_peak_V","ripple_mV","min_shunt_mA","max_shunt_mA","regulated_off_slack_ns",
                 "short_ns","whole_peak_A","delayed_peak_ceiling_A","enables","resets","pass","reason")})


from controls import remote

def transient_control():
    require((v["R122"],v["R123"],v["R137"],v["R129"])==(22000,261000,390,5110),"pilot identity")
    points=[]
    for delay,dt in itertools.product((0,1625,1750,1875,2000),(5,2.5,1.25,.625,.3125)):
        for name,values in [("22k and 430",dict(remote(v),R121=21500,R124=7870,R122=22000,R137=430,R129=5600)),("candidate",v)]:
            job=("phase+sign","timing",231,"fast",.20,dt,1,-1,.03237,delay)
            result=challenge(job,values)
            points.append(dict(design=name,**result))
    table(out/"phase-control.csv",points)
    bad,=[r for r in points if r["design"]!="candidate" and r["dt_ns"]==2.5 and r["delay_ns"]==1875]
    require(not bad["pass"] and bad["reason"]=="rail" and abs(bad["max_V"]-5.10010643759)<1.e-6,bad)
    accepted=[r for r in points if r["design"]=="candidate"]
    require(len(accepted)==25 and all(r["pass"] for r in accepted),"transient peak escaped")
    print("Before",bad["max_V"],"after",max(r["max_V"] for r in accepted))

def missed_phase(pool):
    # Retain the exact failing timing and independently scan both
    # boundaries of the guard failure at four times the resolution.
    pts=[("focus","timing",i,"fast",.20,h,1,-1,.03237,d)
         for i,h,d in itertools.product((231,230),(2.5,.625),
             (0,10,20,30,40,50,60,1825,1850,1860,1870,1875,1880,1890,1900,1910))]
    pts.append(("focus","timing",231,"fast",.20,2.5,1,-1,.03237,750))
    result=[]
    require(v["R124"]==8450,"selected ramp")
    for ohm in (8250,8450):
        setting=dict(v,R124=ohm)
        rows=list(pool.map(lambda j:challenge(j,setting),pts))
        if ohm==8250:
            require(sum(not r["pass"] for r in rows)==3 and not rows[-1]["pass"] and
                    abs(rows[-1]["max_V"]-5.09974807559)<1.e-6 and
                    abs(max(r["max_V"]for r in rows)-5.09997464864)<1.e-6,"lost prior phase control")
        else:
            require(all(r["pass"]and r["max_V"]<=5.0995 for r in rows),"ramp phase guard")
        result.extend(dict(nominal_R124=ohm,**r) for r in rows)
    table(out/"ramp-phase.csv",result)


if __name__=="__main__":
    transient_control()
    with ThreadPoolExecutor(int(os.getenv("JOBS","5"))) as pool:
        missed_phase(pool)
        controls=list(pool.map(compare,controls()))
        require(len(controls)==19,"pilot controls")
        table(out/"before-after.csv",controls)
        print("Reproduced",len(controls),"pilot misses and checked paired repairs")
        data=list(pool.map(challenge,perturbations()))
        table(work/"results/independent.csv",data)
        misses=[q for q in data if not q["pass"]]
        print("Challenges",len(data),"misses",len(misses),"first",misses[:1])
        require(len(data)==2232 and not misses,"independent sign and phase")
        table(out/"independent.csv",data)
