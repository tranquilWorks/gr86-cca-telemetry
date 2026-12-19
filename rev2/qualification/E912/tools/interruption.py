"""Brownout, discharge and prebiased restart. Passive screens exclude unverified active-load behavior."""
from itertools import product
from math import exp,log
from results import HOME,require,fitted,table,read

p,n=fitted()
out=HOME/"checks/power"
for ref,part in {
    "U152":"TPS22953DQCR","U153":"TPS22953DQCR","U154":"MAX811MEUS+T",
    "R158":"HoRS2512-1W-300mR-1%","R165":"CRM2512-FX-4R70ELF",
    "R168":"RNCF0603TKW1K00","C206":"6TPE680MI","C162":"PXTE010M477E040STU",
    "C168":"CL10B225KP8NNNC","R164":"CRCW06036K80FKEA","Q152":"DMG2302UKQ-7"}.items():
    require(p[ref]["MPN"]==part,ref)
require(n["C206"]["1"]==n["R168"]["1"]==n["R158"]["2"]=="3V3_BULK_DAMPED" and
        n["R158"]["1"]==n["U153"]["9"]=="3V3_BULK_SWITCHED" and
        n["U152"]["3"]==n["U154"]["4"] and n["C162"]["1"]==n["U151"]["12"],"stored energy path")
gate=[r for r in read(out/"gates.csv") if float(r["divider_ohm"])==2200 and float(r["R164"])==6800]
require(len(gate)==1664 and all(r["passes"]=="True" for r in gate),"gates")
lat=lambda k:max(float(r[k])*1e6-85 for r in gate)
require(lat("cutoff")<30 and lat("strong")<100,"turn-off")
# 125 mV overdrive matches the MAX811 data sheet test. Delays for M
# (40 us) and T (20 us) are typical. 50 us here is an acceptance
# allocation for M, and MUST be measured through local bypass at U154.
# Allow 100 mV initial path drop plus an abrupt loss of C162 support
# from upstream. The 0.12 ohm bound includes ESR, interconnect and fixture.
# All current arguments are total current at the retained link. An input
# short forcing this node down is a different fault, treated below.
holds=[]
for grade,cap,res,load,sense,gate_us in product(("T","M"),(210.56,376.,470.,994.),(.04,.12,.25),
                                            (.4,.8,.93,1.5),(20.,40.,50.,100.),(lat("cutoff"),30.)):
    start=(4.25 if grade=="M" else 3.)-.125-.1
    volts=start-load*(res+(sense+gate_us)/cap)
    valid=grade=="M" and res<=.12 and load<=.93 and sense<=50
    holds.append(dict(grade=grade,bulk_uF=cap,ESR_path_ohm=res,net_A=load,trigger_V=start+.1,
                sense_us=sense,gate_us=gate_us,VIN_end_V=volts,
                headroom_mV=1000*(volts-3.5),peak_limit_A=(start-3.5)/(res+(sense+gate_us)/cap),
                within_contract=valid,remains_above_3V5=volts>=3.5))
table(out/"interrupted.csv",holds)
live=[r for r in holds if r["within_contract"]]
require(len(live)==144 and all(r["remains_above_3V5"] for r in live) and
        all(not r["remains_above_3V5"] for r in holds if r["grade"]=="T") and
        any(not r["remains_above_3V5"] for r in holds if r["grade"]=="M"),"M hold allocation")

# With bias present a 10 us MR pulse is the guaranteed input, not the 100 ns
# typical glitch immunity. PG low qualification and propagation require capture.
# Test incomplete restarts after an asserted PG, also at the start and end
# of the timeout. The removed RC could keep U151 enabled for a short PG event.
restart=[]
for pf,pg,supply,vol,pulse,v0 in product((50,100,300),(.6,1.,3.),(4.55,5.10),(.05,.4),
                                          (.1,1.,5.,10.,15.,20.,50.,100.,1000.),(0.,.5,1.)):
    # pg is the verified MINIMUM available sink in mA before reaching the
    # specified VOL. Below that voltage no discharge current is assumed.
    sink=pg-(supply-vol)/10-.011
    edge=(supply*.999-vol)*pf*.001/sink if sink>0 else float("inf")
    width=max(0.,pulse-edge)
    regular=pf<=100 and pg>=.6 and pulse>=20
    old=3.432*max(0.,supply*v0-.4)/pg*1000
    restart.append(dict(C_MR_pF=pf,PG_sink_mA=pg,supply_V=supply,VOL_V=vol,PG_pulse_us=pulse,
        old_fraction=v0,old_C165_uJ=.5*3.432*(supply*v0)**2,old_ideal_discharge_us=old,
        MR_low_min_us=width,MR_valid=width>=10,required=regular,below_old_discharge=pulse<old,
        earliest_new_release_ms=140 if width>=10 else "not guaranteed"))
table(out/"interrupt-MR.csv",restart)
require(all(r["MR_valid"] for r in restart if r["required"]) and
        any(r["required"] and r["below_old_discharge"] for r in restart) and
        any(not r["MR_valid"] for r in restart),"PG pulse aperture")

# TI SLVSCT5D 9.3.7. Reverse blocking only after disable and a typical
# 10 us response. A forced upstream short is NOT the connector-open case.
# Bound the current and charge that a stiff clamp could see if the channel
# were to stay fully on, without inferring an allowed surge or turn-off time.
reverse=[]
for branch,v,cap,r,delay in product(("U152","U153"),(3.46,5.10),(210.56,994.,1432.08),
                                   (.05,.12,.30,.42),(1.,10.,20.,50.)):
    if (branch=="U152")!=(v==5.10) or (branch=="U153")!=(cap==1432.08):continue
    if (branch=="U153")!=(r>=.30):continue
    y=exp(-delay/(r*cap))
    reverse.append(dict(switch=branch,initial_V=v,C_uF=cap,total_ohm=r,time_us=delay,
        initial_A=v/r,remaining_V=v*y,charge_uC=v*cap*(1-y),lost_mJ=.0005*cap*v*v*(1-y*y),
        above_5A=v/r>5,disabled_11uA_droop_100ms_mV=1100/cap,classification="fault sensitivity only"))
table(out/"reverse-fault.csv",reverse)
require(any(r["above_5A"] for r in reverse),"clamp control")

# R165. Bound the first pulse by a rectangle to 0.30 V, then bound the
# residual tail continuously. A stuck-on source invalidates the RC bound.
# Bourns CRM2512, resistance >=1 ohm curve, p3. Use 10 W at 100 ms,
# below the plotted line, and apply the DC derating slope as an extra
# screen. The curve is not evidence of a repetitive pulse rating.
stress=[]
for ta,co,hold,r,lead,dwell in product((60.,70.,85.,105.),(40.,103.2,150.),
              (0.,1432.08),(4.7*.965,4.7*1.035),(0.,.75),(.05,.14,.56,1.)):
    c=co+hold
    ratio=min(1,(155-ta)/85)
    first=3.46**2/r
    # 0.75 ohm represents switch/reservoir and copper loss for time only.
    # For power and energy, charge the entire capacitor loss to R165.
    time=c*(r+lead)*log(3.46/.30)*.001
    e=.5*c*3.46**2*1.e-6
    avg=e/dwell
    pulse=first<=10*ratio and time<=100
    thermal=avg+.30**2/r<2*ratio
    stress.append(dict(ambient_C=ta,source_uF=co,C206_backfeed_uF=hold,series_ohm=lead,R165_ohm=r,
        repetition_s=dwell,initial_W=first,initial_A=3.46/r,upper_mJ=1000*e,time_to_300mV_ms=time,
        average_W=avg,continuous_screen_W=2*ratio,single_pulse_screen_W=10*ratio,
        one_pulse=pulse,energy_screen=thermal,interval_contract=dwell>=.14,
        sustained_drive_OK=first<=2*ratio))
table(out/"CRM.csv",stress)
require(all(r["one_pulse"] and r["energy_screen"] and not r["sustained_drive_OK"] for r in stress),
        "R165 pulse controls")

# The early-reenable control deliberately reconnects U153 immediately
# at its EN edge. A charged C206 must instead see a higher +3V3 rail
# before appreciable conduction. Include 11 uA reverse-leakage sensitivity.
switch=[r for r in read(out/"switch.csv") if r["pin"]=="U153.EN"]
earliest=min(float(r["min_rise_V"]) for r in switch)
rejoin=[]
for cb,rail,dwell,load,charge in product((304.64,680.,1432.08),(3.28,3.46),
                   (.005,.05,.14,.56,1.),(earliest,3.10,3.20,3.28),(0.,11.)):
    rb=1010.
    eq=charge*1e-6*rb
    residual=eq+(rail-eq)*exp(-1e6*dwell/(rb*cb))
    diff=load-residual
    rejoin.append(dict(C206_uF=cb,initial_V=rail,off_s=dwell,leak_uA=charge,connect_V=load,
                remaining_V=residual,reverse_bound_A=max(0.,-diff)/(.30*.965),
                forward_margin_mV=1000*diff,required=dwell>=.14 and load>=3.20,
                no_reverse=diff>=0))
table(out/"C206-restart.csv",rejoin)
require(all(r["no_reverse"] for r in rejoin if r["required"]) and
        any(not r["no_reverse"] and r["off_s"]>=.14 for r in rejoin),"prebias control")
print("U151 lower VIN",min(r["VIN_end_V"] for r in live),"CRM peak W",max(r["initial_W"] for r in stress),
      "rejoin mV",min(r["forward_margin_mV"] for r in rejoin if r["required"]))
