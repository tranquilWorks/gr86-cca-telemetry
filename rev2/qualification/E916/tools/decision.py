"""Analytical design targets, not an LM76002 simulation. Preserve adverse cases and unknowns."""
from itertools import product
import math
import sys
import xml.etree.ElementTree as ET
from reduce import E,P,require,records,csvdata,write


def inlet():
    rows=records((E.with_name("E915")/"power/supply-HOLD.csv").read_bytes())
    for mpn,ron in [("7443551600","23700"),("7443551181","21500")]:
        groups=[]
        for load in ("0.839142148","0.93"):
            cells=[r for r in rows if (r["mpn"],r["R121_ohm"],r["load_A"])==(mpn,ron,load)]
            require(len(cells)==24 and {float(r["low_V"]) for r in cells}=={10+i/4 for i in range(24)},"inlet intervals")
            groups.append([max(float(r[key]) for r in cells) for key in ("F101_A","internal_W")])
        (a,p),(b,q)=groups
        share=(.6**2-a*a)/(b*b-a*a)
        require(0<share<1 and abs(math.sqrt(a*a*(1-share)+b*b*share)-.6)<1e-12,"duty")
        yield dict(mpn=mpn,R121_ohm=ron,service_A=a,stress_A=b,service_hot_mA=(.6-a)*1000,
                   stress_hot_mA=(.6-b)*1000,stress_peak_mA=(.8-b)*1000,stress_fraction_at_limit=share,
                   service_max_W=p,stress_max_W=q,service_43K4_K=65-43.4*p,stress_43K4_K=65-43.4*q,
                   stress_70_K=65-70*q,duty_measured="",status="HOLD")


def divider():
    for ref,high,low,ib in product((.987,1.017),(.999,1.001),(.999,1.001),(-60,60)):
        r=39900*high
        dc=ref*(1+r/(10000*low))+ib*1e-9*r
        yield dict(ref_V=ref,top_ohm=r,bottom_ohm=10000*low,Ib_nA=ib,DC_V=dc,
                   spare_mV=1000*min(dc-4.9005,5.0995-dc),status="HOLD")


def challenge():
    # Illustrative high bank includes local polymers and ceramics. Do not connect
    # the discharged downstream bulk before local PG and independently checked slew.
    for vi,vo,lf,fs in product((8,10,12,14,16,40,60),(4.9005,5.0995),(11.52,21.6),(440,560)):
        charge=380.16e-6*5.0995/.009
        ripple=vo*(1-vo/vi)/(lf*1e-6*fs*1e3)
        i=.93+ripple/2
        duty=vo/vi
        period=1e6/fs
        ton=period*duty
        # DC resistance bound with both devices charged 150 mOhm, plus hot coil.
        dmax=(vo+.93*(.15+.040))/vi
        toff=period*(1-dmax)
        # Deliberately do not use fuse values as the switching current. The
        # following is an efficiency target after the inherited path allowances.
        rms2=.93**2+ripple**2/12
        conduction=.15*rms2
        loss_budget=(.60-.010)*vi-.10-5.1*.93
        efficiency_min=5.1*.93/((.60-.010)*vi-.10)
        use="steady target" if 10<=vi<=16 else "dip" if vi==8 else "surge sensitivity"
        yield dict(Vin_V=vi,Vo_V=vo,L_uH=lf,f_kHz=fs,condition=use,duty_ideal=duty,duty_allow=dmax,
                   period_ns=period,ton_ns=ton,toff_floor_ns=toff,on_spare_ns=ton-95,off_spare_ns=toff-130,
                   project_at_2p5ns=period-1006,pp_A=ripple,ILpk_A=i,charge_A=charge,
                   HS_vs_24V_spec_A=3.2-i,LS_vs_24V_spec_A=2.3-i,
                   HS_plus_charge_sensitivity_A=3.2-i-charge,drive_W_excluded=True,
                   conduction_screen_W=conduction,other_thermal_budget_W=65/43.4-conduction,
                   total_converter_loss_budget_W=loss_budget,eta_min=efficiency_min,
                   F101_at_eta85_A=(5.1*.93/.85+.10)/vi+.010,
                   status="INCOMPLETE HOLD")


def main(save):
    tree=ET.parse(E.with_name("E913")/"checks/native.xml")
    nets={net.get("name"):sorted(n.get("ref")+"."+n.get("pin") for n in net.findall("node"))
          for net in tree.findall(".//nets/net")}
    require(nets["5V_FB"]==["C126.2","R122.2","R123.1","U121.5"] and
            nets["5V_RIPPLE"]==["C125.1","C126.1","R124.2"] and
            "U121.6" in nets["CORE_RAILS_GOOD"] and "U122.4" in nets["5V_SOURCE"] and
            "U122.5" in nets["5V_SHUNT_ANODE"],"issued topology")
    records_out=list(inlet())
    voltages=list(divider())
    trial=list(challenge())
    for name,rows in (("duty",records_out),("divider",voltages),("replacement",trial)):
        write(P/(name+"-HOLD.csv"),csvdata(rows),save)
    service=[r for r in trial if r["condition"]=="steady target"]
    require(len(service)==32 and min(r["HS_plus_charge_sensitivity_A"] for r in service)>1.6
            and min(r["LS_vs_24V_spec_A"] for r in service)>1
            and min(r["on_spare_ns"] for r in service)>400 and min(r["off_spare_ns"] for r in service)>700
            and min(r["spare_mV"] for r in voltages)>10,"candidate static targets")
    require(max(r["duty_allow"] for r in trial)>.60 and max(r["eta_min"] for r in trial)>1,
            "dip sensitivity missing")
    print("PASS guarded 24-interval duty arithmetic, 16 divider corners and 56 replacement targets.")
    print("HS/LS relative to 24 V test only. No installed efficiency, load, stability or protection proof. HOLD.")


if __name__=="__main__":
    main(sys.argv[1:]==["--write"])
