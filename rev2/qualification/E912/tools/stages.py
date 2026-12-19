"""Simultaneous rail charge, eFuse load and U202 ordering, keyed to the assembled population.

Charge terms bound a monotone output following a linear reference at the named rate.
Switching ripple, actual peak slew, thermal impedance and asynchronous reset behavior
require time-aligned captures. Never credit the model for releasing hardware.
"""
from itertools import product
import math
from results import HOME,table,require,fitted,read
from heat121 import temp_loss
p,n=fitted()
out=HOME/"checks/power"
def bind(r,mpn,*pairs):
    require(p[r]["MPN"]==mpn and all(n[r][str(i)]==net for i,net in pairs),r)
def named(r,val,*pairs):
    require(p[r]["Value"].split()[0]==val and all(n[r][str(i)]==net for i,net in pairs),r)

bind("R168","RNCF0603TKW1K00",(1,"3V3_BULK_DAMPED"),(2,"GND"))
bind("C206","6TPE680MI",(1,"3V3_BULK_DAMPED"),(2,"GND"))
named("R158","300m",(1,"3V3_BULK_SWITCHED"),(2,"3V3_BULK_DAMPED"))
bind("U153","TPS22953DQCR",(1,"+3V3"),(4,"3V3_BULK_ENABLE"),(7,"GND"),(9,"3V3_BULK_SWITCHED"))
bind("U202","TPS3808EG33DBVRQ1",(1,"SUP_RESET_RAW"),(3,"+3V3"),(5,"+3V3"),(4,"SUP_RESET_DELAY"))
named("R204","100k",(1,"+3V3"),(2,"SUP_RESET_DELAY"))
named("R201","10k",(1,"+3V3"),(2,"ESP_EN"))
named("R203","1k",(1,"SUP_RESET_RAW"),(2,"ESP_EN"))
named("R808","100k",(1,"SD_POWER_EN"),(2,"GND"))
bind("U201","ESP32-S3-WROOM-1-N8R2",(3,"ESP_EN"),(35,"SD_POWER_EN"))
bind("U801","TPS22918DBVR",(3,"SD_POWER_EN"))
bind("C156","C3225X7R2A225K230AB",(1,"3V3_SOURCE"))
bind("C204","CL32B106KBJNNNE",(1,"+3V3"))
bind("R151","WSL1206R1500FEA",(1,"+5V"),(2,"3V3_ISO_IN"))
named("R153","50mR",(1,"3V3_SOURCE"),(2,"+3V3"))
for r,pin in [("U151","8"),("U121","6"),("U1401","14"),("U501","7"),("R508","2"),("R509","1")]:
    require(n[r][pin]=="CORE_RAILS_GOOD",r)
named("R508","4.7k",(1,"+3V3"))
named("R509","22k",(2,"GND"))
def uf(r):
    s=p[r]["Value"].split()[0]
    return float(s[:-1])*{"u":1.,"n":.001}[s[-1]]
banks=[]
def bank(net,expected):
    refs=sorted(r for r,d in n.items() if r in p and r.startswith("C") and set(d.values())=={net,"GND"})
    require(all("DNP" not in p[r]["Value"] for r in refs),net)
    for r in refs:
        banks.append(dict(net=net,ref=r,MPN=p[r]["MPN"],uF=uf(r),maximum_uF=uf(r)*1.56))
    v=math.fsum(uf(r) for r in refs)
    require(abs(v-expected)<1e-8,(net,refs,v))
    return v
vsrc=bank("3V3_SOURCE",46.3)
vbus=bank("+3V3",49.4)
require(vsrc>=44 and len(banks)==27,"LM63625-Q1 table 8-2")
table(out/"U151-capacitors.csv",banks)
charge=[r for r in read(out/"charge.csv") if r["chip"]=="U153"]
slow=max(float(r["us_per_V"]) for r in charge)
fast=min(float(r["us_per_V"]) for r in charge)
bulk=sorted(set(float(r["bulk_uF"]) for r in charge))
require((fast,slow)==(16883.25,31411.25) and bulk==[304.64,544,680,816,1432.08],"storage coverage")
rhot={}
for z in read(out/"paths.csv"):
    rhot.setdefault(z["stack"],{})[z["load"]]=float(z["mOhm"])/1000
require(len(rhot)==4 and all(len(v)==25 for v in rhot.values()),"hot foil")
# 45 GNSS, 2 quiescent, 7.1 backup, 10 analog, 10 auxiliary, 8 local shunt
# and dividers, 0.8 mA R164, 0.55 mA MR and 0.80 mA U154 plus
# 5.75 mA spare. Carry 10 mA of measurement error separately.
require(p["R164"]["MPN"]=="CRCW06036K80FKEA" and p["U154"]["MPN"]=="MAX811MEUS+T","auxiliary loads")
require(5.1/(6.8*.967)<.80 and 5.10/10+.011<.55 and 5.10/(.967*(1+2.2+4.7))+.05<.80,"PG steady loading")
require(max(float(r["peak_mA"]) for r in read(HOME/"checks/retention.csv"))<=7.1,"GNSS reserve")
standby=.090
def coupled(stack,vi,eta,theta,digital,oil=0.):
    r=rhot[stack]
    ib=digital*3.46/(4.55*eta)
    measured=ib+standby+oil+.010
    loss,pp,other=temp_loss(vi,measured,False)
    tj=60+loss*theta
    main=(5.10*measured+loss+.1)/vi+.010
    root=4.90-(measured-.008)*(r["R128.1"]+.05)-.030
    ver=root-(measured-.008)*r["R151.1"]-(ib+.010)*(.159+r["U152.1"]+.05+r["U151.12"])
    sensor=root-(measured-.008)*r["U1401.12"]
    return dict(stack=stack,Vin_V=vi,eta=eta,theta=theta,U151_output_A=digital,U151_input_A=ib,
        U1401_input_A=oil,U121_incl_error_A=measured,spare_mA=1000*(.93-measured),F101_A=main,
        F1_A=main+.9,Tj_C=tj,local_U151_V=ver,local_U1401_V=sensor,
        passes=measured<=.93 and main<=.8 and main+.9<=1.8 and digital<=.99 and tj<=125 and ver>=4.55 and sensor>=4.65)
rows=[]
for trial,cap in (("both 22u",vsrc+vbus+19.8+12),("only C204 reduced",vsrc+vbus+19.8),
                  ("only C156 reduced",vsrc+vbus+12),("E912",vsrc+vbus)):
    for t,cf,cb,eta in product((.8,1.,1.6,2.2),(.20,1.,1.56,1.72),bulk,(.75,.80,.85)):
        b=cb/fast+.003496+.0005
        # Average C*dV/dt over the ramp is also its peak for this stated profile.
        # Pessimistically coincide full digital/bleed, switch start and the whole bypass bank.
        amps=cap*cf*3.46/(t*1000.)+.230+.020+b
        active=(trial=="E912" and t>=1 and cf<=1.56 and eta>=.80)
        for vi,stack in product((8,12,16),rhot):
            rows.append(dict(population=trial,rise_ms=t,factor=cf,nominal_uF=cap,bulk_uF=cb,bulk_A=b,
                        in_profile=active,**coupled(stack,vi,eta,43.4,amps)))
table(out/"startup.csv",rows)
for tag in dict.fromkeys(r["population"] for r in rows):
    selected=[r for r in rows if r["population"]==tag and r["rise_ms"]>=1 and r["factor"]<=1.56 and r["eta"]>=.8]
    require(len(selected)==1080 and all(r["passes"] for r in selected)==(tag=="E912"),tag)
    print(tag,len(selected),sum(not r["passes"] for r in selected),"minimum headroom mA",min(r["spare_mA"] for r in selected))
require(any(not r["passes"] and r["population"]=="E912" and r["rise_ms"]<1 for r in rows),"slew control")
# The 2 ms minimum RESET-valid delay of U151 starts at its FB-valid
# threshold. U1401 and U501 are gated by both U151 and U121.
oil=read(HOME/"checks/sensors/soft-start.csv")
uv=min(float(r["input_V"]) for r in read(HOME/"checks/sensors/oil-trips.csv")
       if r["function"]=="UV" and r["edge"]=="rising")
require(4.0<uv<4.5 and len(oil)==1728 and set(float(r['Cff_uF']) for r in oil)=={.2,1.,1.47},"sensor ramp coverage")
# Until UV release, no switched port load. Include the full port immediately
# afterwards, even though inrush is already governed by dVdT. For the two
# falling-slope power curves maximize the shifted quadratic analytically.
peaks={}
for r in oil:
    if float(r["other_A"])!=.05:continue
    f=lambda x:float(r[x])
    c=(7.*f("ceramic")+94*f("TCJ"))*1e-6
    g=c/(f("tau_ms")*.001)
    ref=f("fb")
    top=ref*(1+5350/1014.3)
    x=f("initial_port_V")
    def peak(before):
        i=ref/1014.3+(0. if before else .085)
        left,right=(x,min(top,uv)) if before else (max(x,uv),top)
        # While the reference is ramping, charge and voltage increase
        # together. Apply the full load if the threshold has been crossed.
        first=x*(f("peak_ramp_A")+i) if before or x>=uv else 0.
        if right>=left:
            turn=min(right,max(left,(top+i/g)*.5))
            first=max(first,turn*(g*(top-turn)+i))
        return first/(f("rail_V")*f("eta"))+.005
    a,b=peak(True),peak(False)
    require(max(a,b)+1e-8>=f("peak_input_A"),"oil challenge")
    t=int(r["ref_us"])
    peaks[t]=max(peaks.get(t,0),a,b)
oil_rows=[]
for t,amp in sorted(peaks.items()):
    for cb,vi,stack in product(bulk,(8,12,16),rhot):
        digital=.230+.020+cb/fast+.003496+.0005
        oil_rows.append(dict(ref_us=t,in_profile=t>=400,bulk_uF=cb,earliest_UV_V=uv,
                      **coupled(stack,vi,.80,43.4,digital,amp)))
table(out/"oil-start.csv",oil_rows)
print("Excitation",peaks)
require(all(r["passes"] for r in oil_rows if r["in_profile"]) and
        any(not r["passes"] and r["ref_us"]==25 for r in oil_rows),"oil stage")
# Static bleed limit applies to the whole installed temperature and life interval.
bleed=[]
for name,f in [("initial",.01),("CRCW stress",.033),("RNCF drift",.0001+125*2e-6+.0005),("RNCF stress",.0025)]:
    minimum=1000*(1-f)
    i=3460/minimum
    bleed.append(dict(model=name,minus_fraction=f,min_ohm=minimum,bleed_mA=i,margin_uA=1000*(3.496-i),
               total_incl_error_mA=i+1.5,mW=i*3.46,passes=i<=3.496 and i+1.5<=5.))
table(out/"bleed.csv",bleed)
require([r["passes"] for r in bleed]==[True,False,True,True],"R168 drift")
# U153 can trip AFTER the earliest U202 rising edge. Wait a complete
# worst-case U151 startup from that edge before starting with zero charge.
# Require +3V3 at U153 to reach 3.10 V by then and stay there through reset.
# Also exercise slow starts that cannot satisfy the timing contract.
# Upper bound elapsed time by the entire ramp plus a full linear RC tail
# from an initially empty C206. The 20 ms quiet period is additional.
sw=read(out/"switch.csv")
upper_trip=max(float(r["max_rise_V"]) for r in sw if r["pin"]=="U153.EN")
earliest=3.07*.985
require(earliest<upper_trip<3.10,"late U153 trigger sensitivity")
print("Possible U153 delay mV",1000*(upper_trip-earliest))
settle=[]
for cb,rate,delay,rd,error,rail_delay in product(bulk,(fast,23820.,slow,50000.),(.1,2.,10.,60.),(.300,.48,.75),(.1,2.),(0.,2.2,50.)):
    finish=rate*3.46/1000
    rc=cb*rd*.001
    tail=rc*math.log((3.46/rd)/.0005)
    end=rail_delay+delay+finish+tail+20+error
    valid=rate<=slow and delay<=10. and rail_delay<=2.2
    settle.append(dict(uF=cb,earliest_supervisor_V=earliest,U153_latest_V=upper_trip,rail_delay_ms=rail_delay,us_per_V=rate,start_delay_ms=delay,R_series_ohm=rd,measurement_ms=error,
                  charge_ms=finish,tail_ms=tail,dwell_ms=20,latest_end_ms=end,guard_ms=180-end,
                  in_profile=valid,passes=end<180.))
table(out/"U153-settle.csv",settle)
require(all(r["passes"] for r in settle if r["in_profile"]) and
        any(not r["passes"] for r in settle),"U153 settling")
print("Dwell, latest end ms",max(r["latest_end_ms"] for r in settle if r["in_profile"]))
# This is incremental capacitance (imaginary admittance divided by omega)
# seen by the loop. Damping helps at high frequency. It cannot buy a DC exception.
ac=[]
for cb,cf,rb,hz,on in product(bulk,(.20,1.,1.56),(.2895,.3,.48),(0,100,1000,10000,40000,100000),(False,True)):
    b=cb*1e-6
    z=2*math.pi*hz*b
    extra=(cb/(1+(rb*z)**2)) if on else 0.
    co=cf*(vsrc+vbus)
    ac.append(dict(bulk_uF=cb,ceramic_factor=cf,R_ohm=rb,Hz=hz,enabled=on,ceramic_uF=co,
                   bulk_seen_uF=extra,bulk_conductance_S=(rb*z*z/(1+(rb*z)**2)) if on else 0.,
                   total_seen_uF=co+extra,above_10x66=co+extra>660,above_1mF=co+extra>1000))
table(out/"U151-admittance.csv",ac)
require(any(r["above_1mF"] and r["Hz"]==0 for r in ac) and
        all(not r["above_10x66"] for r in ac if r["Hz"]>=1000),"stability warning")
print("U151 frequency challenge. Bode and full-load step measurements still required.")
