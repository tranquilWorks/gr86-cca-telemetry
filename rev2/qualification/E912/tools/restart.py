"""Independent release and restart bounds. External time budgets are measurable conditions."""
from itertools import product
from math import log, hypot
import sys
import json
from pathlib import Path

from results import HOME,require,fitted,table,read,output
from supervisor import NETS
p,n=fitted()
out=HOME/"checks/power"
for ref,mpn in {"U154":"MAX811MEUS+T","U152":"TPS22953DQCR","U153":"TPS22953DQCR",
        "U151":"LM63625DQPWPRQ1","C161":"GCM188R71H104KA57D","C162":"PXTE010M477E040STU",
        "R159":"CRCW06031K00FKEA","Q153":"DMN2056U-7","R166":"CRCW06032K20FKEA",
        "R167":"CRCW06034K70FKEA","R164":"CRCW06036K80FKEA","Q152":"DMG2302UKQ-7",
        "C168":"CL10B225KP8NNNC","R162":"RNCF0603TKY4K99","R163":"PTFR0603Q1K00N9"}.items():
    require(p[ref]["MPN"]==mpn,ref)
require("C165" not in p and n["U154"]==NETS and n["U153"]["7"]=="GND","distinct PG")
paths=[]
w=Path(sys.argv[1])
board=json.loads((w/"geometry.json").read_text())
for net,links in ((NETS["3"],"U152.7 U154.3"),(NETS["2"],"U154.2 R159.1"),
      ("3V3_ENABLE","R159.2 R166.1 Q153.1"),("3V3_BUCK_ENABLE","R166.2 R167.1 U151.11")):
    actual={r+"."+k for r,a in n.items() for k,b in a.items() if b==net}
    require(actual==set(links.split()),(net,actual))
    ts=[r for r in board["t"] if r["n"]==net]
    vs=[v for v in board["v"] if v["n"]==net]
    dist=lambda r:hypot(*(a-b for a,b in zip(r["a"],r["b"])))
    require(ts and min(r["w"] for r in ts)>=.15,net)
    length=sum(map(dist,ts))+1.6*len(vs)
    # 0.3 pF/mm and 2 pF per barrel are challenges, not a field extraction.
    paths.append(dict(net=net,terminals=links,tracks=len(ts),vias=len(vs),length_mm=length,
                 screen_pF=.3*length+2*len(vs)))
table(out/"enable-traces.csv",paths)
require(n["C161"]=={"1":"3V3_ISO_IN","2":"GND"} and n["U152"]["3"]=="3V3_ISO_IN" and
        n["R164"]["1"]=="3V3_VIN" and n["Q153"]["3"]==n["Q152"]["1"]==n["R164"]["2"],"bias")
# PG: internal pull-up (10...30 k) to same VBIAS. Maximum MR loading
# includes wiring, pin and measurement capacitance. Actual PG VOL, leakage,
# blanking and deglitch limits are first-article tests (TI quotes typical times).
mr=[]
for supply,r,vlow,leak,pf in product((4.501,4.55,4.65,5.10),(1e4,3e4),(.05,.4),(1,11,50),(50,100,300)):
    final=supply-leak*1e-6*r
    high_head=final-2.30
    rise=-log(high_head/(final-vlow))*r*pf*1e-6 if high_head>0 else None
    # 250 uA is intentionally NOT assumed sufficient. Require direct observation.
    sink=(supply-vlow)*1000/r+leak*.001
    regular=leak<=11 and pf<=100
    mr.append(dict(supply_V=supply,pull_ohm=r,VOL_V=vlow,leak_uA=leak,pF=pf,rise_us=rise,
        DC_sink_mA=sink,margin_high_V=high_head,margin_low_V=.8-vlow,normal=regular,
        passes=rise is not None and rise<=6 and vlow<.80 and sink<=.53))
table(out/"MR.csv",mr)
require(paths[0]["screen_pF"]<50 and all(r["passes"] for r in mr if r["normal"]) and
        any(not r["passes"] for r in mr),"MR loading or stress control")
# For VCC above 4.50 V MAX811M VOH >= VCC-1.50 V at 800 uA. VOL <=0.30 V at
# 50 uA above 1 V. Include U151 leakage (-100..300 nA) plus gate and
# contamination (+/-1 uA). Run a separate open-output case below 1 V.
cases=[]
# Keep the T-grade screens with the corresponding earlier dividers.
for nom,signs in product((330000,22000,10000,4990,5110,2200),product((-1,1),repeat=7)):
    a,b,c,d,e,f,h=signs
    rs=1000*(1+.033*a)
    drift=.0025 if nom==4990 else .0092 if nom==5110 else .033
    rt=nom*(1+drift*b)
    rb=(4700 if nom==2200 else nom)*(1+drift*c)
    supply=(4.501 if nom==2200 else 4.65) if d<0 else 5.10
    load=e*1e-6
    en_leak=-100e-9 if f<0 else 300e-9
    ground=h*.050
    def solve(voltage):
        g=1/rs+1/(rt+rb)
        q=(voltage/rs-load-en_leak*rb/(rt+rb))/g
        return q+ground,(q-rt*en_leak)*rb/(rt+rb),(voltage-q)/rs
    qhi,enhi,source=solve(supply-1.5 if nom==2200 else .8*supply)
    qmax,enmax,peak=solve(supply)
    qlo,enlo,sink=solve(.3)
    # Use positive 1 uA at gate AND positive 1 uA at the high-Z output.
    stray=2e-6
    en0=rb*(stray-en_leak)
    q0=rt*stray+en0+ground
    # Slow release in the absence of a driver. Include residual gate charge
    # plus board capacitance at 3 nF, above 2x the 4.3 nC / 4.5 V typical.
    discharge=(rt+rb)*.003*log((5.15-q0)/(.4-q0)) if q0<.4 else None
    passes=(q0<.20 and en0<.1 and qlo<.4 and enlo<.9 and enhi>1.65 and qhi>2.5
            and qmax<8 and max(peak,source)<(800e-6 if nom==2200 else 500e-6) and abs(sink)<50e-6
            and discharge is not None and discharge<500 and rs+rt+rb<=1e5)
    cases.append(dict(grade="M" if nom==2200 else "T",nominal_ohm=nom,R159=rs,R166=rt,R167=rb,supply_V=supply,leak_uA=load*1e6,
        EN_leak_nA=en_leak*1e9,remote_ground_error_V=ground,gate_high_V=qhi,EN_high_V=enhi,gate_max_V=qmax,
        EN_max_V=enmax,gate_low_V=qlo,EN_low_V=enlo,gate_floating_V=q0,EN_floating_V=en0,
        to_400mV_us=discharge,source_uA=peak*1e6,low_abs_uA=abs(sink)*1e6,
        initial_mA=1000*supply/rs,R159_peak_mW=1000*supply*supply/rs,passes=passes))
table(out/"enable.csv",cases)
live=[r for r in cases if r["nominal_ohm"]==2200]
require(len(live)==128 and all(r["passes"] for r in live) and max(r["initial_mA"] for r in live)<6
        and any(r["EN_floating_V"]>.65 for r in cases if r["nominal_ohm"]==330000),"enable path")
# Cold start. 150 ms at F1 to +5V in limits, including both protection dwell
# and conversion, is a test allocation. Earlier partial charge can only
# shorten the RC time to the rising EN threshold during monotone startup.
def extrema(name,col,tag,selector):
    return selector(float(r[col]) for r in read(out/name) if r[tag[0]]==tag[1])
def bounds(chip):
    return (extrema("switch.csv","min_rise_V",("pin",chip),min),
            extrema("switch.csv","max_rise_V",("pin",chip),max))
def slopes():
    return [extrema("charge.csv","us_per_V",("chip","U152"),op) for op in (min,max)]
sns=bounds("U152.SNS")
timing=[]
for rt,rb,cf,trip,v in product((4977.525,5002.475),(997.5,1002.5),(.20,1.56),(.65,.75),(4.65,5.10)):
    vfinal=(v-rt*100e-9)*rb/(rt+rb)
    rc=2.2*cf*.001*rt*rb/(rt+rb)
    wait=-rc*log(1-trip/vfinal)
    for ramp,s,rst,post in product(slopes(),sns,(140.,560.),(180.,420.)):
        # Include upper bounds for switch delay, PG blanking, the MR ramp,
        # delayed output, divider and gate, then U151 startup.
        release=wait+10.+s*ramp*.001+1.+.006+rst+.5
        ready=150+release+2.2+post+2
        timing.append(dict(R162=rt,R163=rb,C168_uF=cf*2.2,EN_trip_V=trip,supply_V=v,Vfinal=vfinal,
            wait_ms=wait,SNS_V=s,us_per_V=ramp,timeout_ms=rst,extra_ramp_ms=(4.55-s)*ramp*.001,
            reserve_ms=rst-(4.55-s)*ramp*.001,release_ms=release,U202_ms=post,ESP_reset_release_budget_ms=ready,
            CAN_remaining_ms=2000-ready,oil_remaining_ms=3000-ready,
            SD_after_650ms_guards_ms=5000-ready-650,BLE_remaining_ms=5000-ready))
table(out/"restart.csv",timing)
require(len(timing)==512 and min(r["reserve_ms"] for r in timing)>100 and
        min(r["CAN_remaining_ms"] for r in timing)>600,"first boot allocation")
