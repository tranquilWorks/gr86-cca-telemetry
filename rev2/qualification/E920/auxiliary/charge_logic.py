"""U406 release logic and charge deliverability under opposing partial rails."""
from itertools import product
from math import log
from report import require

# 74AUP1G97 Rev.14 Table 4, indexed by binary CBA, then projected
# onto the board using the independently checked pin-to-net mapping.
TABLE=(0,0,1,1,0,1,0,1)


def logic(emit):
    truth=[]
    for c,b,a in product((0,1),repeat=3):
        y=TABLE[c*4+b*2+a]
        require(y==(a if c else b),"U406 logic table")
        truth.append(dict(C_PG=c,B_tie=b,A_RAW=a,Y=y,tie_error=y!=(a and c),
                          former_direct=c,former_early_restart=c and not y))
    emit("U406-truth",truth)
    require(sum(q["tie_error"] for q in truth)==2 and
          not any(q["tie_error"] for q in truth if not q["B_tie"]) and
          any(q["former_early_restart"] for q in truth),"A/C map, tied B or bypassed clock")
    # Threshold anchors are actual characterization points. The 3 to
    # 3.6 V interpolation is a bench limit also checked by reset_gate.py,
    # not an assertion of a continuous minimum over that range.
    anchors=((.8,.30,.62,.10), (1.1,.53,.92,.26), (1.4,.74,1.13,.39),
             (1.65,.91,1.31,.47),(2.3,1.37,1.80,.69),(3.,1.88,2.32,.88),
             (3.11605,1.88,2.32*3.11605/3.,.88),(3.46,1.88,2.32*3.46/3.,.88))
    crossings=[]
    for (v,a,b,low),edge,reset,offset in product(anchors,(.25,.36,.40,.45),
                                                   (.20,.25,.40,.45),(.030,.050)):
        x=min(edge,reset)
        high=2.40-offset if v>=3. else ""
        crossings.append(dict(VCC_V=v,PG_V=edge,RAW_V=reset,bias_V=offset,
           VTn_low=low,VTp_low=a,VTp_high=b,raw_rejection_mV=1000*(a-reset-offset),
           PG_fall_mV=1000*(low-edge-offset),RAW_fall_mV=1000*(low-reset-offset),
           both_low_mV=1000*(low-x-offset),
           VTP_gate_needed=v>=3. and v!=3.,local_EN_high_V=high,
           two_V_spare_mV=1000*(high-2.) if high else ""))
    emit("U406-threshold",crossings)
    admitted=[d for d in crossings if d["bias_V"]==.03 and d["VCC_V"]>=1.65 and
                d["PG_V"]<=.4 and d["RAW_V"]<=.25]
    require(min(min(r["PG_fall_mV"],r["RAW_fall_mV"]) for r in admitted)>0.
       and any(q["PG_fall_mV"]<0. for q in crossings if q["VCC_V"]==1.65)
       and any(q["both_low_mV"]<0. for q in crossings if q["VCC_V"]<1.4),
       "partial supply Schmitt assumptions")
    # At VCC=0 or near 0, credit only bounded Ioff. The 0.2 to 0.8 V
    # transition has neither that guarantee nor functional drive. Treat
    # the output as high-Z or as strongly driven HIGH and give no logic
    # credit. Leakage at 0.3 uA is characterized at EN=1 V only.
    rows=[]
    for supply,pull,cap,feed,ic,surface,force in product(
          (0.,.2,.30,.50,.79,.8,1.7,3.,3.46),(100.,110.,137.,180.),
          (15.,30.,50.,100.),(.3,1.,2.),(.75,1.50,3.),(0.,.5,1.),(False,True)):
        limit=1000*pull*1.0125
        drift=.03
        leakage=feed+ic+surface
        value=leakage*limit*1.e-6
        if force:value=max(value,supply)
        spare=.4-value-drift
        decay=limit*cap*1.e-6*log((3.49-value)/spare) if spare>0. else 1.e6
        rows.append(dict(VCC=supply,R416_kohm=pull,GPS_EN_pF=cap,EN_uA=feed,
            IOFF_uA=ic,surface_uA=surface,forced_high=force,
            within_IOFF_supply=supply<=.2,uncertain_supply=.2<supply<.8,total_uA=leakage,
            off_V=value+drift,spare_mV=1000*spare,fall_to_point4_us=decay,
            above_typical_limit=leakage>(.4-drift)/limit*1.e6))
    emit("U406-off",rows)
    fitted=[r for r in rows if r["within_IOFF_supply"] and r["GPS_EN_pF"]<=50
             and r["R416_kohm"]==110. and r["EN_uA"]<=.3 and r["IOFF_uA"]<=1.5 and
             r["surface_uA"]<=.5 and not r["forced_high"]]
    require(max(q["fall_to_point4_us"] for q in fitted)<20.
            and min(q["spare_mV"] for q in fitted)>0.
            and any(q["spare_mV"]<0. for q in rows if q["uncertain_supply"] and q["forced_high"])
            and any(q["spare_mV"]<0. for q in rows if q["within_IOFF_supply"] and not q["forced_high"]),
            "GPS shutdown bounds and unsupported interval")
    print("GPS_EN 0-.2 V with leakage allowance, mV off and worst passive discharge us",
        min(q["spare_mV"] for q in fitted),max(q["fall_to_point4_us"] for q in fitted))
    # 74AUP1G97 Table 9 is measured to VM at a particular load. Apply
    # its complete delay, plus a separate full charge to DC endpoint.
    # Test 50 pF under an assumed <=15 ns for VM. No data sheet
    # timing guarantee is asserted on that load or on a slow input.
    active=[]
    for v,cap,high,extra,lag in product((1.65,2.30,3.,3.46),(5.,10.,15.,30.,50.,75.,100.),
                  (3.49,),(.030,.050),(0.,10.,50.)):
        i,stop,flight=(1.9,.39,(7.2,8.2,9.1,11.8)) if v<2.3 else (
             (2.3,.36,(5.3,6.1,6.9,8.8)) if v<3. else (2.7,.36,(4.3,5.1,5.7,7.4)))
        assumption=cap>30.
        tp=15. if assumption else flight[(5.,10.,15.,30.).index(cap)]
        tail=.4-extra
        first=max(tail,stop)
        # Oppose the entire 0.8uA EN + contamination loss. Credit no
        # R416 discharge current. The 20uA guarantee reaches VOL=.11V.
        low=tp+lag+cap*(high-first)/(i-.0008)+cap*(first-tail)/.0192
        rise=(tp+lag+cap*(2.+extra)/(2.7-.0008-3.49/(110.*.9875))) if v>=3. else ""
        accept=100. if v>=3. else 2000.
        active.append(dict(VCC=v,load_pF=cap,initial_high=high,ground_V=extra,
            slope_uncertainty_ns=lag,VM_time_ns=tp,extrapolated_VM=assumption,
            low_mA=i,low_point_V=stop,GPS_EN_point4_ns=low,
            GPS_EN_2V_ns=rise,off_deadline_ns=accept,low_spare_ns=accept-low))
    emit("U406-switch",active)
    installed=[q for q in active if q["load_pF"]<=50 and q["slope_uncertainty_ns"]<=10. and
                                    q["ground_V"]<=.03]
    hot=[q for q in installed if q["VCC"]>=3.]
    require(min(q["low_spare_ns"] for q in installed)>0. and
          max(q["GPS_EN_2V_ns"] for q in hot)<100. and
          min(q["low_spare_ns"] for q in active)<0.,"enable slew and adverse load")
    print("U406 charge EN active/withdrawal ns across 3.0 to 3.46 V upper swing",
          max(q["GPS_EN_2V_ns"] for q in hot),max(q["GPS_EN_point4_ns"] for q in hot))
