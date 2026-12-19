"""Rating limits and deliberately unfavorable pulse envelopes. Never classify a surge by joules alone."""
from itertools import product
import math
from results import fitted,table,output,require,read,HOME
parts,pins=fitted()
out=HOME/"checks/protection"
for ref,mpn in {"F101":"0885001.DR","F1101":"08851.25DR","D101":"SDT15150VP5-13D","D1111":"S5JHE3_A/H",
        "D103":"SMCJ24A","D1101":"SMCJ24CA","D105":"SMCJ110A-E3/57T","D1115":"SMCJ110A-E3/57T",
        "D102":"SMAJ30A-E3/61","D1112":"SMAJ30A-E3/61","Q101":"STD25NF20","Q1103":"STD25NF20",
        "U1101":"TPS26600PWPR","U123":"TPS3701DDCR","R114":"KTR03EZPF6203","R1121":"RT1206BRC07590KL",
        "R1122":"RT0603BRD0716K9L","R1123":"RT0603BRD0716K9L","R1131":"PTFR0603B360RN9",
        "C102":"C1608C0G2A682J080AC","C1112":"CGA3E2X7R2A103KT0Y0N"}.items():
    require(parts[ref]["MPN"]==mpn,ref)
for ref,net in [("D103","PROTECTED_12V"),("D105","REV_BLOCKED_12V"),("D1101","DISPLAY_LIMITED"),
        ("D1115","DISPLAY_RECTIFIED"),("D102","PROTECT_CTRL_VIN"),("D1112","DISPLAY_CTRL_VIN")]:
    require(pins[ref]=={"1":net,"2":"GND"},ref)
for path,diode,fuse in (("REV_BLOCKED_12V","D101","F101"),("DISPLAY_RECTIFIED","D1111","F1101")):
    require(pins[diode]=={"1":path,"2":pins[fuse]["2"]} and pins[fuse]["1"]=="RAW_12V",diode)

# Compare working ratings and input current, using a pessimistic 177 V upstream plateau.
# A plateau is a diagnostic stimulus. It is not an admissible steady supply.
upper=[]
for name,top,mid,low,eps,ey,el,volts,watts in (
    ("offered R114",576,0,14.7,.0092,0,.0092,75,.1),
    ("E912 R114",620,0,14.7,.045,0,.0092,350,.1),
    ("offered R1121",590,24.3,17.71,.0092,.0052,.0092,150,.125),
    ("E912 R1121",590,16.9,17.26,.008,.0092,.0092,200,.25)):
    for v in (16,24,36,60,100,122,135,177,182,200):
        data=[]
        for u,m,n,i,j in product((-1,1),repeat=5):
            rt,rm,rl=top*(1+eps*u),mid*(1+ey*m),low*(1+el*n)
            bias=60e-6
            # Both comparator inputs. For U101, UV has its own divider.
            uv=i*bias if mid else 0.
            ov=j*bias
            vo=(v-uv*rt-ov*(rt+rm))*rl/(rt+rm+rl)
            current=vo/rl+ov+uv
            drop=current*rt
            data.append((vo,drop,drop*current,min(volts,math.sqrt(watts*rt*1000))-drop))
        electrode,drop,power,margin=zip(*data)
        upper.append(dict(option=name,Vrect_V=v,max_OV_pin_V=max(electrode),min_OV_pin_reserve_mV=(5-max(electrode))*1000,
                 max_top_drop_V=max(drop),max_top_mW=max(power),min_margin_V=min(margin),
                 max_controller_feed_mA=max(0,v-33.3)/(12.1*.967),
                 max_clamped_feed_mW=max(0,v-33.3)**2/(12.1*.967),
                 local_controller_ceiling_V=min(v,48.4),FET_margin_V=200-v,
                 rating_screen=min(margin)>0 and max(electrode)<5 and max(power)<watts*1000 and v<200))
table(out/"voltage-stress.csv",upper)
p177=[r for r in upper if r["Vrect_V"]==177]
require(all(r["rating_screen"]==r["option"].startswith("E912") for r in p177),p177)

# Bound the two independent clamp branches. Use low breakdown to maximize current,
# high clamping voltage to bound power when inside rated current. Include stored wire energy.
# Ratings are single-pulse 10/1000 at specified initial T. No square-pulse equivalence is assumed.
stress=[]
for name,branch,lower,opening,pk,tvs in (("main","F101",.8,.80,.80,"D103"),("display","F1101",.90,1.25,1.25,"D1101")):
    for source,z,us,uH,stuck in product((24,36,60,101,177),(.25,1.,4.),(2,8,20,1000,100000,400000),(1,10),(0,1)):
        # While conducting, a step at the rectifier is bounded with no inductive relief.
        # After a successful cutoff D105/D1115 see the residual source independently.
        on=us if stuck else min(us,20)
        after=us-on
        i=max(0,(source-26.7)/z)
        raw=max(0,(source-122)/z) if after else 0.
        fuse=(i+lower)**2*on*1e-6+raw**2*after*1e-6
        loop=.5*uH*1e-6*(i+lower)**2
        load_e=38.9*i*on*1e-6+loop
        raw_e=177*raw*after*1e-6+loop
        # IFSM is nonrepetitive and waveform specific. A screen below
        # this value cannot establish pulse capability at another width.
        series,limit=("D101",250.) if branch=="F101" else ("D1111",100.)
        diode_peak=max(i+lower,raw)
        flags=[]
        if diode_peak>=limit:flags.append("series rectifier peak above IFSM screen")
        if i>38.6:flags.append("protected TVS beyond Ipp")
        if raw>8.5:flags.append("raw TVS beyond Ipp")
        if fuse>=opening:flags.append("at or above nominal fuse integral")
        if i>0:flags.append("limited rail and SOA unproved")
        if source>36 and name=="main":flags.append("U123 voltage waveform required")
        if on>=1000 or raw:flags.append("pulse duration and source required")
        stress.append(dict(branch=name,fuse=branch,series=series,series_peak_A=diode_peak,
            IFSM_8p3ms_A=limit,IFSM_headroom_A=limit-diode_peak,TVS=tvs,source_V=source,Z_ohm=z,cable_uH=uH,source_us=us,
            stuck=stuck,applied_us=on,peak_bound_A=i,linear_screen_W=38.9*i,
            rectangular_J=load_e,wire_J=loop,raw_bound_A=raw,raw_screen_J=raw_e,
            prospective_A2s=fuse,nominal_fuse_ratio=fuse/opening,
            risk=" | ".join(flags) or "confirm actual waveform"))
table(out/"pulse.csv",stress)
require(all(any(r["TVS"]==name and r["peak_bound_A"]>38.6 and r["nominal_fuse_ratio"]>1 for r in stress)
        for name in ("D103","D1101")),"fuse and pulse controls")

# The ordinary negative input uses the series diode; a forced negative protected node
# is a different fault. SMCJ24CA cannot forward clamp that node near ground.
reverse=[]
for diode,device,series in (("D103","SMCJ24A","D101"),("D1101","SMCJ24CA","D1111")):
    # Keep every original reverse case. A deeper pulse and a rapid
    # polarity reversal after a surge stress the new blocking rating.
    vrrm = 150 if series=="D101" else 600
    for v,held in product((-16,-40,-100,-150,-200),(16,38.9,122,177)):
        applied=held-v
        reverse.append(dict(series=series,branch_clamp=diode,part=device,F1_V=v,
            retained_rail_V=held,series_part=parts[series]["MPN"],VRRM_V=vrrm,stress_V=applied,
            prior_reserve_V=600-applied,series_reserve_V=vrrm-applied,within_rating=applied<=vrrm,
            original_cases=held==16 and v>=-100,
            forced_local_fault="forward path, no logic-level guarantee" if diode=="D103" else
                             "bidirectional avalanche, no small negative clamp",
            status="HOLD reverse leakage, ground and all signal backfeeds"))
table(out/"reverse.csv",reverse)
base=[r for r in reverse if r["original_cases"]]
require(len(base)==6 and min(r["series_reserve_V"]for r in base)==34 and
        all(r["stress_V"]<.80*r["VRRM_V"]for r in base),"series reverse margin")
require(any(r["series_reserve_V"]<0 and r["F1_V"]==-100 for r in reverse),"load dump followed by reverse")
require(all(any(r["series"]==d and r["IFSM_headroom_A"]<0 for r in stress)for d in ("D101","D1111")),"forward controls")
# Rough gate charge and turnoff. Fault sink data are for 2.2 nF at defined bias.
slew=[]
for device,cgate,cout,initial in (("Q101-offer",4.7,40.2,0.),("Q101-intermediate",10,40.2,0.),("Q101",6.8,24.6,0.),("Q1103",10,1.1,0.)):
    ratios=(6.3/6.8,1.,7.3/6.8) if device=="Q101" else (.35,.60,.80,1.,1.30,1.56)
    for input_V,cf,bank,pull in product((10,12,16,24),ratios,(.35,1.,1.56),(20,35,60)):
        cap=cgate*cf
        q=39+cap*(input_V+13.1)
        current=bank*cout*pull/cap/1000
        time=input_V*cap/pull
        sink=2+q/30
        energy=.5*bank*cout*input_V**2*1e-3
        slew.append(dict(device=device,Vrect_V=input_V,effective_nF=cap,protected_uF=bank*cout,drive_uA=pull,
            total_nC=q,ideal_ms=time,charge_budget_ms=q/pull,cap_only_A=current,
            linear_loss_mJ=energy,peak_linear_W=current*input_V,turnoff_sensitivity_us=sink,
            R_slew_tau_us=5.1*1.033*cap,R_slew_discharge_mA=(input_V+13.1)/(5.1*.967),
            cap_only_within_peak=current<(.9 if device=="Q1103" else .8)))
table(out/"slew.csv",slew)
require(any(not r["cap_only_within_peak"] for r in slew if r["device"]=="Q101-offer"),"gate depletion stress")
require(all(r["cap_only_within_peak"] for r in slew if r["device"]=="Q101"),"gate capacity")
# TI TPS26600, current limiting with thermal latch. Output ramp and charging headroom
# include 120 uF local+cable trial, 470 and 1000 uF adverse loads. Downstream values unknown.
display=[]
for volts,frac,gain,pull,cap,load in product((7,12,16),(.20,.50,.80,1.,1.56),(23.75,25.5),(4.,5.5),
                                            (120.,470.,1000.),(.25,.50,.75,.90)):
    slope=gain*pull/(.47*frac)
    charging=(cap+.156)*slope*1e-6
    ifull=load+charging
    display.append(dict(volts=volts,dvdt_fraction=frac,gain=gain,pull_uA=pull,remote_uF=cap,load_A=load,
        ideal_ramp_ms=1000*volts/slope,charge_A=charging,branch_A=ifull,pass_W=.25*ifull**2,
        ilim_low_A=.95/1.0052,ilim_high_A=1.05/.9948,headroom_A=.90-ifull,
        load_limit_A=.90-charging,allowed_uF=(.90-load)*1e6/slope-.156,
        electrical_screen=ifull<=.9 and ifull<.95/1.0052))
table(out/"display-ramp.csv",display)
require(any(not r["electrical_screen"] for r in display) and any(r["electrical_screen"] for r in display),"display controls")
fuse=[]
for name,rating,r,i2t,trial in (("F101",1,.078,.8,.80),("F1101",1.25,.063,1.25,.90)):
    for mult in (1.,.97,.94,.90,.80):
        hot=.75*rating*mult
        fuse.append(dict(ref=name,named_A=rating,typ_cold_ohm=r,nominal_I2t_A2s=i2t,hot_factor=mult,
                         continuous_limit_A=hot,test_peak_A=trial,continuous_peak_same=trial<=hot,
                         cold_loss_at_peak_mW=1000*r*trial**2,hot_loss_at_peak_mW=1000*.12*trial**2))
table(out/"fuses.csv",fuse)
print("Protection",len(stress),"fault cases and",len(display),"display ramps. 177 V resistor screens",
      [(r["option"],round(r["min_margin_V"],3),round(r["max_OV_pin_V"],4)) for r in p177])
