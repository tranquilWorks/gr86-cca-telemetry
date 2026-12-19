"""Installed forward paths and regulator protection budgets on the E9.12 board.

Positive supply copper only. Ground, contact and common impedances have
explicit qualification gates. This does not discharge the surge, harness,
fuse-life, thermal or dynamic waveform holds.
"""
import json
from itertools import product
from pathlib import Path
import sys
from extract import rails,load
from results import HOME,read,table,output,require,fitted

out=HOME/"checks/protection"
geo,pcb=load(Path(sys.argv[1]).resolve())
parts,pins=fitted()
for r,m in dict(R109="CRCW12060000Z0EA",R110="WSL2512R0330FEA18",Q101="STD25NF20",Q1103="STD25NF20",
                U1101="TPS26600PWPR",F1="0430451202",D101="SDT15150VP5-13D",D1111="S5JHE3_A/H").items():
    require(parts[r]["MPN"]==m,(r,m))
loops={
"RAW_12V":("F1.3",{"F101.1":.8,"F1101.1":.9}),
"FUSED_12V":("F101.2",{"D101.2":.8}),
"REV_BLOCKED_12V":("D101.1",{"Q101.2":.8}),
"PROTECTED_12V":("Q101.3",{"R109.1":.8,"R111.1":0.,"U101.7":0.,"D103.1":0.,"C103.1":0.}),
"BUCK_FEED":("R109.2",{"R110.1":.8}),
"5V_VIN":("R110.2",{"U121.2":.8}),
"DISPLAY_FUSED_RAW":("F1101.2",{"D1111.2":.9}),
"DISPLAY_RECTIFIED":("D1111.1",{"Q1103.2":.9}),
"DISPLAY_LIMITED":("Q1103.3",{"U1101.1":.9,"D1101.1":0.,"U1103.7":0.}),
"DISPLAY_VIN_PROTECTED":("U1101.15",{"J705.1":.9}),
"3V3_VCC_INTERNAL":("U151.5",{"C153.1":.1,"U151.4":0.,"U151.7":0.}),
"+3V3":("R153.2",{"U202.5":.001,"U202.6":0.,"R154.1":.00346,"C205.1":0.,"R204.1":.00001})}

# The pin-one VCC decoupler, R204 and R154 takeoffs are on copper
# verified at real land locations. Preserve all 25 original path checks in
# distribution.py. Test additional branches here with explicit shared drop.
for n,(src,q) in loops.items():
    for name in (src,*q):
        ref,pad=name.split(".")
        require(pins[ref][pad]==n,name)
rails.LOADS=loops
base={}
paths=[]
for temp,worst in ((25,False),(100,True),(125,True)):
    case,segments=rails.solve(geo,temp,worst)
    for net,src,dst,amp,r,mv,mw in case:
        if temp==125:
            base[dst]=r*.001
        paths.append(dict(temp_C=temp,minimum_foil=worst,net=net,src=src,dst=dst,A=amp,
                          mOhm=r,drop_with_shared_mV=mv,copper_loss_mW_by_net=mw))
table(out/"inlet.csv",paths)
require(len(base)==sum(len(q)for src,q in loops.values()) and
    base["F101.1"]<.010 and base["U1101.1"]<.112 and base["U202.5"]<.030,"path extraction")
# Upper resistance factor relative to rails' 125 C 90% width, 60/30 um
# foil, 20 um wall. Independently challenge 80% width, 60/25 um, 15 um
# wall at 110% height and 90% effective diameter. This keeps the same
# path and never takes credit for an alternative parallel conductor.
stress=max(.9/.8*30/25,20/15*1.1/.90)
require(stress<1.65,"geometry factor")
guard=1.65
def cuts(part,metric,case):
    row,=[r for r in read(out/"bounds.csv")
           if r["device"]==part and r["case"]==case and r["quantity"]==metric]
    return float(row["minimum"]),float(row["maximum"])
# An upstream sense tap and pass device are at different points. Bound
# the shift even if the PCB tap appears before or after some of the loss.
main_pre=("F101.1","D101.2","Q101.2")
main_post=("R109.1","R110.1","U121.2")
disp_pre=("F1101.1","D1111.2","Q1103.2")
disp_post=("U1101.1","J705.1")
def rsum(names):
    return sum(base[k]for k in names)
def early(ratio):
    # Do not count 0.90 A through the main fuse. It shares F1 and
    # common wiring until the branch point. Charging and startup losses
    # in a branch use that branch's own current.
    return ratio*base["F101.1"]
states=[]
for leak,ratio,display,diode,common in product((0,50,200),(1.,guard),(.01,.9,1.),(.75,1.15),(.1,.20)):
    name="E912" if leak==0 else f"E912+{leak}nA"
    cold=cuts("U101","cold_rectified_V",name)[1]
    fall=cuts("U101","fall_rectified_V",name)
    partial=cuts("U101","partial_to_loaded_V",name)[0]
    pickup=cold+diode+(.01+display)*(common+early(ratio))+.01*(.12+ratio*rsum(main_pre[1:]))
    # Keep 1.8 A shared allowance through cold-to-loaded transfer.
    # Q101 bound 0.24 ohm, R109 50 mOhm, R110 35 mOhm hot. This is
    # deliberately above the earlier 0.30 ohm combined estimate.
    upstream=1.8*(common+early(ratio))+.8*(.12+ratio*rsum(main_pre[1:]))
    downstream=.24+.05+.035+ratio*rsum(main_post)
    # U101 senses the rectified net. Keep a further 5 mV of differential
    # error for local copper and ground, in addition to leakage.
    loaded=fall[1]+.005+1.15+upstream
    floor=fall[0]-.005-.8*downstream
    hold=partial-(upstream-1.8*.10-.8*.12)-.005
    release=pickup<=12. and hold>0 and loaded<=12 and floor>=8.
    rated=leak<=50 and common<=.1 and display<=.90 and diode<=.75
    states.append(dict(additional_nA=leak,foil_scale=ratio,display_A=display,pickup_diode_V=diode,
        harness_return_contacts_ohm=common,cold_source_V=pickup,loaded_source_V=loaded,
        local_floor_V=floor,partial_to_loaded_guard_V=hold,reserve_at_12_mV=(12-pickup)*1000,
        screen_12V=release,screen_12p5V=max(pickup,loaded)<=12.5 and hold>0 and floor>=8,rated=rated))
table(out/"inlet-main.csv",states)
rated=[r for r in states if r["rated"]]
require(all(r["screen_12V"] for r in rated) and
        all(r["screen_12p5V"] for r in states if r["additional_nA"]<=50 and
            r["harness_return_contacts_ohm"]==.10 and r["display_A"]<=.90),"source pickup")
for field,value in (("additional_nA",200),("pickup_diode_V",1.15),("harness_return_contacts_ohm",.20)):
    require(any(not r["screen_12V"]for r in states if r[field]==value and
                sum(r[k]>limit for k,limit in (("additional_nA",50),("pickup_diode_V",.75),
                ("harness_return_contacts_ohm",.10)))==1 and r["display_A"]==.90),field)
screen=[]
for leak,ratio,i in product((0,50),(1.,guard),(.01,.90,1.)):
    label=f"PCB +{leak}nA"
    main=lambda k:cuts("U1103",k,label)
    ef=lambda k:cuts("U1101",k,label)
    # Include all copper, even on the nominally upstream tap, when
    # stressing UV and the remote rail. A positive pass-device drop
    # helps the OV comparison, so do not credit it there.
    before=.10*1.8+ratio*(1.8*base["F1101.1"]+i*rsum(disp_pre[1:]))+.12*i+1.15
    into_ef=i*(.24+ratio*rsum(("Q1103.2","U1101.1")))
    through=into_ef+i*(.25+.20+ratio*base["J705.1"])
    # Keep 50 mV absolute RTN error, plus 5 mV controller reference error.
    rise=max(main("uv_up_high")[1]+.005,ef("uv_up_high")[1]+.055+into_ef,7+through+.055)
    running=max(main("uv_down_high")[1]+.005,ef("uv_down_high")[1]+.055+into_ef,7+through+.055)
    screen.append(dict(extra_board_nA=leak,foil_scale=ratio,load_A=i,
        worst_pass_to_efuse_V=into_ef,additional_copper_V=i*ratio*rsum(disp_post),
        uv_on_reserve_V=main("uv_up_low")[0]-ef("uv_up_high")[1]-.055-into_ef,
        uv_off_reserve_V=main("uv_down_low")[0]-ef("uv_down_high")[1]-.055-into_ef,
        ov_priority_V=ef("ov_up_low")[0]-main("ov_up_high")[1]-.055,
        room_above_16V=min(main("ov_down_low")[0]-.005,ef("ov_down_low")[0]-.050)-16,
        min_remote_V=main("uv_down_low")[0]-through-.055,
        source_pickup_V=rise+before,source_running_V=running+before))
table(out/"inlet-display.csv",screen)
def low(data,name):
    return min(r[name]for r in data)
def high(data,name):
    return max(r[name]for r in data)
require(all(low(screen,k)>0 for k in ("uv_on_reserve_V","uv_off_reserve_V","ov_priority_V","room_above_16V")) and
        low(screen,"min_remote_V")>7 and high(screen,"source_pickup_V")<12 and high(screen,"source_running_V")<12,
        "display path corners")
result=dict(cases=len(states),nominal_scope_cases=len(rated),geometry_factor=guard,hot_resistance_ohm=base,
    largest_cold_source_V=high(rated,"cold_source_V"),largest_loaded_source_V=high(rated,"loaded_source_V"),
    lowest_local_at_cut_V=low(rated,"local_floor_V"),partial_gate_margin_V=low(rated,"partial_to_loaded_guard_V"),
    lowest_12V_margin_mV=low(rated,"reserve_at_12_mV"),display_corners=len(screen),
    display_UV_margin_V=low(screen,"uv_on_reserve_V"),display_UV_down_margin_V=low(screen,"uv_off_reserve_V"),
    display_OV_order_V=low(screen,"ov_priority_V"),display_remote_floor_V=low(screen,"min_remote_V"),
    display_start_V=high(screen,"source_pickup_V"),display_running_V=high(screen,"source_running_V"),
    hold="Confirm common loop, fuse resistance, forward drops, gate drive, local offset and loaded switch losses incl uncertainty. Keep D101 timing and inrush limits.")
output(out/"inlet.json",result)
print("Main cold / loaded / local / pickup headroom mV",*[result[k]for k in
    ("largest_cold_source_V","largest_loaded_source_V","lowest_local_at_cut_V","lowest_12V_margin_mV")])
print("Display start / hold / remote / priority",*[result[k]for k in
    ("display_start_V","display_running_V","display_remote_floor_V","display_OV_order_V")])
