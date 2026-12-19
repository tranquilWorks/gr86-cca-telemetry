"""Directly couple TPS709 and legacy ADP121 and MIC5504 charging, R906 and TPS22953 startup into the F101 solver.
These are bounded device sensitivities. The ramp and limit at low headroom need scope verification.
"""
from concurrent.futures import ThreadPoolExecutor
from checkpoint import compute
from itertools import product
import os,sys,subprocess
from inrush import simulate,work,src,retrofit
from results import HOME,fitted,require,table,pack

p,n=fitted()
def bank(net,refs):
    actual=sorted(r for r in p if r.startswith("C") and n[r].get("1")==net and n[r].get("2")=="GND")
    require(actual==sorted(refs.split()),(net,actual))
    def uf(r):
        a=p[r]['Value'].split()[0]
        return float(a[:-1])*dict(n=.001,u=1.)[a[-1]]
    return round(sum(map(uf,actual)),6)

require(bank("5V_ANALOG","C531 C901 C902 C905 C906 C907")==6.1 and
        bank("GPS_3V3","C402 C403 C405")==4.9 and bank("GPS_5V_IN","C401")==10 and
        bank("3V3_ISO_IN","C161")==.1 and bank("3V3_VIN","C151 C152 C162")==492.22 and
        bank("+5V","C1402 C1408")==20 and bank("5V_SOURCE","C127 C128 C1401")==88,"cold branches")
for r,net,tag in (("R906","5V_ANALOG","1R"),("R401","GPS_5V_IN","0R"),("R151","3V3_ISO_IN","150m")):
    require(n[r]=={"1":"+5V","2":net} and p[r]['Value'].split()[0]==tag,r)
require(p["U403"]["MPN"]=="TPS70933DBVR" and p["C402"]["MPN"]=="CS2012X7R475K250NRE" and n["U403"]["3"]=="3V3_VIN" and n["U403"]["1"]=="GPS_5V_IN"
        and n["U403"]["5"]=="GPS_3V3" and n["U152"]["4"]=="3V3_ISO_ENABLE" and
        p["C159"]["Value"].startswith("68n "),"enable mapping")

require(p["C168"]["MPN"]=="CL10B225KP8NNNC" and n["C168"]==n["R163"]=={"1":"3V3_ISO_ENABLE","2":"GND"}
        and p["R163"]["Value"].startswith("1k ") and p["R162"]["Value"].startswith("4.99k ") and
        bank("3V3_ISO_ENABLE","C168")==2.2,"RC timing")
s=src.with_name("cold.cpp")
s.write_bytes(src.read_bytes())
retrofit(s,"    for (long tick=0;",r"""    const double energize=knob("MIC_EN",1.2), dropout=knob("MIC_R",.53);
    const double clamp=knob("MIC_LIMIT",.9), cap=knob("LDOC",1.56)*knob("LDO_UF",10.2)*1.e-6;
    const double slope=knob("CTL",.008200875), delay=knob("CTL_DELAY",.0005);
    const double threshold=knob("CTL_EN",3.68), cm=knob("VIN_SCALE",1.56);
    const double downstream=knob("SLOW_UF",564)*1e-6+22.22e-6*cm;
    const bool latch=knob("HYST",0.)>.5;
    double charging_level=knob("CHARGE_V",3.366);
    const double rc=knob("RCUF",0.)*1.e-6, rc_top=knob("RT",4977.525), rc_bot=knob("RB",1002.5);
    const double leakage=knob("RC_NA",100)*1.e-9, edge=knob("RC_EDGE",.650);
    const double isolate_path=knob("ISO_OHM",.024);
    double iso_level=knob("SEED",0.), first_gps=-1., low_after=100., high_after=-1.;
    bool ldo_enabled=false;
    double v3=0.,va=0., charge=0., began=-1., max_gps=0., max_a=0., max_ct=0.;
    double vhigh=0., settled=100.,settled_high=0.;
    for (long tick=0;""")
retrofit(s,"        gps+=dt*igps/gps_cap;",r"""        // Positive LDO charge. The always-on current allowance remains in 'load'.
        // Test an immediate current limit with a finite dropout resistance.
        ldo_enabled=(rc>0.?charge>energize:gps>energize) || (latch && ldo_enabled && gps>.4);
        if(ldo_enabled && first_gps<0.)first_gps=t;
        if(treach>0 && t>treach+.0005){
            low_after=std::min(low_after,out);
            high_after=std::max(high_after,out);
        }
        double ild=ldo_enabled?std::max(0.,std::min({clamp,(gps-v3)/dropout,(charging_level-v3)*cap/dt})):0.;
        v3+=dt*ild/cap;
        gps+=dt*(igps-ild)/gps_cap;
        const double ia=(out-va)/.967;
        va+=dt*ia/(6.1e-6*cm);
        max_gps=std::max(max_gps,igps);
        max_a=std::max(max_a,ia);
        if(rc>0.){
            double draw=(out-iso_level)/rc_top;
            iso_level+=dt*(draw-iso_level/rc_bot+leakage)/rc;
            load+=draw;
            if(iso_level>=edge && began<0.)began=t;
        }else if(out>=threshold && began<0.)began=t;
        double iso=0.;
        if(began>=0 && t>=began+delay){
            // Equal to C*dV/dt while the moving ceiling is the limiting element.
            double next=std::min(out,(t-began-delay)/slope);
            iso=std::max(0.,(next-charge)/isolate_path);
            charge+=dt*iso/downstream;
            max_ct=std::max(max_ct,iso);
        }
        vhigh=std::max(vhigh,out);
        if(t>pulse-.00050){settled=std::min(settled,out);settled_high=std::max(settled_high,out);}
        load+=ia+iso;""")
retrofit(s,"aux+=dt*iaux/excitation;", "aux+=dt*iaux/(excitation+.1e-6*cm);")
retrofit(s,"<<qwatts<<' '<<out<<'\\n';","""<<qwatts<<' '<<out<<' '<<max_gps<<' '<<v3<<' '<<began*1e3<<' '
        <<charge<<' '<<max_ct<<' '<<max_a<<' '<<vhigh<<' '<<settled<<' '<<settled_high<<'\\n';""")
retrofit(s,"    double vhigh=0.",r"""    double max_ext=0.;
    double agg[4]={}, counter[4]={};
    const double bins_s[]={1e-6,5e-6,50e-6,100e-6};
    double max_i[4]={};
    double where=0., inphase=0., raw_v=0., gps_j=0.;
    double feed=knob("GPS_PATH",.10);
    double vhigh=0.""")
retrofit(s,"double igps=(out-gps)/.10;","double igps=(out-gps)/feed;")
retrofit(s,"double iq=(fb-out)/rb-upper; out+=dt*",r"""double iq=(fb-out)/rb-upper;
        double gross=load+igps+ibulk+iaux+(out-shunt_v)/rz-iq;
        if(gross>max_ext){max_ext=gross;where=t;inphase=igps;raw_v=out;}
        gps_j+=dt*igps*igps*feed;
        for(int q=0;q<4;q++){
            agg[q]+=dt*gross;
            counter[q]+=dt;
            if(counter[q]>=bins_s[q]-1e-16){
                max_i[q]=std::max(max_i[q],agg[q]/counter[q]);
                agg[q]=counter[q]=0.;
            }
        }
        out+=dt*""")
retrofit(s,"<<settled_high<<'\\n';",r"""<<settled_high<<' '<<max_ext<<' '<<where*1e3<<' '<<inphase<<' '<<raw_v<<' '<<gps_j*1e3<<' '
        <<max_i[0]<<' '<<max_i[1]<<' '<<max_i[2]<<' '<<max_i[3]<<' '<<first_gps*1e3<<' '<<low_after<<' '<<high_after<<' '<<iso_level<<'\n';""")
subprocess.run(['g++','-O3','-std=c++17',s,'-o',s.with_suffix("")],check=True)
def cases(full):
    for family,amp in (("allowance",.09),("extended",.15),("overlap",.21)):
        for vi,cf,ff,sign,k,l in product((10.85,14.85),(.35,1.56),(.20,1.56),(-1.,1.),(.8,1.2),(1,10)):
            yield family,(vi,6.3,60,cf,l,.25,"fast",1.75,220*1.44,2.5,amp),(ff,k,1.15,sign),{}
    if not full:return
    for ci,ignition,charge,headroom,trigger,soft,chip,amp in product((.35,1.56),(.2,1.2),(.4,.9),(.25,1.27),
            (3.87,4.52),(1.75,4.75),("fast","hot"),(.09,.15)):
        env=dict(MIC_EN=ignition,MIC_LIMIT=charge,MIC_R=headroom,CTL_EN=trigger,CTL_DELAY=0.)
        yield "devices",(10.85,7.3,60,ci,10,.25,chip,soft,220*1.44,2.5,amp),(1.56,1.20,1.15,-1.),env
    for vi,poly,speed,scale,gate,time,l in product((10.85,16.),(.64,1.44),(.005785,.01688325,.03141125),
            (.2,1.56),(6.3,7.3),(5.,2.5,1.25),(1,10)):
        env=dict(CTL=speed,CTL_DELAY=0.,LDOC=scale,VIN_SCALE=scale,SLOW_UF=994 if speed<.008 else 564)
        yield ("forced" if speed<.008 else "coupled"),(vi,gate,60,1.56,l,.25,"fast",1.75,220*poly,time,.09),(1.56,1.2,1.15,-1.),env

    # Pair all 8 no-delay failures and the corresponding high EN controls
    # with the current BOM, then sweep the high load at maximum input capacitance.
    for ignition,charge,headroom,trigger in product((.2,1.2),(.4,.9),(.25,1.27),(3.68,4.3)):
        trigger2=3.87 if trigger==3.68 else 4.52
        for prev in (True,False):
            env=dict(MIC_EN=ignition,MIC_LIMIT=charge,MIC_R=headroom,CTL_EN=trigger if prev else trigger2,
                     CTL_DELAY=0.,CTL=.008200875 if prev else .01688325,PREVIOUS=int(prev))
            yield ("control" if prev else "repair"),(10.85,7.3,60,1.56,10,.25,"fast",1.75,220*1.44,2.5,.15),(1.56,1.2,1.15,-1.),env
    for level,sg,l,time,cap,gate in product((.09,.15),(-1.,1.),(1,10),(5.,2.5,1.25),(564,677,994),(6.3,7.3)):
        env=dict(MIC_R=1.27,CTL_DELAY=0.,SLOW_UF=cap)
        yield "staggered",(10.85,gate,60,1.56,l,.25,"fast",1.75,220*1.44,time,level),(1.56,1.2,1.15,sg),env

    for t,gate,sign,tag in product((5.,2.5,1.25,.625,.3125),(6.3,7.3),(-1.,1.),("large output","LDO")):
        yield tag,(10.85,gate,60,1.56,10,.25,"fast",1.75,220*1.44,t,.15),(1.56,1.2,1.15,sign),dict(MIC_R=1.27,CTL_DELAY=0.,SLOW_UF=994)


def alternatives():
    # Critical early charge compared with a lower ICL device. Carry the
    # original U403 turn-on and both failed C402 populations as controls.
    for cf,ff,sg,h,k in product((.20,.35,1.56),(.20,1.56),(-1.,1.),(1,10),(.8,1.2)):
        for amp in (.09,.15):
            for tag in ("previous","ADP121"):
                old=tag=="previous"
                knobs=dict(MIC_EN=1.2 if old else 2.3,MIC_LIMIT=.90 if old else .35,
                          LDO_UF=10.2 if old else 4.9,MIC_R=.53 if old else .25,
                          CTL_DELAY=0.,SLOW_UF=994)
                yield tag,(10.85,6.3,60,cf,h,.25,"fast",1.75,220*1.44,2.5,amp),(ff,k,1.15,sg),knobs
    for cap,ignition,ff,path,t,sg,amp in product((.160,.350),(.4,1.96,2.3,2.5,3.2,3.8,4.7),(.2,1.56),(.06,.16),(2.5,1.25),(-1.,1.),(.09,.15)):
        name="edges" if ignition<=2.5 else "late"
        knobs=dict(GPS_PATH=path,MIC_EN=ignition,MIC_LIMIT=cap,MIC_R=.25,LDOC=1.56,VIN_SCALE=1.56,
                   CTL_DELAY=0.,LDO_UF=4.9,SLOW_UF=994)
        yield name,(10.85,6.3,60,1.56,10,.25,"fast",1.75,220*1.44,t,amp),(ff,1.2,1.15,sg),knobs
    # Independent chip and bias bounds on the early and late peaks. A fast
    # droop can cross EN in both directions. Compare ideal hysteresis and
    # the more severe no-hysteresis sensitivity at the threshold.
    for ci,e,lim,rs,dt,latched,ff,loss in product((.2,1.56),(.4,2.3),(.16,.35),(.25,1.27),(5.,2.5,1.25),
                        (0,1),(.2,1.56),(.2,1.56)):
        knobs=dict(MIC_EN=e,MIC_LIMIT=lim,MIC_R=rs,LDOC=loss,SLOW_UF=994,CTL_DELAY=0.,
                   LDO_UF=4.9,HYST=latched, GPS_PATH=.075)
        yield "cold",(10.85,6.3,60,ci,10,.25,"fast",1.75,220*1.44,dt,.15),(ff,1.2,1.15,-1.),knobs
    for vi,g,l,r,cf,slow,chip,amp,ff in product((10.85,16.),(6.3,7.3),(1,10),(.25,.55),(.20,1.56),
                                             (1.75,4.75),("fast","hot"),(.09,.15),(.2,1.56)):
        knobs=dict(MIC_EN=2.3,MIC_LIMIT=.35,MIC_R=1.27,LDOC=1.56,CTL_DELAY=0.,LDO_UF=4.9,
                   SLOW_UF=994,HYST=1, GPS_PATH=.16)
        yield "cable",(vi,g,60,cf,l,r,chip,slow,220*1.44,2.5,amp),(ff,1.2,1.15,-1.),knobs
    # Deliberately hold the LDO off until late in the parent ramp.
    # Reproduce the other model's 1.96 V typical timing and its high-limit stress.
    for cap,e,ff,path,dt,sg,lim in product((4.9,10.2),(1.96,2.5,3.8,4.7),(.20,1.56),(.06,.16),(2.5,1.25),(-1.,1.),(.155,.40)):
        knobs=dict(GPS_PATH=path,MIC_EN=e,MIC_LIMIT=lim,MIC_R=.25,CTL_DELAY=0.,LDO_UF=cap,SLOW_UF=994)
        yield "ADP150",(10.85,6.3,60,1.56,10,.25,"fast",1.75,220*1.44,dt,.15),(ff,1.2,1.15,sg),knobs
    # Retain the resistor trial even though its U121 regulation fails independently.
    for path,sg,ff,frac,li,h in product((.1,.35,1.02,2.3,4.6,10.),(-1.,1.),(.2,1.56),(.35,1.56),(.8,1.2),(1,10)):
        yield "R401",(10.85,6.3,60,frac,h,.25,"fast",1.75,220*1.44,2.5,.15),(ff,li,1.15,sg),dict(GPS_PATH=path)

def switched():
    # Re-use each failed and passing cable entry with the same sign and all extreme settings.
    for tag,job,mix,options in alternatives():
        if tag!="cable":continue
        yield "staged",job,mix,dict(options,MIC_LIMIT=.5,MIC_EN=.4,RCUF=.44,GPS_PATH=.16)
    # Replay the empty C162 and the maximum assumed 994 uF with direct active threshold crossings.
    for cap,path,leg,en,seed,dt,rate in product((.20,1.56),(.06,.16),(-1.,1.),(.4,.9),(.0,.25),
                                                   (5.,2.5,1.25),(.01688325,.03141125)):
        for h,g in ((1,6.3),(10,7.3)):
            opts=dict(MIC_LIMIT=.5,MIC_EN=en,MIC_R=.25,RCUF=.44,GPS_PATH=path,
                    LDOC=1.56,CTL=rate,CTL_DELAY=0.,LDO_UF=4.9,SLOW_UF=994,SEED=seed)
            yield "handoff",(10.85,g,60,1.56,h,.55,"fast",1.75,220*1.44,dt,.15),(cap,1.2,1.15,leg),opts
    for chip,amp,rc,e,l,coil,y,h in product(("hot","fast"),(.09,.15),(.44,3.432),(.4,.9),
                           (.2,.5),(.8,1.2),(.2,1.56),(1,10)):
        opts=dict(MIC_LIMIT=l,MIC_EN=e,MIC_R=1.27,RCUF=rc,LDOC=y,SLOW_UF=210.56,CTL_DELAY=0.,
                  LDO_UF=4.9,RT=5002.475,RB=997.5,RC_NA=-100,RC_EDGE=.750,HYST=1)
        yield "timing",(10.85,7.3,60,y,h,.55,chip,1.75,220*1.44,2.5,amp),(y,coil,1.15,-1.),opts


def complete():
    # The original 24 milliohm path remains the optimistic control. Add
    # the 142 milliohm minimum damper, then sweep above the maximum full
    # path through R128, both layers, R151 and the input switch.
    for name,job,mix,options in switched():
        for loss in (.024,.166,.390):
            yield name,job,mix,dict(options,ISO_OHM=loss)
    yield from cases(True)
    yield from alternatives()

def study(row):
    family,args,mixed,changes=row
    env=dict(ISO_OHM=.024,GPS_PATH=.10,HYST=0,RCUF=0.,SEED=0.,RT=4977.525,RB=1002.5,RC_NA=100,RC_EDGE=.650,CHARGE_V=3.366,LDO_UF=22.2 if family in ("control","large output") else 10.2,PREVIOUS=0,MIC_EN=1.2,MIC_R=.53,MIC_LIMIT=.9,LDOC=1.56,CTL=.01688325,CTL_DELAY=.0005,
             CTL_EN=3.87,VIN_SCALE=1.56,SLOW_UF=564)
    env.update(changes)
    env["TMAX"]=(args[1]*args[0]/args[2]+7.25)*.001
    selected=family in ("staged","handoff","timing")
    if family in ("ADP121","edges","cold","cable","late") or selected:env["CHARGE_V"]=3.399
    if selected:
        # Clip only the run length. The two switched reservoirs are still ramping at the endpoint.
        env["TMAX"]+=env["CTL"]*env["MIC_EN"]+.003+env["RCUF"]*.002
    env["REMOTE_OLD"]=int(not selected)
    z=simulate(args,mixed=mixed,activation=env)
    ok=z["F101_peak_A"]+.010<=.800 and z["out_high_V"]<=5.1 and z["settled_low_V"]>=4.9 and z["settled_high_V"]<=5.1
    require(z["EN_ms"]<z["first_4V9_ms"] and z["GPS_at_end_V"]>3.3 and 0<z["U152_end_V"]<2.,"cold state")
    if selected:
        ok=ok and z["after_low_V"]>=4.9 and z["after_high_V"]<=5.1 and z["gps_on_ms"]>z["first_4V9_ms"]
    load_ok=z["external_A"]+.010<=.930
    return dict(study=family,**env,**z,within=ok,load_ok=load_ok,selected=selected,
                within_start_profile=selected and family!="late",all_ok=ok and load_ok)

if __name__=="__main__":
    full=len(sys.argv)==2
    with ThreadPoolExecutor(int(os.getenv('JOBS','4'))) as pool:
        rows=compute(work,pool,study,complete() if full else cases(False))
    table(work/"results/activation.csv",rows)
    for tag in sorted(set(r['study'] for r in rows)):
        sel=[r for r in rows if r['study']==tag]
        print(tag,len(sel),sum(not r["within"] for r in sel),sum(not r["load_ok"] for r in sel),
              *[round(max(r[k] for r in sel),7) for k in ("F101_peak_A","external_A","GPS_peak_A","U152_charge_A","out_high_V")],
              round(min(r['settled_low_V'] for r in sel),7))
    if full:
        pack(work/"results/activation.csv","checks/protection/activation.csv.gz")
        counts={"allowance":64,"extended":64,"overlap":64,"devices":256,"forced":96,
                "coupled":192,"control":16,"repair":16,"staggered":144,"large output":20,"LDO":20,
                "previous":96,"ADP121":96,"edges":256,"late":192,"cold":384,"cable":512,
                "ADP150":256,"R401":192,"staged":1536,"timing":768,"handoff":1152}
        from collections import Counter
        require(Counter(r["ISO_OHM"] for r in rows if r["selected"])==
                {.024:1152,.166:1152,.390:1152},"input link sensitivity")
        require(Counter(r["study"] for r in rows)==counts,"cold test coverage")
        require(sum(not r["within"] for r in rows if r["study"]=="control")==8,"control drift")
        require(any(not r["within"] and r["dt_ns"]==1.25 for r in rows if r["study"]=="large output"),"LDO control")
        require(any(not r["within"] for r in rows if r["study"]=="forced"),"slope control")
        cable=[r for r in rows if r["study"]=="cable" and not r["within"]]
        require(len(cable)==4 and abs(max(q["F101_peak_A"] for q in cable)-.7997218)<1e-6,"cable control")
        require(any(r["external_A"]>1.10 and r["initial_A"]==.09 for r in rows if r["study"]=="allowance"),"GPS overload")
        for r in rows:
            if r["within_start_profile"]:
                require(r["all_ok"] and r["LDO_UF"]==4.9 and r["U152_charge_A"]<.062,r)
            if r["study"] in ("allowance","extended","devices","coupled","repair","staggered","LDO"):
                require(r["within"] and r["LDO_UF"]==10.2 and r["U152_charge_A"]<.062,r)
