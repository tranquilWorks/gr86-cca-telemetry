"""Recover E9.12 hot forward resistances from new pads, then couple them to current and trip tests."""
from itertools import product
from pathlib import Path
import math
import sys
from extract import load,rails
from results import BASE,HOME,fitted,require,read,table,output
sys.path.insert(0,str(BASE/"tools"))
from bulk import branch as history,caps

# Same approved 3.496 mA bleed allowance. Sweep the full CT temperature and
# initial bound. Do not substitute the 64.6 nF sensitivity from the archived tool.
slews=[r for r in read(HOME/"checks/power/charge.csv") if r["chip"]=="U153"]
def branch(cap):
    return max(float(r["peak_mA"]) for r in slews if float(r["bulk_uF"])==cap)

require(min(float(r["us_per_V"]) for r in slews)==16883.25 and
        max(float(r["us_per_V"]) for r in slews)==31411.25,"CT envelope")

geo,pcb=load(Path(sys.argv[1]).resolve())
parts,pins=fitted()
out=HOME/"checks/power"
stacks={
    "E912":{},
    "7628B":dict(inner_scale=30/35,z=[0,.253,.433,1.087,1.267,1.520]),
    "trial203":dict(inner_scale=30/35,z=[0,.253,.486,1.034,1.267,1.520]),
    "trial200":dict(inner_scale=30/35,z=[0,.253,.483,1.037,1.267,1.520])}
def solve(t=125,worst=True,stack="E912"):
    return rails.solve(geo,t,worst,**stacks[stack])[0]

def validate():
    for r,mpn in dict(R151="WSL1206R1500FEA",R128="WSL1206R0200FEA",R155="RNCF0603TKY4K70",R156="RNCF0603TKY2K00",R153="WSLP0603R0500FEA",
            C168="CL10B225KP8NNNC",U151="LM63625DQPWPRQ1",L151="XGL6030-682MEC",U121="LM5164DDAR",
            C206="6TPE680MI",U152="TPS22953DQCR",U153="TPS22953DQCR").items():
        require(parts[r]["MPN"]==mpn,r)
    require(pins["R155"]=={"1":"3V3_SOURCE","2":"3V3_FB_ADJ"} and pins["R156"]["2"]=="GND" and "R180" not in pins and "R180" not in parts and
            pins["U151"]["9"]==pins["R156"]["1"]==pins["R155"]["2"] and pins["U151"]["7"]=="3V3_VCC_INTERNAL","U151 divider")
    require(parts['R157']['Value'].startswith("10k") and pins["U151"]["6"]==pins["R157"]["1"],"VSEL")
    require(parts["C206"]["Capacitance_Condition"]==__import__("bulk").part["Capacitance_Condition"],"storage")
    esp=(BASE/"firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino").read_text()
    require("NimBLEDevice::setPower(0)" in esp and esp.count("NimBLEDevice::getPower(NimBLETxPowerType::")==3,"radio limits")
validate()
# Keep sealed resistance rows as an independent oracle, never as inputs.
baseline=read(BASE/"checks/paths.csv")
routes={r["load"]:float(r["mOhm"]) for r in baseline}
paths={}
for r in baseline:
    paths.setdefault(r["net"],(r["source"],{}))[1][r["load"]]=1.
require(len(routes)==25 and len(paths)==10,"path list")
rails.LOADS["+3V3"][1]["U202.5"]=0.
joint=[]
for t,worst in ((25,False),(100,False),(100,True),(125,True)):
    for stack in stacks:
        for n,src,dst,current,R,drop,mw in solve(t,worst,stack):
            joint.append(dict(stack=stack,T_C=t,min_foil=int(worst),net=n,source=src,load=dst,
                              A=current,mOhm=R,mV=drop,net_mW=mw))
table(out/"shared.csv",joint)
require(len(joint)==68*len(stacks),"current paths")
rails.LOADS=paths
res={}
tracks=[]
for stack in stacks:
    res[stack]={}
    for net,src,dst,amp,R,drop,mw in solve(stack=stack):
        require(pins[src.split('.')[0]][src.split('.')[1]]==pins[dst.split('.')[0]][dst.split('.')[1]]==net,(src,dst))
        if stack=="E912":
            # Replay direct takeoffs, DBV input, VIN pins and supervisor supply.
            expected={"U151.12":15.585790,"U202.5":29.852285,"U403.1":5.391061,"R401.1":40.505939,"R151.1":54.813700,"U152.1":6.757223,"R128.1":3.295252}.get(dst,routes[dst])
            require(abs(expected-R)<.00001 and R<=routes[dst]+.00001,(src,dst,R,routes[dst]))
        res[stack][dst]=R*.001
        tracks.append(dict(stack=stack,net=net,source=src,load=dst,mOhm=R,E9_control_mOhm=routes[dst]))
table(out/"paths.csv",tracks)
# Model upper and lower resistor independently. Include combined currents
# in the upper leg. Retain the old 50 mΩ link allowance for the dedicated return.
life=[]
def fb(label,ppm,top_drift,abs_ohm,bot_drift,delta,decision,revised=False):
    vals=[]
    for sign in (-1,1):
        rt=11800*(1+sign*(.001+delta*ppm*1e-6+top_drift))+sign*abs_ohm
        rb=4990*(1-sign*(.0001+delta*5e-6+bot_drift))+(.05 if sign<0 else 0)
        bias=1.e-7
        if revised:
            # 100 nA FB limit plus 50 nA reserved for leakage on the board.
            # Apply independent adverse signs and 50 mOhm at both terminals.
            rt=4700*(1+sign*((.0001 if ppm==5 else .0002)+delta*ppm*1e-6+top_drift))+sign*abs_ohm
            rb=2000*(1-sign*(.0001+delta*5e-6+bot_drift))-sign*.05
            bias=1.5e-7
        vref=1+.015*sign
        volts=vref*(1+rt/rb)+sign*bias*rt
        vals.append(volts)
        life.append(dict(case=label,top_ppm=ppm,top_drift=top_drift,top_absolute_ohm=abs_ohm,bottom_drift=bot_drift,
                         temperature_change_K=delta,sign=sign,top_ohm=rt,bottom_ohm=rb,ref_V=vref,source_DC_V=volts,
                         source_with_ripple_V=volts+sign*.03,dc_low_mV=(volts-3.28)*1000 if sign<0 else "",
                         high_mV=(3.46-volts-.030)*1000 if sign>0 else "",
                         top_mW=(volts-vref)**2/rt*1000,bottom_mW=vref*vref/rb*1000,
                         input_bias_nA=bias*1e9,divider_mA=vref/rb*1000,applicable=decision))
    return tuple(vals)
fb("E911",10,0,0,0,100,"historical")
fb("Vishay scalar",25,.0005,.01,0,100,"review only")
fb("Vishay + R156",25,.0005,.01,.0001,100,"trial")
vishay=fb("Vishay low load 8000 h",25,.001,.02,.0001,125,"rejected")
fb("Vishay sensitivity",25,.005,.05,.0001,125,"rejected")
fb("PTFR initial",10,0,0,0,125,"screen")
fb("PTFR + older RNCF",10,.001,.01,.0001,125,"prior drawing only")
prior=fb("PTFR + RNCF",10,.001,.01,.0005,125,"prior unload control")
middle=fb("4k70 / 2k00",10,.001,.05,.0005,125,"second unload control",True)
lo,hi=fb("RNCF pair",5,.0005,.05,.0005,125,"conditional",True)
twice=fb("RNCF pair doubled drift",5,.001,.05,.001,125,"sensitivity",True)
heavy=fb("RNCF pair high drift",5,.005,.05,.002,125,"rejected",True)
require(lo>3.293 and hi<3.407 and middle[1]-hi>.0029 and twice[0]>3.28 and
        twice[1]+.03<3.46 and heavy[0]<3.28,"RNCF drift controls")
extended=fb("4k70 / 2k00 doubled drift",10,.002,.05,.001,125,"sensitivity",True)
lim=fb("4k70 / 2k00 high drift",10,.005,.05,.002,125,"out of profile",True)
require(lo>3.290 and hi<3.410 and prior[1]-hi>.017 and extended[0]>3.28 and
        extended[1]+.03<3.46 and lim[0]<3.28,"divider drift controls")
fb("Vishay + RNCF current",25,.001,.02,.0005,125,"rejected")
outside=fb("PTFR sensitivity",10,.005,.05,.001,125,"out of profile")
table(out/"feedback.csv",life)
require(lo>3.28 and hi+.03<3.46 and min(vishay[1],outside[1])+.03>3.46,life)
# R155 regulator and U202 supervisor are physically separated.
aux={"U1001.14":.040,"U301.3":.04,"U1002.3":.04,"U1102.8":.065,"U601.16":.045,"U202.5":0}
sense=[]
for stack in stacks:
    for state,cpu,sd,pending in (("review",.36,.18,False),("write",.36,.18,False),("settled",.24,.18,False),
                            ("overlap",.24,.18,False),("start",.020,0,True),("start-clean",.020,0,True)):
        for cap in (caps if state in ("overlap","start") else [0]):
            battery=branch(cap)/1000 if cap else .00344 if state=="review" else .005
            amps={**aux,"U201.2":cpu,"U801.1":sd,"U153.1":battery}
            if pending:amps["U1102.8"]=.005
            total=sum(amps.values())
            rails.LOADS={"3V3_SOURCE":("L151.2",{"R153.1":total}),"+3V3":("R153.2",amps)}
            rows=solve(stack=stack)
            sp,=[r for r in rows if r[2]=="U202.5"]
            common=rows[0][5]+54*total
            for distribution,shared in [("single",sp[4]*total),("distributed",sp[5])]:
                ripple,ret=(2,1) if state=="start-clean" else (30,0) if state=="review" else (30,5)
                trip=3070*1.015*(1.025 if pending else 1.)
                need=trip+common+shared+ripple+ret
                if state not in ("review","write"):
                    require(need<3280 and need<1000*lo,(stack,state,cap,distribution,need))
                sense.append(dict(stack=stack,state=state,bulk_uF=cap,total_A=total,distribution=distribution,
                    sense_mOhm=sp[4],common_mV=common,shared_mV=shared,ripple_mV=ripple,return_mV=ret,
                    trip="rising" if pending else "falling",threshold_mV=trip,
                    required_source_mV=need,margin3200_mV=3200-need,margin3250_mV=3250-need,margin3280_mV=3280-need,
                    feedback_margin_mV=lo*1e3-need))
table(out/"sense.csv",sense)
require(min(r["margin3200_mV"] for r in sense)<0,"missing failed sense control")
# Remeasure the steady, charging, boot and forbidden overlap budgets. Fixed
# 8 mA includes the actual shunt, both feedback legs and reserve.
backup=max(float(r["peak_mA"]) for r in read(HOME/"checks/retention.csv"))
# 75 mA accessories + 4 mA rail movement + 6 mA for U501,
# divider and remaining excitation loads. Preserve 78 mA as the old control only.
legacy_fixed=.078*5.10/(.80*4.65)+.045+.002+backup/1000+.010+.010+.008
# Use the entire U403 branch allocation even when the assumed 470 Ohm
# path draws less. Match the simultaneous PG, reset, shunt and spare
# current budget in stages.py. Preserve the historic calculation above.
standby=.090
require(45+2+7.1+.35<55 and .055+.010+.010+.008+.0008+.00055+.00080<standby,
        "auxiliary current")
fixed=.085*5.10/(.80*4.65)+standby
def numeric(ref,suffix):
    tag=parts[ref]["Value"].split()[0]
    require(tag.endswith(suffix),ref)
    return float(tag[:-len(suffix)])
ron=1000*numeric('R121','k')
inductance=1e-6*numeric('L121','u')
shunt=numeric('R137','R')
require((5.10-4.079)/(shunt*.967)<.008 and pins["R137"]["2"]=="GND","8 mA local allocation")
require(21000<=ron<=35000 and 5.6e-6<=inductance<=15.0001e-6,"power revision")

require(backup<7.1,"receiver charging")
from heat121 import temp_loss,max_allowed
loads=[]
for cpu,sd,cap,eta,theta,vin,stack in product([240,360],[0,180],[0,*caps],[.75,.80,.85],[43.4,70],[8,12,16],stacks):
    bulk=branch(cap) if cap else 5
    digital=(cpu+sd+bulk+230)/1000
    buck=digital*3.46/(eta*4.55)
    amps=fixed+buck
    legacy_amps=legacy_fixed+(cpu+sd+(history(cap) if cap else 5)+230)*.001*3.46/(eta*4.55)
    old=temp_loss(vin,legacy_amps,True)[0]
    measured=amps+.010
    loss,pp,other=temp_loss(vin,measured,False)
    tj=60+theta*loss
    main=(5.1*measured+loss+.1)/vin+.010
    r=res[stack]
    root=4.90-(measured-.008)*(r["R128.1"]+.05)-.030
    # Retain the prior 50 mOhm upper sensitivity for R128 and the switch.
    # Fitted R128 and R151 limits are 18..23 and 142..159 mOhm, respectively.
    buckin=root-(measured-.008)*r["R151.1"]-(buck+.010)*(.159+r["U152.1"]+.05+r["U151.12"])
    sensor=root-(measured-.008)*r["U1401.12"]
    v3=3.20-digital*(r["R153.1"]+.054)-.030
    esp=v3-digital*r["U201.2"]
    card=v3-digital*r["U801.1"]-sd*.001*(.15+r["J801.4"])
    accepted=cpu==240 and eta>=.8 and theta<=43.4
    ok=(measured<=.93 and main<=.80 and main+.9<=1.80 and tj<=125 and buckin>=4.55 and sensor>=4.65 and min(esp,card)>=3)
    if accepted:require(ok,(cpu,sd,cap,vin,stack,amps,main,tj,buckin,sensor))
    loads.append(dict(stack=stack,vin_V=vin,eta=eta,theta=theta,CPU_mA=cpu,card_mA=sd,charging_uF=cap,
        bulk_mA=bulk,digital_A=digital,fixed_A=fixed,U121_mA=amps*1000,legacy_U121_mA=legacy_amps*1000,reserve_incl_10_mA=(.93-measured)*1000,
        historical_Tj_C=60+theta*old,Tj_C=tj,ripple_A=pp,extra_W=other,U121_W=loss,max_ambient_C=125-theta*loss,
        main_A=main,F1_A=main+.9,U151_V=buckin,U1401_V=sensor,esp_V=esp,card_V=card,
        electrical_screen=ok,in_stress_profile=accepted,permitted_sequence=accepted and ok and not (cap and sd)))
table(out/"load.csv",loads)
require(len(loads)==1728 and any(not r["electrical_screen"] for r in loads),"load controls")
require(not any(r["permitted_sequence"] for r in loads if r["charging_uF"] and r["card_mA"]),"overlap")
for cpu,checks in [(360,[925.17,954.68,962.30,969.91,1004.42]),(240,[811.10,None,None,855.85,890.35])]:
    control={r["charging_uF"]:round(r["legacy_U121_mA"],2) for r in loads if r["CPU_mA"]==cpu and r["card_mA"]==180
             and r["theta"]==43.4 and r["eta"]==.80 and r["vin_V"]==8}
    require(all(v0 is None or abs(control[c]-v0)<=.01 for c,v0 in zip((0,544,680,816,1432.08),checks)),control)
thermal=[]
for vi,ta,theta in product((8,12,16),(25,60,70,85,105),(35,43.4,55,70)):
    limit=max_allowed(vi,theta,ta)
    thermal.append(dict(Vin_V=vi,ambient_C=ta,theta=theta,estimated_max_inclusive_A=limit,available_mA=limit*1000-10,
        measured_990mA_Tj_C=ta+theta*temp_loss(vi,.99,False)[0],historical_990mA_Tj_C=ta+theta*temp_loss(vi,.998,True)[0]))
table(out/"derating.csv",thermal)
require(any(r["vin_V"]==8 and r["theta"]==43.4 and r["CPU_mA"]==360 and r["eta"]==.8 and
            r["card_mA"]==180 and r["charging_uF"]==0 and r["U121_mA"]>930 for r in loads),"old unrestricted CPU")
require(all(r["reserve_incl_10_mA"]>=0 and r["F1_A"]<=1.8 and r["electrical_screen"]
            for r in loads if r["in_stress_profile"]), "load limit")
require(any(r["ambient_C"]==85 and r["theta"]==43.4 and r["Vin_V"]==8 and
            abs(r["historical_990mA_Tj_C"]-140.85)<.02 for r in thermal),"historical thermal anchor")
print("DC",len(tracks),"paths,",len(sense),"supervisor cases,",len(loads),"load screens")
for key in ("in_stress_profile","permitted_sequence"):
    f=[r for r in loads if r[key]]
    print(key,len(f),"minimum after 10 mA",round(min(r["reserve_incl_10_mA"] for r in f),3),
          "Tj",round(max(r["Tj_C"] for r in f),3),"main",round(max(r["main_A"] for r in f),4))
