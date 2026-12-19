"""Bound the full interval from F1 pickup to U202.5. A voltage-conditioned
screen, not a provider model, an OEM pulse schedule or a guaranteed VF curve.
"""
from decimal import Decimal
from itertools import product
import csv
import gzip
import json
import math
import sys
from results import HOME,BASE,sha,read,fitted,require,table,output
from d101 import FITS,vf
from heat121 import temp_loss
sys.path.insert(0,str(BASE/"bench/first-article"))
from input_path import d101_ok
require(sha(BASE/"bench/first-article/input_path.py")==
      "ce0164b3503dd19616c95d70bd95f902363250f246b707f25f6fcb40b7c950b7","shared sample rule")
parts,pins=fitted()
p=HOME/"checks/protection"
power=HOME/"checks/power"
require(parts["D101"]["MPN"]=="SDT15150VP5-13D" and parts["D1111"]["MPN"]=="S5JHE3_A/H"
        and pins["U202"]["5"]=="+3V3" and pins["U154"]["2"]=="/Power_3V3/RUN" and
        pins["U154"]["3"]==pins["U152"]["7"]=="/Power_3V3/ISO_PG" and
        pins["U154"]["4"]=="3V3_ISO_IN" and parts["U154"]["MPN"]=="MAX811MEUS+T",
        "pickup to sense topology")
dec=lambda x:Decimal(str(x))
def sample(v,d,gate=False,sense=False):
    return d101_ok(dec(v),dec(d),gate,sense)
for gate,sense,v in product((False,True),(False,True),(12,12.499999,12.5,16)):
    threshold=.75 if (v<12.5 and not(gate and sense)) else 1.15
    require(sample(v,threshold,gate,sense) and not sample(v,threshold+.000001,gate,sense)
            and not sample(v,0,gate,sense),("sample edge",gate,sense,v))
require(not sample(16.000001,.7,True,True),"upper terminal")
def rows(f):
    with gzip.open(p/(f+".csv.gz"),"rt") as stream:return list(csv.DictReader(stream))
cold=rows("start-current")
early=[r for r in cold if r["study"] in ("installed","mixed","loading","endurance") or
        r["study"]=="early" and float(r["initial_A"])<=.15]
drive=[r for r in rows("activation") if r["selected"]=="True"]
pickup=rows("pickup")
startup=[r for r in read(power/"startup.csv") if r["in_profile"]=="True"]
oil=[r for r in read(power/"oil-start.csv") if r["in_profile"]=="True"]
common=[r for r in read(power/"load.csv")if r["in_stress_profile"]=="True"]
spice=read(p/"branch-spice.csv")
fresh=[r for r in spice if r["family"] in ("regulated","harness","boundary")]
require(len(early)==2098 and len(drive)==3456 and len(pickup)==2068 and len(startup)==1080 and
        len(oil)==180 and len(common)==288 and len(fresh)==784,"coupled scopes")
def hi(data,k):
    return max(float(r[k])for r in data)
def lo(data,k):
    return min(float(r[k])for r in data)
require(all(r["all_ok"]=="True" for r in drive+pickup) and all(r["window_ok"]=="True"for r in fresh),"handoff cases")
# No inference about SENSE at a predicted timestamp. Apply .75 at
# every current level, including well beyond the normal SENSE edge.
phases=[]
for step,source,key,guard in (("gate+buck",early,"F101_peak_A",.010),
       ("F1+Q101",fresh,"raw_peak_A",.010),
       ("cable and gate refinement",pickup,"F101_peak_A",.010),
       ("GPS and isolation begin",drive,"F101_peak_A",.010),
       ("3V3 slew",startup,"F101_A",0),("oil excitation",oil,"F101_A",0),
       ("powered stressing",common,"main_A",0)):
    # startup, oil and load already carry 10 mA from stages and distribution.
    top=hi(source,key)+guard
    require(top<=.80 and lo(source,key)>0,(step,top))
    phases.append(dict(stage=step,cases=len(source),peak_A=hi(source,key),additional_A=guard,
                       total_A=top,reserve_mA=1000*(.80-top)))
# Complete the isolation ramp, PG qualification, RUN delay and interstage
# intervals with a continuous envelope on the upstream current. Both
# storage branches charge at once. Include the full digital and auxiliary
# start allowance until the 3.3 V ramp supersedes it.
ramps=[r for r in read(power/"charge.csv") if r["chip"]=="U152"]
restart=read(power/"restart.csv")
require(len(restart)==512 and lo(restart,"reserve_ms")>100 and
        hi(restart,"timeout_ms")==560 and lo(restart,"timeout_ms")==140 and
        hi(restart,"extra_ramp_ms")<40 and len(ramps)==90,"PG and RUN order")
for vi in (8,12,16):
    # U152 input bank before PG and while the RUN timer is active.
    # C206 is downstream of disabled U151 until the digital startup above.
    cap=(994+22.22*1.56)*1e-6
    charge=cap/.01688325+.0015
    amps=.15+charge+.010
    loss=temp_loss(vi,amps,False)[0]
    current=(5.1*amps+loss+.10)/vi+.010
    require(hi(drive,"U152_charge_A")<.062 and hi(ramps,"peak_mA")/1000-1e-12<=charge<.063 and current<.80,"slow-ramp budget")
    phases.append(dict(stage=f"pre-RUN hold at {vi} V",cases=1,peak_A=current-.010,additional_A=.010,
                       total_A=current,reserve_mA=1000*(.80-current)))
table(p/"D101-phases.csv",phases)
require(max(r["total_A"] for r in phases)<.80 and any(r["reserve_mA"]<2 for r in phases),"F101 reserve")
require(abs(vf("nominal",3)-.51)<1e-10 and abs(vf("hot",3)-.45)<1e-10 and
        vf("nominal",15)<=1. and vf("hot",15)<=.72,"DS42835 anchors")
# Independent forward gate uses a required cold-to-hot lot limit at 800 mA,
# not a Shockley fit. Require monotonicity, no reverse conduction and the
# instantaneous bound including probe error on all switching edges.
models=[]
for curve,amp in product([*FITS,"lot upper","legacy cold","legacy warm"],(.001,.01,.15,.55,.75,.80)):
    if curve=="lot upper":volt=.700
    elif curve.startswith("legacy"):
        # Historical E9 stress only. Limits of the installed S5J are not inferred.
        temperature=-20 if curve.endswith("cold")else 25
        volt=.80+.055*math.log(amp)-.0017*(temperature-25)
    else:volt=vf(curve,amp)
    bound=volt+.020
    models.append(dict(model=curve,current_A=amp,drop_V=volt,error_V=.020,upper_V=bound,
                       at12_pickup=sample(12,bound),at12_gate_only=sample(12,bound,True,False),
                       at12_after_sense=sample(12,bound,True,True),at12p5=sample(12.5,bound),
                       critical_reserve_mV=1000*(.75-bound)))
table(p/"D101-forward.csv",models)
require(all(r["at12_gate_only"] for r in models if r["model"] in
           ("lot upper","cold","hot","nominal","low")) and
        all(any(not r["at12_gate_only"] for r in models if r["model"]==m)for m in
           ("legacy cold","legacy warm","reject")),"forward curves")
# Hold the loaded local input above 10 V by construction at a steady F1
# supply. The 8 V local sag remains in the test set and is never used as
# a continuous operating point. Include hot shared copper at 1.8 A, then
# the entire hot branch at its peak, and retain the old 1.15 V limit.
inlet=json.loads((p/"inlet.json").read_text())
hot=inlet["hot_resistance_ohm"]
g=inlet["geometry_factor"]
series=sum(hot[k] for k in ("D101.2","Q101.2","R109.1","R110.1","U121.2"))
vmin=12-1.15-1.8*(.10+g*hot["F101.1"])-.80*(.12+.24+.05+.035+g*series)-.005
require(g>=1.65 and vmin>=10. and inlet["lowest_local_at_cut_V"]>=8.,"local headroom")
good=[r for r in common if r["permitted_sequence"]=="True"]
require(len(good)==168 and not any(float(r["card_mA"]) and float(r["charging_uF"])for r in good)
        and all(r["electrical_screen"]=="True" for r in common),"operating and overlap cases")
amps=hi(good,"U121_mA")/1000+.010
require(.8<amps<=.930,"regulator load")
fuses=read(p/"fuses.csv")
def continuous(ref):
    return lo([r for r in fuses if r["ref"]==ref],"continuous_limit_A")
main=continuous("F101")
display=continuous("F1101")
require(abs(main-.60)<1e-12 and abs(display-.75)<1e-12,"hot sustained limit")
# Invalid to use a single point interpolation near the regulator's mode
# changes. On each interval bound the increasing ripple and overhead at
# the top, and the decreasing duty term and division by VIN at the bottom.
def current_bound(lo_v,hi_v,a):
    _,pp,extra=temp_loss(hi_v,a,False)
    heat=(a*a+pp**2/12)*(.6+.6*(5+.6*a)/(lo_v-.6*a))+extra
    raw=(5.1*a+heat+.10)/lo_v+.010
    return raw,heat
running=[]
for k in range(32):
    lower=8+k/4
    upper=lower+.25
    current,heat=current_bound(lower,upper,amps)
    require(all((5.1*amps+temp_loss(v,amps,False)[0]+.1)/v+.010<=current+1e-12
                for v in (lower,.5*(lower+upper),upper)),"interval domination")
    running.append(dict(local_min_V=lower,local_max_V=upper,continuous_study=lower>=10,
                     load_incl_error_A=amps,F101_A=current,F1_A=current+.90,U121_W=heat,U121_Tj_C=60+43.4*heat,
                     F101_continuous_reserve_mA=1000*(main-current),F101_peak_reserve_mA=1000*(.8-current)))
table(p/"D101-supply.csv",running)
active=[r for r in running if r["continuous_study"]]
ipeak=hi(active,"F101_A")
require(ipeak<main<hi(running,"F101_A")<.80 and hi(running,"F1_A")<=1.8 and
        hi(running,"U121_Tj_C")<=125,"sustained fuse and junction")
# RMS is a necessary screen only. A datasheet I²t typical and this
# envelope do not qualify pulse trains, service life or fault clearing.
rms=[]
for name,limit,peak,steady in (("F101",main,.8,ipeak),("F1101",display,.9,.60)):
    for duration,period in product((.002,.15,1.4,2.),(2.,5.,10.,30.,60.)):
        duty=duration/period
        equivalent=math.sqrt(duty*peak**2+(1-duty)*steady**2)
        rms.append(dict(branch=name,pulse_s=duration,repeat_s=period,peak_A=peak,steady_A=steady,
               worst_rms_A=equivalent,continuous_limit_A=limit,RMS_only=equivalent<=limit,
               max_pulse_duty=(limit**2-steady**2)/(peak**2-steady**2)))
table(p/"D101-repetition.csv",rms)
require(all(r["RMS_only"]for r in rms if r["repeat_s"]>=30)
        and any(not r["RMS_only"]for r in rms),"repetition controls")
# Thermal sensitivities including both earlier and proposed parts. Display
# uses measured lead, not ambient, and the lead-to-junction path. The
# PowerDI5 typical JA on the DS fixture cannot be transferred to this PCB.
thermal=[]
for name,theta,start,drop,current in (
    ("D101 forward",88.,60.,.720,ipeak),("D101 duty ceiling",88.,60.,.720,main),
    ("D101 startup held",88.,60.,.720,.8),("D101 legacy drop",88.,60.,1.15,.8),
    ("D101 stagnant",150.,85.,.720,main),("D1111 continuous",10.,100.,1.15,display),
    ("D1111 peak held",10.,100.,1.15,.90)):
    heat=drop*current
    tj=start+theta*heat
    thermal.append(dict(case=name,reference="lead" if name.startswith("D1111")else "ambient",
           reference_C=start,theta_C_W=theta,V=drop,A=current,power_W=heat,Tj_C=tj,
           max_theta_C_W=(125-start)/heat,screen=tj<=125))
table(p/"D101-heat.csv",thermal)
require(all(r["screen"] for r in thermal if r["case"] not in ("D101 legacy drop","D101 stagnant"))
        and sum(not r["screen"]for r in thermal)==2,"series thermal controls")
# No credit for a guaranteed low leakage on a Schottky from typical VF.
# Evaluate differential thermal feedback separately from absolute heating.
rev=[]
for v,a,slope,theta in product((16,32,116,150),(.00008,.001,.020),(10e-6,100e-6,.001),(88.,150.)):
    absolute=60+v*a*theta
    gain=v*slope*theta
    rev.append(dict(reverse_V=v,leakage_mA=1000*a,increment_uA_K=slope*1e6,theta_C_W=theta,
            power_W=v*a,Tj_if_steady_C=absolute,feedback=gain,
            limit_increment_uA_K=1.e6/(v*theta),screen_only=absolute<=125 and gain<1))
table(p/"D101-leakage.csv",rev)
require(any(not r["screen_only"] for r in rev if r["reverse_V"]==32) and
        all(r["screen_only"] for r in rev if r["reverse_V"]<=32 and r["leakage_mA"]<=1 and
            r["increment_uA_K"]<=100),"leakage controls")
summary=dict(phases=len(phases),spice_cases=len(fresh),peak_including_error_A=hi(phases,"total_A"),
             min_peak_margin_mA=lo(phases,"reserve_mA"),earliest_PG_to_full_margin_ms=lo(restart,"reserve_ms"),
             latest_reset_budget_ms=hi(restart,"ESP_reset_release_budget_ms"),
             guard_V=.720,guard_margin_mV=30,main_hot_limit_A=main,display_hot_limit_A=display,
             sustained_F101_A=ipeak,min_sustained_headroom_mA=1000*(main-ipeak),
             hot_local_min_V=vmin,active_slots=len(active),max_U121_C=hi(running,"U121_Tj_C"),
             hold="Verify the actual VF, leakage, SR, time curves, repetitive and fault energy and thermal paths. RMS and single-pulse screens do not clear the fuses.")
output(p/"D101.json",summary)
print("D101",summary)
