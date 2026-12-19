"""Independent PA1616D backup challenge. Vary the unguaranteed charging path.

The storage node here is the internal node of the ideal EDLC. Treat
every retained result as a prediction for a bench capture. PA1616D does not
guarantee this Thevenin source or a supercapacitor charge waveform. C406
can increase first current. Bound its ideal-step response separately.
"""
from itertools import product
import math
from results import HOME,fitted,output,read,require,table
p,n=fitted()
for r,m in dict(U401="PA1616D",C407="FMR0H104ZF",R412="CRCW0603100RFKEA",C406="GCM188R71H104KA57D").items():
    require(p[r]["MPN"]==m,r)
require(n["R412"]["2"]==n["U401"]["4"]==n["C406"]["1"] and
        n["R412"]["1"]==n["C407"]["1"] and n["C407"]["2"]=="GND","backup network")
out=HOME/"checks/power"
# The earlier study lumped all drain at pin 4. Compare that control with
# current divided between receiver and EDLC, including 150 uA leakage.
drains=[(18.,0.),(18.,10.),(18.,57.),(18.,150.),(45.,123.),(168.,0.),(45.,200.)]
def mark(rail,vf,ri,cap,esr,link,rtc,leak):
    drop=rail-vf
    rp=esr+link
    total=ri+rp
    a=rtc*1.e-6
    b=leak*1.e-6
    steady=drop-ri*(a+b)-rp*b
    # Slow branch. Bypass may initially draw from the same source too.
    tau=total*cap
    peak=(drop-ri*a)/total
    step=drop/ri
    def terminal(sec):
        return steady*(1-math.exp(-sec/tau))
    def draw(sec):
        return b+(peak-b)*math.exp(-sec/tau)
    def stop(sec):
        return max(0.,terminal(300)-(a+b)*sec/cap-rp*a)
    def crank(t):
        v=0.
        floor=10.
        for on in (t,2.,2.,2.,2.):
            v=steady+(v-steady)*math.exp(-on/tau)
            v=max(0.,v-10*(a+b)/cap)
            floor=min(floor,max(0.,v-rp*a))
        return floor
    v=crank(300)
    # The >150 uA duration refers to charging current into C407.
    # No time above that limit is approved by this computation.
    duration=tau*math.log((peak-b)/(.000150-b)) if leak<150 and peak>.000150 else (0. if peak<=.000150 else None)
    seconds=0.
    if crank(1800.)<2.:
        seconds=None
    else:
        left,right=0.,1800.
        for _ in range(28):
            c=(left+right)/2
            if crank(c)<2.:left=c
            else:right=c
        seconds=right
    # In the de-energized state only the receiver current crosses R412.
    # The constant drains below 2 V are pessimistic, never evidence of operation.
    return dict(rail_V=rail,diode_V=vf,source_ohm=ri,C_F=cap,ESR_ohm=esr,R412_ohm=link,
        rtc_uA=rtc,leak_uA=leak,initial_source_limit_mA=1e3*step,bulk_peak_mA=1e3*peak,
        time_constant_s=tau,bulk_over_150uA_s=duration,indefinite=duration is None,
        bulk_30min_uA=1e6*draw(1800.),peak_link_mW=1e3*link*peak**2,
        peak_ESR_mW=1e3*esr*peak**2,R412_discharge_mV=1e3*a*link,
        first_V=max(0.,terminal(2)-10*(a+b)/cap-rp*a),precharged_min_V=v,
        brief_stop_V=stop(300),pit_stop_V=stop(1800),required_precharge_s=seconds,
        step_within_budget=step<=.0071,
        precharged_above_floor=v>=2.,exceeds_150uA_drain=rtc>150,
        no_30min_margin=draw(1800.)>=.000150,
        screen_30min_margin_uA=150-1.e6*draw(1800.),
        bounded=470<=ri<=620 and rtc<=150 and rtc+leak<=168)
cases=[mark(x,y,z,c,r,t,a,b)for x,y,z,c,r,t in
       product((3.15,3.465),(.15,.50),(20.,220.,430.,467.,470.,510.,560.,620.,680.,1000.,1500.),
        (.056,.080,.100,.180),(0.,10.,50.,200.),(96.7,103.3))for a,b in drains]
table(out/"backup-source.csv",cases)
screen=[r for r in cases if r["bounded"]]
require(len(screen)==2560 and all(r["step_within_budget"] and r["precharged_above_floor"] for r in screen),
        "source window")
require(max(r["first_V"] for r in screen)<2 and any(r["pit_stop_V"]<2 for r in screen)
        and any(r["no_30min_margin"] for r in screen),"retention controls")
require(any(not r["step_within_budget"]for r in cases if r["source_ohm"]==430) and
        any(not r["precharged_above_floor"] for r in cases if r["source_ohm"]==680),"source counterexamples")
# 150 uA at exactly 30 minutes leaves no allowance for the charging
# tail and instrumentation. Require a positive measured margin. A finite
# charging pulse still requires its own supplier disposition.
reserve=[r for r in screen if r["leak_uA"]<=123]
require(min(r["screen_30min_margin_uA"] for r in reserve)>=26 and
        sum(r["no_30min_margin"] for r in screen)==512,"30 minute reserve")
data=read(HOME/"checks/retention.csv")
require(len(data)==1750 and max(float(r["peak_mA"])for r in data)<.0071*1.e3,"ngspice")
report=dict(total=len(cases),bounded_cases=len(screen),min_precharged_V=min(r["precharged_min_V"]for r in screen),
    max_charge_step_mA=max(r["initial_source_limit_mA"]for r in screen),
    max_EDLC_charge_mA=max(r["bulk_peak_mA"]for r in screen),
    max_R412_mW=max(r["peak_link_mW"]for r in screen),max_EDLC_ESR_mW=max(r["peak_ESR_mW"]for r in screen),
    slowest_ideal_precharge_s=max(r["required_precharge_s"]for r in screen),
    pit_stop_misses=sum(r["pit_stop_V"]<2 for r in screen),
    bulk_30min_no_margin=sum(r["no_30min_margin"] for r in screen),
    disposition="HOLD. Require real module charge limits, repeated EDLC charging approval, steady current and uninterrupted captures.")
output(out/"backup-source.json",report)
print(report)
