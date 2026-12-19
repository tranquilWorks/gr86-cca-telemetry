"""Shared excitation DC limits, programmed eFuse behavior and independently swept distributed load steps."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import math
import os
import re
import subprocess
import sys
import tempfile
from extract import load,rails
from power import SOURCE
from results import HOME,require,table,output,fitted,sha,read

out=HOME/"checks/sensors"
parts,pins=fitted()
def check():
    for ref,mpn in (("U1401","TPS63070RNMR"),("U501","TPS26600PWPR"),("R1401","RNCF0603TKY4K99"),
                    ("L1401","XFL4020-152MEC"),("R1402","PTFR0603B360RN9"),("R1403","RNCF0603TKW1K00"),
                    ("R1404","CPF0603B14R3E1"),("R503","RT0603BRD0736K5L"),("R505","RT0805BRD07115KL"),
                    ("C1409","GCM188R71C105KA64D"),("C1404","TCJB476M010R0070"),("C1405","TCJB476M010R0070"),
                    ("C1406","C3225X7R2A225K230AB"),("C506","CL32B106KBJNNNE"),
                    ("C504","CL32B106KBJNNNE"),("C505","CL32B106KBJNNNE"),
                    ("R521","RNCF0805TKY12K7"),("R522","RNCF0603TKW1K00"),
                    ("C1407","CS2012X7R475K250NRE"),("C503","CS2012X7R475K250NRE"),("C501","GRM32ER71A476KE15L"),("C507","16SVT100M")):
        require(parts[ref]["MPN"]==mpn,ref)
    for ref,tag in {"R501":"27.4k","R502":"10k","R504":"10k","R507":"0.020R","C501":"47u","C502":"100n",
             "C503":"4.7u","C504":"10u","C505":"10u","C506":"10u","C532":"10n","C507":"100u","R505":"115k",
             "C1401":"22u","C1402":"10u","C1403":"100n","C1404":"47u","C1405":"47u","C1406":"2.2u",
             "C1407":"4.7u","C1408":"10u","C1409":"1u"}.items():
        require(parts[ref]["Value"].split()[0]==tag,ref)
    for r,nodes in {"U1401":{1:'GND',4:'GND',5:'EXC_FB',7:'SENSOR_REG',8:'SENSOR_REG',9:'EXC_L2',
                      10:'GND',11:'EXC_L1',12:'+5V',13:'+5V',14:'CORE_RAILS_GOOD',15:'GND'},
                    "U501":{1:"SENSOR_REG",2:"SENSOR_REG",3:"OIL_UVLO",5:"OIL_OVP",6:"OIL_EFUSE_RTN",
                     7:"CORE_RAILS_GOOD",8:"OIL_EFUSE_RTN",9:"GND",11:"OIL_ILIM",12:"OIL_DVDT",14:"PORT_FAULT_N",
                     15:"OIL_EFUSE_OUT",16:"OIL_EFUSE_OUT",17:"OIL_EFUSE_RTN"},
                    "R1401":{1:"SENSOR_REG",2:"EXC_DIV_TOP"},"R1402":{1:"EXC_DIV_TOP",2:"EXC_FB"},
                    "R1403":{1:"EXC_FB",2:"EXC_DIV_BOT"},"R1404":{1:"EXC_DIV_BOT",2:"GND"},
                    "R505":{1:"OIL_ILIM",2:"OIL_EFUSE_RTN"},"C501":{1:"OIL_DVDT",2:"OIL_EFUSE_RTN"},
                    "C1404":{1:"SENSOR_REG",2:"GND"},"C1405":{1:"SENSOR_REG",2:"GND"},
                    "R521":{1:"OIL_5V",2:"OIL_EXC_FILTERED"},"R522":{1:"OIL_EXC_FILTERED",2:"GND"},
                    **{r:{1:"OIL_EFUSE_OUT",2:"GND"} for r in ("C504","C505","C506")},
                    "C1406":{1:"SENSOR_REG",2:"GND"},"C507":{1:"OIL_5V",2:"GND"},"C1409":{1:"SENSOR_REG",2:"EXC_FB"}}.items():
        require(all(pins[r][str(i)]==n for i,n in nodes.items()),r)
    require(sha(SOURCE/"power/port.py")=="28149c1393e81757162bfb44ce9d7dfb872f341d4aabb8a2cfeb0e02beb3fdf8","E6 port")
check()

def fb(signs,ppm,dK,age=True,pcb_nA=0,IR_Mohm=None):
    a,b,c,d,e,l=signs
    # Track both PTFR absolute terms. CPF extended case is an engineering drift stress.
    top=4990*(1+a*(.0001+5e-6*dK+.0005*age))
    series=360*(1+b*(.001+10e-6*dK+age*(.001+.01/360)))
    bottom=1000*(1+c*(.0001+2e-6*dK+age*.0005))
    trim=14.3*(1+d*(.001+ppm*1e-6*dK+age*(.005+.05/14.3)))
    vf=.8*(1+.01*e)
    leak=(100+pcb_nA)*1e-9*l
    i=vf/(bottom+trim)+leak
    # Parallel IR of C1409 is one-sided. Sweep clean, post-stress and
    # leakage controls. Use 40 Mohm below 50 ohm-F / 1.1 uF.
    rt=1/(1/(top+series)+(1.e-6/IR_Mohm if IR_Mohm else 0))
    v=vf+rt*i
    return dict(R1401=top,R1402=series,R1403=bottom,R1404=trim,FB_V=vf,bias_nA=leak*1e9,reg_V=v,
       top_mW=top*i*i*1000,series_mW=series*i*i*1000,bot_mW=bottom*(i-leak)**2*1000,
       trim_mW=trim*(i-leak)**2*1000,C1409_IR_Mohm=IR_Mohm,IR_loss_mV=(top+series-rt)*i*1e3,
       C1409_zero_Hz=1/(2*math.pi*rt*1e-6),
       C1409_pole_Hz=(1/(bottom+trim)+1/rt)/(2*math.pi*1e-6))

def power_bounds():
    cases=[]
    for ppm,K,age,pcb in product((10,25),(0,100,125),(False,True),(0,50)):
        for s in product((-1,1),repeat=6):
            for ir in (None,400,40):
                cases.append(dict(R1404_ppm=ppm,excursion_K=K,aging=age,board_limit_nA=pcb,
                        **fb(s,ppm,K,age,pcb,ir)))
    table(out/"feedback.csv",cases)
    lo,hi=sorted([min(r["reg_V"] for r in cases),max(r["reg_V"] for r in cases)])
    require(4.9<lo<hi<5.1 and max(r["top_mW"] for r in cases)<4,(lo,hi))
    devices=[]
    for label,x,up,dn in (('UV',27400,(1.175,1.225),(1.080,1.125)),('OV',36500,(1.17,1.225),(1.085,1.125))):
        for t,volts in (("rising",up),("falling",dn)):
            for a,b,l,v,rt in product((-1,1),(-1,1),(-1,1),volts,(-.05,0,.05)):
                xt=x*(1+.0092*a)
                xb=1e4*(1+.0052*b)
                trip=v*(1+xt/xb)+150e-9*l*xt+rt
                devices.append(dict(function=label,edge=t,top=xt,bottom=xb,bias_nA=150*l,trip_pin_V=v,
                      private_RTN_V=rt,input_V=trip,margin_to_reg_V=lo-trip if label=='UV' else trip-hi))
    table(out/"oil-trips.csv",devices)
    require(min(r["margin_to_reg_V"] for r in devices if r["edge"]=="rising")>.15,devices[0])
    require(min(r["margin_to_reg_V"] for r in devices if r["edge"]=="falling")<0,"lost OV hold")
    summary=[]
    for label,r,eps in (("E911",120,.001+25e-6*125),("E912",115,.0092)):
        for s in (-1,1):
            x=r*(1+s*eps)
            # Only the 120k row is specified in this neighborhood. Recheck the fit and the 1/5 V limits on samples.
            summary.append(dict(design=label,R505_kOhm=x,rec_max_margin_kOhm=120-x,power_mW=1/x,
                      nominal_limit_mA=12000/x,projected_1V_low_mA=85*120/x,projected_1V_high_mA=115*120/x,
                      projected_5V_low_mA=80*120/x,projected_5V_high_mA=120*120/x,
                      fasttrip_sensitivity_mA=1.87*115*120/x+15))
    table(out/"ilim.csv",summary)
    require(summary[1]["R505_kOhm"]>120>summary[-1]["R505_kOhm"],"R505")
    return lo,hi

def capacitance():
    cases=[]
    for part,poly in (("E911",220),("single",100),("E912",100)):
        for f,k,p,ext,cd,g,i in product((.2,.35,1.,1.47,1.56),(.2,.35,1.,1.47,1.56),(.64,.8,1.2,1.44),
                                    (0,100),(.20,.35,1.,1.47),(23.75,25.5),(4.,5.5)):
            reg,port,total_reg=(76,88.01,76.32) if part=="E911" else (48.7,58.71,51.)
            # Separate ledger below crosses TCJ endurance and ceramic tolerance without correlating them.
            if part=="E912":reg,port,total_reg=6.9,34.71,8.
            t=0 if part=="E911" else (94 if part=="E912" else 47)*p
            co=port*k+poly*p+ext
            # Conservatively count the downstream bank through the closed eFuse and C1409 at its full value.
            source=total_reg*f+t
            rate=g*i/(47*cd)
            cap_mA=co*rate/1000
            total=co+source
            cases.append(dict(design=part,C507_uF=poly,reg_factor=f,port_factor=k,poly_factor=p,external_uF=ext,
               C501_uF=47*cd,gain=g,charge_uA=i,rate_V_s=rate,nominal_ms=5000/rate,output_uF=co,C1404_to_C1407_uF=reg*f+t,
               reg_plus_port_uF=total,low_guard_uF=reg*f+t-18,high_guard_uF=470-total,cap_mA=cap_mA,
               continuous_plus_ramp_mA=75.55+cap_mA,margin_to_85_mA=9.45-cap_mA,margin_to_80_mA=4.45-cap_mA,
               E6_span=f in (.35,1.,1.47) and k in (.35,1.,1.47) and p in (.8,1.2) and cd>=.35,
               energy_mJ=co*5.1**2/2000))
    table(out/"capacitance.csv",cases)
    nominal=[r for r in cases if r["design"]=="E912" and r["E6_span"]]
    require(min(r["high_guard_uF"] for r in nominal)>1.5 and min(r["margin_to_80_mA"] for r in nominal)>1,"C507 and dVdT")
    require(any(r["E6_span"] and r["high_guard_uF"]<0 for r in cases),"C507 control")
    require(any(r["design"]=="single" and r["high_guard_uF"]<0 for r in cases),"retain wide controls")
    # 1.1 x 1.15 x 1.02 for 10% X7R. Use 20% for any unconfirmed dielectric lot instead.
    # 1.44 is the positive tolerance and the independent +20% endurance increment of C507.
    cmax=1.15*1.02*(8.+34.71)*1.1+94*1.2*1.1*1.3+144+100
    ledger=[]
    for trial,f,k,t,p,x in product(("C506_22","single","E912"),(.20,.35,1.,1.1*1.15*1.02,1.47,1.56),
               (.20,.35,1.,1.1*1.15*1.02,1.47,1.56),(.512,.64,.80,1.20,1.44,1.2*1.1*1.3,1.2*1.35*1.3),
               (.64,.8,1.20,1.44,1.56),(0,100)):
        reg=8*f+94*t if trial=="E912" else 51*f+47*t
        port={"C506_22":70.71,"single":58.71,"E912":34.71}[trial]*k+100*p+x
        use=f<=1.1*1.15*1.02 and k<=1.1*1.15*1.02 and p<=1.44 and t<=1.2*1.1*1.3
        ledger.append(dict(design=trial,C506_uF=22 if trial=="C506_22" else 10,ceramic_reg=f,ceramic_port=k,TCJ=t,SVT=p,external_uF=x,
               bounded=use,upstream_uF=reg,downstream_uF=port,combined_uF=reg+port,minimum_guard_uF=reg-(1.1 if trial=="E912" else 2.3)*f-18,
               maximum_guard_uF=470-reg-port,ramp_extra_mA=port*25.5*5.5/9.4/1000))
    table(out/"endurance.csv",ledger)
    within=[r for r in ledger if r["bounded"] and r["design"]=="E912"]
    require(all(min(r["minimum_guard_uF"],r["maximum_guard_uF"])>0 and .55+r["ramp_extra_mA"]<5 for r in within),"life screens")
    require(abs(max(r["combined_uF"] for r in within)-cmax)<1e-9 and
           any(r["bounded"] and r["maximum_guard_uF"]<0 for r in ledger),"C506 control")
    require(cmax<470 and any(r["design"]=="E912" and r["maximum_guard_uF"]<0 and not r["bounded"] for r in ledger),cmax)
    return dict(cmax_life_uF=cmax,range_uF=(min(r["reg_plus_port_uF"] for r in nominal),
                max(r["reg_plus_port_uF"] for r in nominal)),max_75mA_total_mA=max(r["continuous_plus_ramp_mA"] for r in nominal),
                max_time_5V_ms=max(r["nominal_ms"] for r in nominal),min_external_load_headroom_uF=470-cmax)

def paths(work):
    geo,b=load(work)
    data={}
    for hot in (False,True):
        rails.LOADS={
            'SENSOR_REG':('U1401.8',{'U501.1':.075,'C1404.1':0,'C1405.1':0,'C1406.1':0,'C1407.1':0}),
            'OIL_EFUSE_OUT':('U501.15',{'R507.1':.075}),
            'OIL_5V':('R507.2',{'J704.1':.075,'C507.1':0})}
        data[hot]={r[2]:r[4]*.001 for r in rails.solve(geo,125 if hot else 100,hot)[0]}
    return data

def stage(args):
    f,k,p,ext,efuse,freq,zeta,rb,step,sign,hot,slew=args[:12]
    feed=args[12] if len(args)>12 else 0
    variant=args[13] if len(args)>13 else "E912"
    old=variant=="earlier"
    ceramic=variant=="ceramic"
    tf,te=args[14:16] if len(args)>=16 else (0.,0.)
    installed=variant in ("E912","option","mismatch","dense")
    old_guard=variant=="leaky"
    if old:
        dc=(4.95213,5.08761)
    elif old_guard:
        dc=(fb((-1,-1,1,1,-1,-1),25,125,True,50,5)["reg_V"],limits[1])
    elif not installed:
        dc=(fb((-1,-1,1,1,-1,-1),25,125,True,50)["reg_V"],limits[1])
    else:
        dc=limits
    v=dc[0 if sign<0 else 1]
    b=res[hot]
    # Include R521/R522 and R1218 even at no connector load. 0.55 mA
    # permits 0.38 + 0.053 mA plus port protection and PCB leakage.
    internal=.00055 if installed or old_guard else 0
    before,after=(internal,.075+internal) if sign<0 else (.075+internal,internal)
    w=2*math.pi*freq
    tf2,te2=(args[16:18] if len(args)>=18 else (tf,te))
    cap=(6.9*f+47*(tf+tf2) if installed else (76 if old else 95.7)*f if old or ceramic else 48.7*f+47*tf)*1e-6
    rf=efuse+b['U501.1']
    rs=.020*1.035+b['R507.1']
    u=v-before*rf
    o=u-before*rs
    # Follow the actual R1401..4 node. A no-feed replay remains as the older control.
    feedback="Emeas meas 0 reg 0 1"
    start=before
    if feed or variant=='option':
        sr=1+.0015*sign
        sh=1-(.0027 if old else .0011)*sign
        rt=5350*sr
        ir=(40e6 if installed else 5e6 if old_guard else math.inf) if sign<0 else math.inf
        top=1/(1/rt+1/ir)
        bottom=1014.3*sh
        beta=bottom/(top+bottom)
        start+=v/(top+bottom)
        feedback=f"""Rtop reg fb {top}
Rbottom fb 0 {bottom}
C1409 reg fb {max(feed,1e-6)*1e-9} IC={v*(1-beta)}
Emeas meas 0 fb 0 {1/beta}"""
    # Re-derive E6 port.py, adding independent bank fractions, new C507, divider load,
    # resistive cable-free port and 100 uF external input. Regulator and eFuse are surrogates.
    deck=f"""E912 finite bandwidth excitation step
Vset set 0 {v}
{feedback}
Gint 0 state set meas {w*w*cap}
Cint state 0 1 IC={start}
Bcmd cmd 0 V=v(state)+{2*zeta*w*cap}*(v(set)-v(meas))
Rdrive cmd sense 1
Cdrive sense 0 {1/(5*w)} IC={start}
Bdrive 0 reg I=v(sense)
R7 reg c7 {b['C1407.1']}
C7 c7 0 {(10 if old else 4.7)*1e-6*f} IC={v}
C502 reg 0 {100e-9*f} IC={v}
Rfeed reg ef {rf}
Cef ef 0 {(30.01 if installed else 66.01 if old or ceramic else 54.01)*1e-6*k} IC={u}
Rs ef rail {rs}
Crail rail 0 {(22 if old else 4.7)*1e-6*k} IC={o}
Rbulk rail bank {rb+b['C507.1']}
Cbulk bank 0 {100e-6*p} IC={o}
Rport rail port {b['J704.1']}
Cext port 0 {max(1e-13,ext*1e-6)} IC={o-before*b['J704.1']}
Iload port 0 PWL(0 {before} 5u {before} {5+slew}u {after})
"""
    for t in range(4,7):
        cv=(2.2 if t==6 and installed else 22)*f
        resistor=b['C140'+str(t)+'.1']
        if t==4 and not old:
            cv=47*(f if ceramic else tf)
            resistor+=te
        if t==5 and installed:
            cv=47*tf2
            resistor+=te2
        deck+=f"R{t} reg c{t} {resistor}\nC{t} c{t} 0 {cv*1e-6} IC={v}\n"
    deck+=f""".options method=gear maxord=2 reltol=1e-6
.tran {step}u 1m 0 {step}u uic
.meas tran low min V(port) from=4u to=1m
.meas tran high max V(port) from=4u to=1m
.meas tran finish FIND V(port) at=999u
.meas tran fast max v(reg) from=4u to=1m
.meas tran slow min v(reg) from=4u to=1m
.meas tran peak max v(sense) from=4u to=1m
.meas tran sink min v(sense) from=4u to=1m
.end
"""
    with tempfile.TemporaryDirectory() as d:
        file=Path(d,"excitation.cir")
        file.write_text(deck)
        result=subprocess.run([os.environ["NGSPICE"],"-b",file],check=True,capture_output=True,text=True,timeout=35)
        m={k:float(v) for k,v in re.findall(r'^(low|high|finish|fast|slow|peak|sink)\s*=\s*([-0-9.eE+]+)',result.stdout,re.M)}
        require(len(m)==7,(args,result.stderr[-240:]))
    guard=min(m['low']-4.9,5.1-m['high'])
    return dict(design=variant,TCJ_factor=tf,TCJ_ESR_ohm=te,C1409_nF=feed,reg_factor=f,port_factor=k,poly_factor=p,external_uF=ext,U501_ohm=efuse,bandwidth_Hz=freq,
                damping=zeta,C507_ESR_ohm=rb,max_step_us=step,sign=sign,thin_hot=hot,edge_us=slew,DC_V=v,
                low_V=m['low'],high_V=m['high'],final_V=m["finish"],max_source_V=m['fast'],min_source_V=m['slow'],
                C1405_factor=tf2 if installed else "",C1405_ESR_ohm=te2 if installed else "",
                fixed_A=internal,peak_drive_A=m["peak"],min_drive_A=m["sink"],raw_guard_mV=guard*1e3,with_5mV_reserve=guard>=.005)

def scenarios():
    for f,ef,w,z,p,r,s,sign in product((.35,1.),(.001,.25),(2500,10000,40000),(.5,1.),(.8,1.2),
                                         (.02,.08),(.15,.075),(-1,1)):
        for hot in (False,True):
            yield (f,f,p,0,ef,w,z,r,s,sign,hot,1.)
    # Noncoincident C signs and measured slews must be qualified. A slow-loop failure remains a failure.
    for f,k,p,x,w,z,r,sign,slew in product((.35,1.47),(.2,1.47),(.64,1.44),(0,100),(2500,8000,15000,40000),
                   (.5,1.),(.012,.096),(-1,1),(1.,100.,500.)):
        yield (f,k,p,x,.25 if sign<0 else .001,w,z,r,.075,sign,True,slew)

def tests():
    for row in scenarios():
        yield (*row,0,"ceramic")
        # Cross the lowest effective TCJ with both ESR extremes and a high-capacitance control.
        for ff in (200,1470):
            for tf,te in ((.512,.020),(.512,.210),(1.716,.070)):
                yield (*row,ff,"E912",tf,te)
        if row[7]==.02 and row[8]==.075 and row[10]:
            yield (*row,1000,"E912",1.,.070)
        if row[5]==2500 and row[8]==.075 and row[10] and row[11]==1:
            for ff in (44,220,323.4):
                yield (*row,ff,"earlier")
    # Previous all-ceramic choice missed six of these 768 challenges.
    for k,p,x,r,f,sign,z,ef,ff in product((.2,1.47),(.64,1.44),(0,100),(.012,.096),
                                          (.2,.35,1.47),(-1,1),(.5,1.),(.25,.001),(200,1470)):
        row=f,k,p,x,ef,2500,z,r,.075,sign,True,1.,ff
        yield (*row[:-1],ff*2.2,"ceramic")
        for tf,te in ((.512,.020),(.512,.210),(1.716,.020),(1.716,.210)):
            yield (*row,"E912",tf,te)
    for w,s,sign,ff,z,dt in product((2500,8000,40000),(1.,100.,500.),(-1,1),(200,1470),(.5,1.),(.075,.0375)):
        yield (.2,.2,.64,0,.25 if sign<0 else .001,w,z,.012,dt,sign,True,s,ff,"E912",.512,.070)

    # Single-polymer crossing with the previous 2.2 uF IR stress and a
    # second replay of the same edges with two independent polymer parts.
    for w,z,sign,te,rb in product((2500,8000),(.5,1.),(-1,1),(.02,.21),(.012,.096)):
        base=(.2,.2,.64,0,.25 if sign<0 else .001,w,z,rb,.075,sign,True,1.)
        yield (*base,440,"leaky",.512,te)
        yield (*base,200,"dense",.512,te)
    for w,sign,ff,tf,te1,te2,ef,z in product((2500,8000,40000),(-1,1),(200,1470),
            (.512,1.716),(.02,.21),(.02,.21),(.001,.25),(.5,1.)):
        yield (.20,.20,.64,0,ef,w,z,.012,.075,sign,True,1.,ff,"mismatch",tf,te1,2.228-tf,te2)
    # 100% step at the edges of the screened cap values. Add cases
    # without the assumption that high ESR is confined to the low C lot.
    for w,sign,ff,tf,ef,z in product((2500,8000,40000),(-1,1),(.20,1.56),(.512,1.716),(.001,.25),(.5,1.)):
        yield (1.56,1.56,1.44,100,ef,w,z,.096,.0375,sign,True,1.,1000*ff,"dense",tf,.21)

if __name__=="__main__":
    limits=power_bounds()
    summary=capacitance()
    res=paths(Path(sys.argv[1]))
    output("checks/sensors/paths.json",dict(copper={str(h):p for h,p in res.items()},bounds_V=limits,**summary))
    print(limits,summary)
    with ThreadPoolExecutor(int(os.environ.get("JOBS","5"))) as pool:
        rows=list(pool.map(stage,tests()))
    table(out/"port.csv",rows)
    grouped=[]
    for variant,ff,w,e in sorted(set((r["design"],r["C1409_nF"],r["bandwidth_Hz"],r["edge_us"]) for r in rows)):
        a=[r for r in rows if r["design"]==variant and r["bandwidth_Hz"]==w and r["edge_us"]==e and r["C1409_nF"]==ff]
        grouped.append(dict(design=variant,C1409_nF=ff,bandwidth_Hz=w,edge_us=e,n=len(a),low=min(r["low_V"] for r in a),
              high=max(r["high_V"] for r in a),misses=sum(r["raw_guard_mV"]<0 for r in a),
              guarded_misses=sum(not r["with_5mV_reserve"] for r in a)))
    table(out/"response.csv",grouped)
    selected=[r for r in rows if r["design"]=="E912" and r["C1409_nF"]]
    extra=[r for r in rows if r["design"] in ("dense","mismatch")]
    counts={k:sum(r["design"]==k for r in rows) for k in ("E912","leaky","mismatch","dense")}
    print(counts,"trials including",len(extra),"additional points",min(r["raw_guard_mV"] for r in extra),
          "base",min(r["raw_guard_mV"] for r in selected))
    require(counts==dict(E912=17136,leaky=32,mismatch=384,dense=128),"extended coverage")
    require(any(not r["with_5mV_reserve"] for r in rows if r["design"]=="leaky"),"single-polymer controls")
    require(len(selected)==17136 and len(rows)==21328 and max(r["misses"] for r in grouped)>0,"port coverage")
    require(sum(r["design"]=="ceramic" and r["C1409_nF"]>0 and r["raw_guard_mV"]<0 for r in rows)==6,"former C1404 escapes")
    selected+=extra
    require(max(max(abs(r["peak_drive_A"]),abs(r["min_drive_A"])) for r in selected)<1.,"source command")
    require(all(r["with_5mV_reserve"] for r in selected),"excitation voltage")
    print("Regulated",len(selected),"min mV",min(r["raw_guard_mV"] for r in selected),"guard failures",sum(not r["with_5mV_reserve"] for r in selected))
    print("Port and uncertainty",len(rows),"retained model misses",sum(r["misses"] for r in grouped))
