"""Check the U1402 interlock, power-good fanout, and GPIO42 pad behavior."""
from itertools import product
from math import log
from check import require,save
from veto import RMIN
from levels import VOLTAGES

def supervisor(emit):
    # Dynamic model and voltage tests are separate. This row bounds a positive
    # input leakage opposed to a low pull, then reverses all signs for a high.
    # Include the former U1401 input allocation and the new open RESET leakage.
    high=[]
    for v,r,mr,leak,oppose in product(VOLTAGES,(100000.,180000.,330000.),
                (30000.,45000.,90000.,180000.,1e12),(16.85,18.85,40.),(0.,.020,.050)):
        minimum=r*.965
        maximum=r*1.035
        up=4855.1
        lo=22317.5
        valid=v-oppose
        highrail=v+oppose
        # U1402 sinks to zero. Ignore its beneficial MR pullup. Apply the
        # whole leakage again across R510 and allow extra receiver ground.
        pg=(valid/up-leak*1e-6)/(1/up+1/lo+1/minimum)
        mcu=pg-1033*leak*1e-6
        ground=oppose/2
        # Opposite direction. Treat previously charged EN as held at the
        # greater rail during a fall, independent of the RESET response.
        pull=1/4544.9+1/mr+1/minimum
        current=pull*highrail+leak*1e-6
        saturated=current/(pull+1/22882.5+1/150)
        low=max(.175,saturated)
        # With U1402 released use the weaker PG high from above. Bound
        # U1402's open-drain leakage and U1401's input leakage again.
        bottom=180000.
        pot=1/(1/maximum+1/(bottom*1.035))
        active=pg*bottom*.965/(maximum+bottom*.965)-.50e-6*pot
        inactive=low*bottom*1.035/(minimum+bottom*1.035)+.50e-6*pot
        decay=pot*50e-6*log((highrail-inactive)/(.67-inactive-ground)) if inactive+ground<.67 else 1e6
        high.append(dict(V=v,R1405_ohm=r,MR_ohm=mr,net_leak_uA=leak,opposed_each_mV=1000*oppose,
                receiver_ground_mV=ground*1000,PG_high_inhibit_V=pg,GPIO48_V=mcu,
                GPIO48_high_mV=(mcu-.75*highrail-ground)*1000,
                MR_Schmitt_high_mV=(pg-.70*highrail-ground)*1000,
                charger_high_mV=(pg-1.65-ground)*1000,PG_forced_sink_mA=1000*current,
                PG_1mA_spare_uA=1e6*(.001-current),U151_LOW_V=saturated,
                U804_LOW_V=.175,MR_low_mV=(.30*valid-low-ground)*1000,
                GPIO48_low_mV=(.25*valid-low-ground-1033*leak*1e-6)*1000,
                charger_low_mV=(.4-low-ground)*1000,EN_reset_mV=(.67-.4-ground)*1000,
                EN_high_mV=(active-.83-ground)*1000,EN_loss_mV=(.67-inactive-ground)*1000,
                EN_50pF_us_after_PG_low=decay))
    emit("supervisor",high)
    fitted=[r for r in high if r["R1405_ohm"]==180000 and r["MR_ohm"]>=45000 and
            r["net_leak_uA"]<=18.85 and r["opposed_each_mV"]<=20]
    for key in ("GPIO48_high_mV","MR_Schmitt_high_mV","charger_high_mV","PG_1mA_spare_uA",
                "MR_low_mV","GPIO48_low_mV","charger_low_mV","EN_reset_mV","EN_high_mV","EN_loss_mV"):
        require(min(r[key] for r in fitted)>0,key)
    require(any(r["GPIO48_high_mV"]<0 for r in high if r["R1405_ohm"]==100000
            and r["opposed_each_mV"]==20 and r["net_leak_uA"]<=18.85),"100k PG control")
    print("PG against opposed supplies, mV, uA, EN decay at 50pF us",
          min(r["GPIO48_high_mV"] for r in fitted),min(r["PG_1mA_spare_uA"] for r in fitted),
          max(r["EN_50pF_us_after_PG_low"] for r in fitted))

    # In the first volt assume U151, U804 and U1402 sinks ALL absent,
    # stress the residual at positive leakage and oppose rail and ground.
    # At 1 V and above use the POR test only through 1.7 V. Repeat
    # every calculation with all open-drain devices disabled as a fault.
    por=[]
    for v,r,mr,open_fault in product((.01,.3,.7,.999999,1.,1.2,1.5,1.65,1.7,1.8,2.,2.5),
                                (137000.,180000.,1.e12),(30000.,45000.,90000.),(False,True)):
        hi=v+.02
        up=1/4544.9+1/mr
        pg=(hi*up+18.85e-6)/(up+1/22882.5+1/((180000+r)*1.035))
        en=(pg/173700+.5e-6)/(1/173700+1/(r*1.035))+.01
        # Count as if loaded by a source at PG's entire upstream supply.
        current=hi*1e6/173700+.50
        limit=15. if v<=1.7 else 1000.
        upper=en if open_fault or v<1. else (.25 if v<=1.7 else .4)+.01
        por.append(dict(V=v,R1406_ohm=r,MR_ohm=mr,stuck_open=open_fault,
            PG_unsunk_V=pg,EN_unsunk_V=en,RESET_sink_uA=current,assumed_limit_uA=limit,
            spare_uA=limit-current,EN_upper_V=upper,rise_mV=(.77-upper)*1000,fall_mV=(.67-upper)*1000))
    emit("supervisor-por",por)
    fit=[r for r in por if r["R1406_ohm"]==180000 and r["MR_ohm"]>=45000
         and not r["stuck_open"]]
    require(min(r["fall_mV"] for r in fit)>100 and
            min(r["spare_uA"] for r in fit)>4.5 and
            any(r["rise_mV"]<0 and r["V"]==1.7 and r["stuck_open"] for r in por if r["R1406_ohm"]==180000)
            and any(r["rise_mV"]<0 and r["V"]<1 for r in por if r["R1406_ohm"]==1e12),
            "POR and loss of OD protection")
    print("U1402 conditional POR spare uA and mV",min(r["spare_uA"] for r in fit),
            min(r["fall_mV"] for r in fit))

    # Unconfigured MTMS is an input. Opposite-sign input leakage = active
    # U802 SEL ≤2, U805 A ≤5, ESP pad 0.05 uA at 25C. Test 13 uA also,
    # allowing Ioff ≤10 per buffer input. No logic claim below valid VDD.
    reset=[]
    for v,nom,leak,pu in product(VOLTAGES,(14700.,22000.,22600.,100000.),
            (7.05,8.,13.,20.,25.),(1.e12,100000.,45000.,20000.)):
        tol=.035 if nom==14700 else .0125 if nom==22600 else .033
        hi=nom*(1+tol)
        low=nom*(1-tol)
        parallel=1/(1/hi+1/pu)
        off=parallel*(v/pu+leak*1.e-6)
        charge=v/low+leak*1.e-6
        reset.append(dict(V=v,R808_ohm=nom,inject_uA=leak,pullup_ohm=pu,off_V=off,
            selector_reset_mV=1000*(.45-off),clock_reset_mV=1000*(.8-off),
            leakage_no_pull_max_uA=.45e6/hi,driver_load_uA=charge*1e6,
            drive_high_mV=1000*(.8*v-.7*v),drive_low_mV=1000*(.45-.1*v),
            high_ohm_max=(v-.7*v)/charge,
            low_ohm_max=(.45-.1*v)/(leak*1e-6+v/pu),
            discharge_25pF_us=parallel*25e-6*log((v-off)/(.45-off)) if off<.45 else ""))
    emit("request",reset)
    fitted=[r for r in reset if r["R808_ohm"]==22600 and r["pullup_ohm"]>1e10 and r["inject_uA"]<=13]
    require(min(r["selector_reset_mV"] for r in fitted)>150 and
            any(r["selector_reset_mV"]<0 and r["pullup_ohm"]<1e10 for r in reset if r["R808_ohm"]==22600)
            and any(r["selector_reset_mV"]<0 and r["inject_uA"]>=20 for r in reset if r["R808_ohm"]==22600),
            "MTMS defaults and controls")

    # Stack mutually exclusive asserted and inhibited loads to avoid
    # requiring relative shutdown phase or credit for reduced R508 current.
    power=[]
    for v,r808,r1405,mr in product(VOLTAGES,(14700.,22000.,22600.),(100000.,180000.),
                (30000.,45000.,90000.,180000.)):
        fixed=(v*1e6/(7680*.9875)+v*1e6/RMIN+v*1e6/(22600*.9875)+
               v*1e6/(33200*.996875+20000*.99765-.25)+1010.+179.+9.05)
        req=v*1e6/(r808*(.965 if r808==14700 else .9875 if r808==22600 else .967))
        # 1.5 VDD, 1.25 SENSE, .3 RESET and .2 EN uA. Count additional
        # sensor_enable current and a grounded MR independently.
        extra=1.5+1.25+.3+.2+v*1e6/(r1405*.965)+v*1e6/mr
        total=fixed+req+extra
        power.append(dict(V=v,R808_ohm=r808,R1405_ohm=r1405,MR_ohm=mr,
            fixed_uA=fixed,request_uA=req,increment_uA=extra,peak_static_uA=total,
            spare_uA=3000-total,maximum_added_C_nF=468))
    emit("supervisor-load",power)
    good=[r for r in power if r["R808_ohm"]==22600 and r["R1405_ohm"]==180000 and r["MR_ohm"]>=45000]
    require(min(r["spare_uA"] for r in good)>13 and any(r["spare_uA"]<0 for r in power
            if r["R808_ohm"]==14700 and r["MR_ohm"]>=45000),"supervisor power")
    print("Revised static logic demand spare uA",min(r["spare_uA"] for r in good))

if __name__=="__main__":
    from argparse import ArgumentParser
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    supervisor(lambda k,r:save(k,r,args.write))
