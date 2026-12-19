"""Challenge branch-current transients. Connect a slew-limited series path to the native switching solver."""
from concurrent.futures import ThreadPoolExecutor
from checkpoint import compute
from itertools import product
import subprocess
import sys
import os
from pathlib import Path
from power import retrofit,clean_env
from results import HOME,require,table,read,sha,pack
work=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(work/"power"))
from model import bind,arguments
from regulated import conditions
for file,destination in (("native.xml","checks/native.xml"),("BOM.csv","assembly/BOM.csv")):
    require(sha(work/"evidence"/file)==sha(HOME/destination),destination)
v=bind(work/'evidence/native.xml',work/'evidence/BOM.csv')
v['C131']+=v['C136']
require(round(v["C102"]*1e12)==6800 and v["R114"]==620000 and
        round(1e6*sum(v[r] for r in ("C103","C121","C122","C129","C123","C133")),4)==24.6,"front model")
from controls import prior,earlier_model
earlier_model(work,False)
from intermediate import arguments as old_arguments
before=prior(v)
trial=read(work/'power/issued/uvlo.csv')[0]
src=work/'power/source.cpp'
src.write_bytes((work/'power/passives.cpp').read_bytes())
retrofit(src,'    for (long tick=0;',"""    double limit_slope=knob("C_GATE",4.7)*1e-9;
    double drive_dt=knob("GATE_MICRO",60)*1e-6/limit_slope;
    double cable=knob("HARNESS_UH",5)*1e-6;
    double path=knob("OHM",.40), upstream=0., vpass=0.;
    double protected_cap=knob("C_PROTECTED",10)*1e-6;
    double tstart=-1, treach=-1, tpeak=0., high=0., anti=0., tail=0., after=0., raw=0., margin=1e3, qpeak=0.;
    double when=0, at_vin=0, at_out=0, at_il=0, joules=0., qwatts=0.;
    const double pulse=knob("TMAX",.008);
    double t_high=0.,trace_span=0.,integral=0.,short_peak=0.;
    std::ofstream profile;
    if(const char *name=std::getenv("PULSE_DAT")){
        profile.open(name);
        profile<<std::setprecision(12);
    }
    for (long tick=0;""")
retrofit(src,"std::lround(stop_time/dt)","std::lround(pulse/dt)")
retrofit(src,"source*std::min(1.,t/.001)","std::min(source,t*drive_dt)")
retrofit(src,"double current=(drive-vin)/rsource;", """// C103 before the sense resistor and jump link. Restore finite cable L,
        // series source resistance and diode reverse blocking. Applied drive
        // is post-diode and deliberately omits gate delay before conduction.
        double gap=(drive-vpass-upstream*path);
        upstream=std::max(0.,upstream+dt*gap/cable);
        double current=(vpass-vin)/(rsource+.005);
        vpass+=dt*(upstream-current)/protected_cap;
        double main=upstream+.003;
        if(start>=0 && tstart<0)tstart=t;
        if(out>=4.9 && treach<0)treach=t;
        if(main>high){high=main;tpeak=t;at_vin=vin;at_out=out;at_il=il;}
        if(start<0)anti=std::max(anti,main);
        if(treach>=0)after=std::max(after,main);
        if(main>.8)t_high+=dt;
        if(t>.00585)tail=std::max(tail,main);
        if(start>=0) {
          integral+=dt*(on?il:0.);
          trace_span+=dt;
          if(trace_span>=5e-6-1e-15){
              if(profile.is_open()) profile<<t-tstart<<' '<<integral/trace_span<<' '<<vin<<' '<<out<<' '<<main<<std::endl;
              short_peak=std::max(short_peak,integral/trace_span);trace_span=0.;integral=0.;
          }
        }
        raw+=dt*main*main;
        if(treach>0)margin=std::min(margin,vin);
        double p=main*std::max(0.,source-vpass);
        joules+=dt*p;
        qwatts=std::max(p,qwatts);""")
retrofit(src,"    std::cerr<<std::setprecision(12);","""    std::cerr<<std::setprecision(12);
    std::cerr<<high<<' '<<anti<<' '<<after<<' '<<tail<<' '<<t_high*1e6<<' '<<tpeak*1e3<<' '<<at_vin<<' '<<at_out
     <<' '<<at_il<<' '<<tstart*1e3<<' '<<treach*1e3<<' '<<margin<<' '<<raw<<' '<<joules<<' '<<qwatts<<' '<<out<<'\\n';""")
subprocess.run(['g++','-O3','-std=c++17',src,'-o',work/'power/source'],check=True)

from controls import remote

def simulate(job,profile=None,control=False,mixed=None,activation=None):
    # The PXG pilot and the old enable circuits predate the local C1401.
    old_feed=(mixed and len(mixed)>4) or (activation and activation.get("REMOTE_OLD"))
    values=before if control else remote(v) if old_feed else v
    volts,gate,pull,cf,inductance,ohm,chip,ms,poly,dt,initial,*more=job
    c,e=conditions(trial,chip)
    c.update(source_V=volts,C_fraction=cf,output_fraction=cf,soft_start_ms=ms,poly_uF=poly,dt_ns=dt)
    env={**clean_env(),**{key:e[key] for key in ("I_PEAK","I_VALLEY","LS_R")}}
    env.update(LEGS="2",LOAD_DELAY_NS="0",C_PROTECTED=str(round(values["C103"]*1e6,3)*cf),C_GATE=str(gate),GATE_MICRO=str(pull),
               OHM=str(ohm),HARNESS_UH=str(inductance),TMAX=str(max(.006,(gate*volts/pull+5.95)*.001)))
    if profile:env["PULSE_DAT"]=str(profile)
    a=(old_arguments if control else arguments)(values,c)
    if mixed:
        ff,k,scale,sign,*alt=mixed
        if alt:
            # Exact failed 120 uF / 22.1k pilot with the former 5.6k and 430 ohm bias.
            require(alt==["PXG"] and not control,alt)
            a[19]*=1.20
        a[9]=ff*(values["C127"]+values["C128"])+(0. if old_feed else cf*values["C1401"])
        a[10]=k*values["L121"]
        a[11]=(21500 if alt else values["R121"])*(1+sign*.0092)
        if alt:a[6]*=7870/values["R124"]
        a[27]=scale
        a[29]=(5600 if alt else v["R129"])*(1-sign*.0092)
        a[50]=(430 if alt else v["R137"])*(1+sign*.010)
    a[17]=initial
    a[18]=initial
    if more:a[31],a[50],a[29]=more[0]*1e-9,more[1],more[2]
    if len(more)>3:a[10],a[11],a[27]=more[3]*1e-6,more[4],more[5]
    if len(more)>6:a[9]=more[6]*1e-6
    exe=work/'power/source'
    if activation:
        require(not control and not a[2] and not a[25] and a[13]>0,"cold branch")
        if activation.get("PREVIOUS"):
            a[6]*=7870/values["R124"]
            a[11]*=21500/values["R121"]
        env.update({k:str(u) for k,u in activation.items()})
        exe=work/'power/cold'
    r=subprocess.run([exe,*map(str,a)],env=env,capture_output=True,text=True,check=True)
    metrics=list(map(float,r.stderr.splitlines()[0].split()))
    fields=("F101_peak_A pre_EN_A after_reg_A tail_A above_limit_us peak_ms VIN_at_peak_V output_at_peak_V IL_at_peak_A "
            "EN_ms first_4V9_ms min_VIN_V I2t upper_FET_J upper_FET_W last_V").split()
    if activation:
        fields+=("GPS_peak_A GPS_at_end_V U152_start_ms U152_end_V U152_charge_A analog_peak_A "
                 "out_high_V settled_low_V settled_high_V external_A ext_ms GPS_now_A ext_V GPS_mJ ext1_A ext5_A ext50_A ext100_A gps_on_ms after_low_V after_high_V final_EN_V").split()
    return dict(post_diode_V=volts,effective_nF=gate,drive_uA=pull,fraction=cf,harness_uH=inductance,
                ohm=ohm,U121=chip,soft_ms=ms,per_poly_uF=a[19]*5e5,output_ceramic_uF=a[9]*1e6,
                C103_uF=values["C103"]*cf*1e6,C121_122_123_129_uF=a[14]*1e6,dt_ns=dt,initial_A=initial,L_uH=a[10]*1e6,ron=a[11],ton=a[27],shunt_nF=a[31]*1e9,R137=a[50],R129=a[29],
                **dict(zip(fields,metrics,strict=True)))


def studies():
    for g,p,n,u,k,ms in product((4.7,10.),(20,35,60),(0,1,2),(10.85,11.25,12.85,14.85),
                                ("hot","room","fast"),(1.75,4.75)):
        for ratio in (.60,1.,1.30):
            f,poly=((.35,160),(1.,220),(1.47,264))[n]
            yield ("gate",g,ratio,(u,g*ratio,p,f,5,.4,k,ms,poly,5,.15))
    # Include independent line and component signs and temperature extremes.
    for u,k,ratio,corner,t in product((10.85,11.25,14.85),("hot","room","fast"),(.35,.6,1.30,1.56),
                                       (0,1,2,3),(2.5,5.)):
        cf,poly,current,h,z,f,ton,L=((.35,160,20,1,.25,13.2,1.15,18),
                                      (1.56,264,60,10,.55,102.96,1.15,18),
                                      (1.56,264,20,5,.55,16.5,.85,12),
                                      (.35,160,60,5,.25,97.02,.85,12))[corner]
        yield ("uncorrelated",10.,ratio,(u,10*ratio,current,cf,h,z,k,1.75,poly,t,.15,10,220,22000,L,32000,ton,f))
    # Demand at 5 V prior to subsequent ramp. A maximum initial current is a separate forced overlap.
    for u,k,p,amp in product((10.85,13.25,14.85),("fast","hot"),(20,60),(.03,.21,.60)):
        yield ("initial",10.,1.,(u,10,p,1.,5,.40,k,1.75,220,5,amp))


    # Rewritten BOM. Guarded C0G gate spread bounds initial tolerance,
    # 125 K and additional drift. Extend input and output banks beyond nominal.
    for u,g,p,k,n,ms in product((10.85,11.25,12.85,14.85,16.),(6.3,6.8,7.3),(20,35,60),
                                ("hot","room","fast"),(0,1,2),(1.75,4.75)):
        f,poly=((.35,160),(1.,220),(1.56,264))[n]
        yield ("installed",6.8,g/6.8,(u,g,p,f,5,.40,k,ms,poly,5,.15))
    for g,p,u,corner,dt in product((6.3,7.3),(20,28,44,60),(10.85,11.55,12.85,14.85,16.),(
            (1.56,264,1.56,.8,.85,1,.5,5),(1.56,264,1.56,1.2,1.15,-1,.55,10),
            (1.56,264,1.56,1.2,1.15,-1,.25,10),(.35,264,1.56,.8,1.15,1,.25,5),
            (.35,160,.2,1.2,1.15,-1,.25,1),(.35,264,1.56,1.2,1.15,1,.55,10),
            (.35,264,1.56,1.2,1.15,-1,.55,1),(1.56,264,1.56,1.2,.85,1,.55,1)),(5,2.5)):
        f,poly,ff,k,scale,sign,z,l=corner
        yield ("mixed",6.8,g/6.8,(u,g,p,f,l,z,"fast",1.75,poly,dt,.15),(ff,k,scale,sign))
    for u,g,cf,factor,ff,k,sg,l in product((10.85,11.25,14.85,16.),(6.3,7.3),(1.56,.35),
                                            (.64,1.44,1.728),(.20,1.56),(.8,1.2),(-1.,1.),(1,10)):
        z=(u,g,60,cf,l,.25,"fast",1.75,220*factor,2.5,.15)
        yield ("stacked" if factor>1.44 else "endurance",6.8,g/6.8,z,(ff,k,1.15,sg))
        yield ("PXG",6.8,g/6.8,z,(ff,k,1.15,sg,"PXG"))
    # Bracket early loads independently of the switching regulator's later recording step.
    for g,p,initial,cf,step,k in product((6.3,7.3),(20,60),(.03,.15,.21,.6),(.20,1.56),(2.5,5.),(.8,1.2)):
        yield ("early",6.8,g/6.8,(10.85,g,p,1.56,10,.25,"fast",1.75,220*1.44,step,initial),(cf,k,1.15,-1.))
    for u,g,chip,p,amp in product((10.85,13.25,14.85),(6.3,7.3),("fast","hot"),(20,60),(.03,.21,.60)):
        yield ("loading",6.8,g/6.8,(u,g,p,1.,5,.40,chip,1.75,220,5,amp))


def study(job):
    family,part,fraction,args,*extra=job
    z=simulate(args,control=part!=6.8,mixed=extra[0] if extra else None)
    within=z["F101_peak_A"]<=.80
    require(z["EN_ms"]>0 and z["first_4V9_ms"]>z["EN_ms"] and z["I2t"]>0,z)
    return dict(study=family,gate_nominal_nF=part,gate_factor=fraction,**z,
                meets_800mA=within,meets_plus_10mA=z["F101_peak_A"]<=.79)


if __name__=='__main__':
    with ThreadPoolExecutor(int(os.getenv("JOBS","4"))) as pool:
        data=compute(work,pool,study,studies())
    table(work/"results/start-current.csv",data)
    pack(work/"results/start-current.csv","checks/protection/start-current.csv.gz")
    summaries=[]
    for key in sorted({(r['study'],r['gate_nominal_nF'],r['U121']) for r in data}):
        group=[r for r in data if (r['study'],r['gate_nominal_nF'],r['U121'])==key]
        worst=max(group,key=lambda r:r["F101_peak_A"])
        summaries.append(dict(study=key[0],C102_nF=key[1],U121=key[2],cases=len(group),
                 peak_A=worst["F101_peak_A"],F1_post_diode_V=worst["post_diode_V"],C_factor=worst["gate_factor"],
                 pre_enable_high_A=max(r["pre_EN_A"] for r in group),
                 over_800mA=sum(not r["meets_800mA"] for r in group),
                 over_with_10mA=sum(not r["meets_plus_10mA"] for r in group),
                 over_pre_enable=sum(r["pre_EN_A"]>.8 for r in group),
                 max_duration_us=max(r["above_limit_us"] for r in group),
                 max_integral_A2s=max(r["I2t"] for r in group)))
    table("checks/protection/start-summary.csv",summaries)
    # Reject any attempt to release by dropping the adverse high-limit cases.
    models=[r for r in summaries if r["study"]=="gate"]
    require(len(models)==6 and all(r["over_pre_enable"]>0 for r in models if r["C102_nF"]==4.7),models)
    require(not any(r["over_pre_enable"] for r in models if r["C102_nF"]==10.),models)
    require(any(r["over_800mA"] for r in models if r["C102_nF"]==10.),"lost startup control")
    base=[r for r in data if r["study"] in ("installed","mixed")]
    require(len(base)==1450 and len(data)==4806,"inrush coverage")
    failed=[r for r in data if r["study"]=="PXG" and abs(r["per_poly_uF"]-172.8)<1e-6]
    require(len(failed)==256 and sum(not r["meets_800mA"] for r in failed)==14,"PXG fails")
    base.extend(r for r in data if r["study"] in ("loading","endurance") or
                r["study"]=="early" and r["initial_A"]<=.15)
    require(len(base)==2098,"expanded inrush coverage")
    print("F101",len(base),"candidate rows, peak",max(r["F101_peak_A"] for r in base))
    require(all(r["meets_plus_10mA"] for r in base),"800 mA with 10 mA reserve")
