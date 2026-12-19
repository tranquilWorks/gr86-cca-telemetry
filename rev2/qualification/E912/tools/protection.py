"""LTC4367 / TPS26600 threshold, loss and restart challenges. Keep waveform limits separate."""
import math
import sys
from itertools import product
from collections import Counter
from decimal import Decimal
from results import HOME,BASE,fitted,require,table,output
from selection import PROTECTED
sys.path.insert(0,str(BASE/"bench/first-article"))
from input_path import d101_ok, illustrative_return

parts,pins=fitted()
out=HOME/"checks/protection"
for ref in ("U101","U1103","F1","F101","F1101","R110"):
    require(PROTECTED[ref]==parts[ref]["MPN"],ref)
for ref,tag in {"R101":"12.1k","R102":"2M","R103":"105k","R104":"14.7k","R114":"620k","R115":"20M",
        "R116":"20M","R112":"510k","R113":"510k","R105":"510k","R1124":"510k","R1128":"510k","R1130":"510k",
        "R1120":"12.1k","R1121":"590k","R1122":"16.9k","R1123":"16.9k","R1131":"360R","R1101":"137k",
        "R1102":"16.9k","R1103":"10k","R1104":"12k","R1105":"402k","R1106":"10k","R1107":"10k",
        "C1101":"470n","C102":"6.8n","C1112":"10n","R107":"5.1k","R1126":"5.1k"}.items():
    require(parts[ref]["Value"].split()[0]==tag,ref)
for ref,pair in {"R102":("REV_BLOCKED_12V","INPUT_UV"),"R103":("INPUT_UV","GND"),
       "R115":("INPUT_GATE_DRIVE","Net-(R115-Pad2)"),"R116":("Net-(R115-Pad2)","INPUT_UV"),
       "R104":("INPUT_OV","GND"),"R114":("REV_BLOCKED_12V","INPUT_OV"),
       "R1121":("DISPLAY_RECTIFIED","DISPLAY_CTRL_UV"),"R1122":("DISPLAY_CTRL_UV","DISPLAY_CTRL_OV"),
       "R1123":("DISPLAY_CTRL_OV","DISPLAY_DIV_RTN"),"R1131":("DISPLAY_DIV_RTN","GND"),
       "R1101":("DISPLAY_LIMITED","DISPLAY_UV"),"R1102":("DISPLAY_UV","DISPLAY_OV"),
       "R1103":("DISPLAY_OV","DISPLAY_EFUSE_RTN"),"F101":("RAW_12V","FUSED_12V"),
       "F1101":("RAW_12V","DISPLAY_FUSED_RAW"),"D103":("PROTECTED_12V","GND"),
       "D1101":("DISPLAY_LIMITED","GND")}.items():
    require(pins[ref]==dict(zip(("1","2"),pair)),ref)


def extremes(rows,name,case):
    for signal in rows[0]:
        a=[r[signal] for r in rows]
        yield dict(device=name,case=case,quantity=signal,minimum=min(a),maximum=max(a),corners=len(a))


def ladder(top,mid,lower,current,limits):
    # kOhm, mA. Both input bias currents flow in the common upper resistance.
    for a,b,c,d,l,m in product((-1,1),repeat=6):
        x=top[0]*(1+top[1]*a)
        y=mid[0]*(1+mid[1]*b)
        t=lower[0]*(1+lower[1]*c)+lower[2]*(1+lower[3]*d)
        def u(v):
            return v*(1+x/(y+t))+current*x*(l+m*t/(y+t))
        def o(v):
            return v*(x+y+t)/t+current*(l*x+m*(y+x))
        yield dict(uv_up_low=u(limits[0]),uv_up_high=u(limits[1]),uv_down_low=u(limits[2]),uv_down_high=u(limits[3]),
                   ov_up_low=o(limits[4]),ov_up_high=o(limits[5]),ov_down_low=o(limits[6]),ov_down_high=o(limits[7]))


def display(extra=0,control=False):
    values=((590,.0092),(24.3,.0052),(14.7,.0092,3.01,.0092)) if control else (
        (590,.0080),(16.9,.0092),(16.9,.0092,.360,.0052))
    ltc=list(ladder(*values,1e-5+extra,
                    (.5125,.5395,.4925,.5075,.4925,.5075,.4605,.4875)))
    efuse=list(ladder((137,.0052),(16.9,.0092),(10,.0052,0,0),1e-4+extra,
                      (1.175,1.225,1.08,1.125,1.17,1.225,1.085,1.125)))
    return ltc,efuse


def main(top,bottom,et,eb,ef,extra=0.):
    # Worst-case endpoints. Keep resistor and comparator signs tied within a cycle.
    for a,b,c,d,g,h,i,j,k in product((-1,1),repeat=9):
        x=top*(1+a*et)
        y=bottom*(1+b*eb)
        f=20000*(2+(c+d)*ef)
        q=x/f
        uv=.500+.0075*g
        hys=.026+.006*h
        bias=i*(.000010+extra)
        boost=10.15+2.95*j
        gate_loss=(k+1)*.096
        def level(v,gate):
            return v*(1+x/y+q)+x*bias-gate*q
        # Off: gate at 0 or partially retained. Running: VG = Vrect - I*RQ + boost.
        cold,partial=level(uv+hys,0),level(uv+hys,5)
        threshold=level(uv,boost-gate_loss)/(1+q)
        start=cold+.75+.02*.10+.01*.12
        run=threshold+1.15+1.8*.10+.8*.12
        yield dict(cold_rectified_V=cold,partial_rectified_V=partial,fall_rectified_V=threshold,
                   cold_F1_V=start,partial_F1_V=start+partial-cold,loaded_F1_V=run,
                   cold_to_loaded_V=start-run,partial_to_loaded_V=start+partial-cold-run,
                   local_at_trip_V=threshold-.8*.30,gate_injection_uA=(16+13.1-.4925)/f*1000,
                   reserve_12V_mV=(12-start)*1000,extra_screen_load_margin_mV=(12-start-.99*.10)*1000)


def lo(rows,key):
    return min(r[key] for r in rows)


def hi(rows,key):
    return max(r[key] for r in rows)


report=[]
for name,args in (("proposed",(3300,169,.0092,.0092,.045)),("E912",(2000,105,.0052,.0092,.045)),
                  ("E912+50nA",(2000,105,.0052,.0092,.045,.00005)),("E912+200nA",(2000,105,.0052,.0092,.045,.0002))):
    pts=list(main(*args))
    report+=list(extremes(pts,"U101",name))
    if name=="proposed":
        require(hi(pts,"cold_F1_V")>12 and lo(pts,"local_at_trip_V")<8,"divider regression")
    elif name=="E912+200nA":
        require(hi(pts,"cold_F1_V")>12,"contamination control")
    else:
        require(hi(pts,"cold_F1_V")<12 and lo(pts,"local_at_trip_V")>8 and lo(pts,"partial_to_loaded_V")>0
                and lo(pts,"extra_screen_load_margin_mV")>0 and hi(pts,"gate_injection_uA")<1,"pickup")
        if name=="E912":nominal=pts
        else:guard=pts

window=[]
for extra in (0,.000050):
    screen,efuse=display(extra)
    previous,_=display(extra,True)
    report+=list(extremes(previous,"U1103 offered",f"PCB +{extra*1e6:.0f}nA"))
    for device,rows in zip(("U1103","U1101"),(screen,efuse)):
        report+=list(extremes(rows,device,f"PCB +{extra*1e6:.0f}nA"))
    for amps,ron,offset in product((.01,.90,1.),(.10,.24),(-.05,0,.05)):
        # eFuse RTN offset bounded relative to GND. A positive offset raises absolute trips.
        drop=amps*ron
        uv=lo(screen,"uv_up_low")-hi(efuse,"uv_up_high")-drop-offset
        ov=lo(efuse,"ov_up_low")+drop+offset-hi(screen,"ov_up_high")
        restart=max(hi(screen,"uv_up_high"),hi(efuse,"uv_up_high")+drop+offset,7+amps*(ron+.25+.20))
        maintain=max(hi(screen,"uv_down_high"),hi(efuse,"uv_down_high")+drop+offset,7+amps*(ron+.25+.20))
        uv_fall=lo(screen,"uv_down_low")-hi(efuse,"uv_down_high")-drop-offset
        prev=lo(previous,"uv_up_low")-hi(efuse,"uv_up_high")-drop-offset
        remote=lo(screen,"uv_down_low")-amps*(ron+.25+.20)
        old_remote=lo(previous,"uv_down_low")-amps*(ron+.25+.20)
        require(min(uv,uv_fall,ov,remote-7)>0 and restart+1.15+1.8*.10+amps*.12<12 and
                min(lo(screen,"ov_down_low"),lo(efuse,"ov_down_low")+offset+drop)>16,"display window")
        window.append(dict(PCB_nA=extra*1e6,display_A=amps,Q_ohm=ron,efuse_offset_V=offset,
            offered_UV_V=prev,offered_loom_V=old_remote,UV_sequence_V=uv,UV_down_V=uv_fall,
            min_loom_at_cut_V=remote,OV_sequence_V=ov,starting_post_diode_V=restart,loaded_post_diode_V=maintain,
            F1_start_V=restart+1.15+1.8*.10+amps*.12,F1_maintain_V=maintain+1.15+1.8*.10+amps*.12))
table(out/"display-order.csv",window)
require(lo(window,"offered_UV_V")<0<hi(window,"offered_UV_V") and lo(window,"offered_loom_V")<7,"display control")
ov=[]
for a,b,c,l,n in product((-1,1),repeat=5):
    x=620*(1+a*.045)
    y=14.7*(1+b*.0092)
    z=.500+c*.0075
    alpha=1+x/y
    ov.append(dict(rising_V=z*alpha+x*l*.00006,falling_V=(z-.026-.006*n)*alpha+x*l*.00006))
require(lo(ov,"rising_V")>hi(screen,"ov_up_high") and lo(ov,"falling_V")>16 and hi(ov,"rising_V")<24,"main OV")
report+=list(extremes(ov,"U101","OV +50nA"))
keys=[]
for a,b,c,d in product((-1,1),repeat=4):
    t=510*(2+.033*(a+b))
    bot=510*(1+.033*c)
    keys.append(dict(logic_high_at_6_V=(6-d*.000015*t)/(1+t/bot),logic_low_at_1_V=(1-d*.000015*t)/(1+t/bot),
        control_bias_at_trip_V=lo(guard,"fall_rectified_V")-.090*12.1*1.033))
require(lo(keys,"logic_high_at_6_V")>1.2 and hi(keys,"logic_low_at_1_V")<.4 and
        lo(keys,"control_bias_at_trip_V")>2.5,"key")
report+=list(extremes(keys,"U101 U1103","ignition"))
table(out/"bounds.csv",report)

# Actual upstream volts throughout the ramp decide whether D101 may drop 1.15 V.
def replay(cold,run,target,rise,repeat,delay):
    valid=screen=0
    gate=None
    starts=stops=0
    t=0
    waveform=[(14,650),(6,100)]
    if repeat:waveform.extend([(14,80),(7,120),(14,700),(6,100)])
    waveform.extend([(target,rise),(target,1200)])
    old=14
    frame=hi(window,"F1_start_V")
    for goal,span in waveform:
        for k in range(1,span+1):
            t+=1
            v=old+(goal-old)*k/span
            if v<(run if gate is not None else cold):
                stops+=int(gate is not None)
                valid=0
                gate=None
            elif gate is None:
                valid+=1
                if valid>=delay:
                    gate=t
                    starts+=1
            screen=screen+1 if gate is not None and v>=frame else 0
        old=goal
    return dict(return_V=target,rise_ms=rise,repeated=repeat,delay_ms=delay,starts=starts,stops=stops,
        main_ms_from_ramp_end="" if gate is None else gate-t+1200,qualified=screen>=500,
        rise_reserve_V=target-cold,loaded_reserve_V=target-run)


ramps=[]
edges=[]
for temp,target,rise,repeat in product((-20,25,60,85),(12,12.5,14),(1,100,1000),(False,True)):
    # Full drift + 50nA at the entire temperature range. No corner relief at room temperature.
    for start,delay in product((.75,1.15),(22,32,45)):
        cold=hi(guard,"cold_F1_V")+start-.75
        run=hi(guard,"loaded_F1_V")
        case=replay(cold,run,target,rise,repeat,delay)
        case.update(temp_C=temp,start_drop_V=start,loaded_drop_V=1.15)
        ramps.append(case)
        require(case["qualified"]==(start==.75 or target>=12.5),"restart classification")
        for transition in ("sense","after_gate"):
            previous=False
            first=None
            for t,v,on,sense,drop in illustrative_return(case,transition,3):
                if (v>=12 or on) and not d101_ok(v,drop,previous,sense) and first is None:
                    first=(t,float(v),"gate_to_sense" if on else "before_gate")
                previous=on
            ok=case["qualified"] and first is None
            if start==.75 and transition=="sense":require(ok,case)
            edges.append(dict(**case,transition=transition,first_bad_ms="" if first is None else first[0],
                first_bad_F1_V="" if first is None else first[1],phase="" if first is None else first[2],
                classification="WITHIN_MODEL" if ok else "NO_START" if not case["qualified"] else "DIODE_LIMIT"))
require(len(ramps)==432 and sum(not r["qualified"] for r in ramps)==72,"profile coverage")
require(any(r["classification"]=="DIODE_LIMIT" for r in edges if r["start_drop_V"]==.75),"early load control")
table(out/"ramps.csv",ramps)
table(out/"edges.csv",edges)
print("pickup",hi(nominal,"cold_F1_V"),"loaded",hi(nominal,"loaded_F1_V"),"local",lo(nominal,"local_at_trip_V"),
      "extra leakage",hi(guard,"cold_F1_V"),"cycles",Counter(r["classification"] for r in edges))
