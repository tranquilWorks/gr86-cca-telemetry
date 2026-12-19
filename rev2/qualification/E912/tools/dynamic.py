"""Independent endpoint, phase, sag and timestep challenges using native E9.12 values."""
from concurrent.futures import ThreadPoolExecutor
from checkpoint import compute
import csv
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys

from power import HOME, clean_env, retrofit
from selection import require

work = Path(sys.argv[1]).resolve()
sys.path.insert(0,str(work/"power"))
from model import arguments, bind, simulate, read
from regulated import conditions

v=bind(work/'evidence/native.xml',work/'evidence/BOM.csv')
require(v["R132"]==10000 and v["R134"]==11000,"supervisor selection")
v['C131']+=v['C136']
issued={s:read(work/'power/issued'/(s+'.csv')) for s in ('timing','uvlo','main')}
# Instrument the untouched integrator for output ripple in each of the settled windows.
src=work/'power/measure.cpp'
src.write_bytes((work/'power/passives.cpp').read_bytes())
retrofit(src,'    double preMin=100,preMax=-100;',"""    double preMin=100,preMax=-100;
    double first_rail=-1, first_enable=-1, final_enable=-1;
    std::array<Interval,4> stable;""")
retrofit(src,'        if(which==0){preMin=',"""        if(start>=0 && first_enable<0)first_enable=t;
        if(start>=0)final_enable=start;
        if(out>=4.9 && first_rail<0)first_rail=t;
        if(which>=0)stable[which].sample(out,vin,il);
        if(which==0){preMin=""")
retrofit(src,'    std::cerr<<std::setprecision(12);',"""    std::cerr<<std::setprecision(12);
    std::cerr<<first_rail*1e3<<' '<<first_enable*1e3<<' '<<final_enable*1e3;
    for(const auto &a:stable)std::cerr<<' '<<(a.hi-a.lo)*1e3;
    std::cerr<<'\\n';""")
subprocess.run(["g++","-O3","-std=c++17",src,"-o",work/"power/measure"],check=True)
def jobs():
    # Include archived high/low and newly measured adversarial rows.
    keys=set([("timing",239,"fast"),("timing",238,"fast"),("uvlo",993,"hot"),("uvlo",1025,"hot"),
              ("timing",205,"hot"),("timing",254,"fast"),("uvlo",736,"hot"),("main",2977,"hot"),("main",1331,"fast"),
              ("timing",230,"fast"),("timing",246,"fast"),("timing",255,"fast")])
    # Preserve every precharged extremum from the nine earlier optimization runs.
    keys.update(("main",i,"fast") for i in (105, 1331, 1399))
    keys.update(("main",i,"hot") for i in (1866, 1867, 2488, 2500, 2977))
    keys.update(("uvlo",i,"fast") for i in (709,))
    keys.update(("uvlo",i,"hot") for i in (196, 721, 736, 993, 1025, 1082, 1089, 1094, 1120, 1126, 1133, 1136, 1218, 1226, 1236, 1238, 1249, 1357, 1380, 1381, 1384, 1385, 1386, 1390, 1392, 1477, 1482, 1498))
    keys.update(("timing",i,"fast") for i in (149, 153, 164, 168, 180, 182, 216, 217, 230, 231, 234, 238, 239, 240, 244, 246, 247, 252, 254, 255))
    keys.update(("timing",i,"hot") for i in (14, 62, 86, 94, 149, 153, 197, 205, 231))
    for path in sorted((work/"results").glob("full*.csv")):
        data=[r for r in read(path) if r["expected"]=="True"]
        require(len(data)==13632,path)
        for name in ("lower_mV","upper_mV","short_ns","ripple_mV","regulated_off_slack_ns","regulated_ton_min_ns",
                     "max_shunt_mA","whole_peak_A","cold_peak_V","loaded_rms_A"):
            fn=max if name in ("max_shunt_mA","whole_peak_A","cold_peak_V","loaded_rms_A") else min
            r=fn(data,key=lambda r:float(r[name]))
            keys.add((r['suite'],int(r['line']),r['corner']))
    for s,i,k in sorted(keys):
        if issued[s][i-2]["bank_start"]!="precharged":continue
        for step in (2.5,.625):
            for shift in (0,250,500,750,1000,1250,1500,1750,2000):
                yield ("phase",s,i,k,step,shift,0,0,0,0)
        for c in (.20,.25,.60,1.47,1.56):
            for r in (.03237,.057,.12):
                yield ("loop",s,i,k,1.25,0,c,r,0,0)
    # Use both independent trip extremes. The local falling plateau at 8 V
    # is qualified separately from cold ignition at the harness.
    for k,i,e,step in itertools.product(("hot","fast"),(239,205),(-1,1),(5,2.5)):
        for floor,ramp in itertools.product((0,5.5,8,9,12),(.25,10)):
            yield ("sag","timing",i,k,step,0,0,0,e,(floor,ramp))
    for i,e in itertools.product((2,993),(-1,1)):
        for supply in (8,8.25,10,16):
            yield ("startup","uvlo",i,"hot",2.5,0,0,0,e,supply)


def run(job):
    study,s,i,k,step,shift,cf,esr,e,dip=job
    c,env=conditions(issued[s][i-2],k)
    env={**clean_env(),**{key:env[key] for key in ("I_PEAK","I_VALLEY","LS_R")}}
    env.update(LEGS="2",LOAD_DELAY_NS=str(shift))
    if e:
        env.update({key:str(val) for key,val in dict(
            R132_OHM=v["R132"]*(1+e*.0092),R133_OHM=180000*(1+e*.0073),R134_OHM=v["R134"]*(1-e*.0092),
            R135_OHM=1.5e6*(1-e*.033),C134_PF=1e4*(1+e*.014),C135_PF=470*(1+e*.055),
            CMP_RISE=.413 if e==1 else .4,CMP_FALL=.403 if e==1 else .397,
            CMP_BIAS_NA=e*25,CMP_VOL=0 if e==1 else .25,CMP_IQ_UA=15).items()})
    c["dt_ns"]=step
    if cf:c["output_fraction"]=cf
    if esr:c["poly_ESR"]=esr
    floor,ramp=0,0
    if study=="sag":
        c["source_V"]=12
        floor,ramp=dip
        env.update(U121_SAG=str(floor),U121_RAMP_MS=str(ramp),U121_SAG_LOAD=".85")
    if study=="startup":c["source_V"]=dip
    a=arguments(v,c)
    aux=round(v["C1401"]*float(c["C_fraction"])*1e6,6)
    local=round(a[9]*1e6,6)
    pair=round(local-aux,6)
    ratio=float(c["C_fraction"])
    expected_factor=cf or (.25 if ratio<=.35 else 1.47 if ratio>=1.1 else .60)
    require(abs(aux-22*ratio)<1e-7 and abs(pair-66*expected_factor)<1e-7,(job,aux,pair))
    rec=dict(test=study,suite=s,line=i,corner=k,dt_ns=step,delay_ns=shift,supervisor=e,
             Vin_V=a[0],C127_128_uF=pair,C1401_uF=aux,local_uF=local,each_leg_ohm=a[20],floor_V=floor,fall_ms=ramp)
    raw=subprocess.run([work/"power/measure",*map(str,a)],env=env,capture_output=True,text=True,check=True)
    first,on,last,rpre,rload,runload,_=map(float,raw.stderr.splitlines()[0].split())
    line=list(map(float,raw.stdout.splitlines()[1].split()))
    rec.update(first_4V9_ms=first,first_EN_ms=on,last_EN_ms=last,pre_pp_mV=rpre,load_pp_mV=rload,
               unload_pp_mV=runload,enables=int(line[10]),resets=int(line[11]))
    if study=="sag":
        lo,hi,vinlo,vinhi,low,high=map(float,raw.stderr.splitlines()[-1].split())
        rec.update(plateau_min_V=lo,plateau_max_V=hi,local_min_V=vinlo,local_max_V=vinhi,
                   recovered_min_V=low,recovered_max_V=high)
        # Below 6 V require loss, a single restart and recovery, never continuous regulation.
        ok=(rec["enables"]==1+int(floor<6) and rec["resets"]==int(floor<6) and
            4.9005<=low<=high<=5.0995 and (floor<6 or 4.9005<=lo<=hi<=5.0995))
        rec["pass"]=ok
    else:
        m=simulate(work/"power/passives",v,c,env=env)
        require(m["enables"]==rec["enables"] and m["resets"]==rec["resets"],job)
        rec.update(min_V=min(m["min_V"],m["pre_min_V"]),max_V=max(m["max_V"],m["pre_max_V"]),
                   FB_ripple_mV=m["ripple_mV"],off_residual_ns=m["regulated_off_slack_ns"],
                   minimum_period_ns=m["short_ns"],reason=m["reason"])
        rec["pass"]=m["pass"]
    return rec

if __name__=="__main__":
    with ThreadPoolExecutor(int(os.getenv("JOBS","8"))) as pool:
        data=compute(work,pool,run,jobs())
    out=work/'results/dynamic.csv'
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,dict.fromkeys(k for r in data for k in r),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
    print('Dynamic',len(data),'cases, adverse',sum(not r['pass'] for r in data))
    for test in ("phase","loop","startup","sag"):
        group=[r for r in data if r['test']==test]
        misses=[r for r in group if not r["pass"]]
        print(test,len(group),len(misses),misses[:1])
