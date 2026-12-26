"""Hot distributed DC matrix and independent installed ground-error tests."""
import argparse
from itertools import product
from functools import lru_cache
import csv
from report import HERE, table, require
from limits import LINK_MAX, PROTECTION_A
from switching import divider
from pickup import mesh

@lru_cache(maxsize=1)
def ground():
    data={}
    for d in csv.DictReader((HERE/"return-mesh-HOLD.csv").open()):
        k=d["source"],d["port1"],d["port2"],float(d["mesh_mm"])
        require(k not in data and float(d["reciprocal_uOhm"])<.005,"return readback")
        data[k]=float(d["mOhm"])
    for (s,a,b,h),v in data.items():
        require(data[s,b,a,h]==v and data[s,b,b,h]>0,"return reciprocity")
    return data


def dc(write):
    foil=mesh()
    ret=ground()
    def r(net,a,b=None,h=.05):
        return float(foil[net,a,b or a,h]["mOhm"])
    def d(a,b=None):
        return r("+3V3",a,b)
    def g(a,b):
        return ret["U151.5",a,b,.10]
    source=max(r("3V3_SOURCE","R153.1",h=a) for a in (.04,.05))
    join=r("3V3_SERIES","R177.1",h=.04)
    delivery=r("SD_3V3","J801.4")
    require(join<1. and delivery<6.5,"link or J801 route budget")

    # A four-wire R415 acceptance is inclusive of power and return copper.
    # Preserve a separate 80 mΩ solder/connector sensitivity in addition
    # to the resistor at +8%. Measure ESR at each installed pickup.
    load=r("3V3_VIN","R415.1",h=.04)
    hot=r("GPS_VIN","U405.1",h=.04)
    def earth(a,b=None):
        return ret["C162.2",a,b or a,.08]
    common=earth("U405.2")
    rows=[]
    for cap,limit in (("C408",120.),("C411",180.)):
        plus=hot+r("GPS_VIN",cap+".1",h=.04)-2.*r("GPS_VIN","U405.1",cap+".1",h=.04)
        back=common+earth(cap+".2")-2.*earth("U405.2",cap+".2")
        for extra in (0.,35.,80.,160.):
            budget=3.70-(3.30*1.08+.001*(load+hot+common+extra))
            rows.append(dict(reference=cap,Y_mOhm=load,local_mOhm=hot,return_mOhm=common,
                 solder_mOhm=extra,series_spare_mOhm=1.e3*budget,
                 bypass_feed_mOhm=plus,bypass_return_mOhm=back,ESR_limit_mOhm=limit,
                 ESR_until_limit_mOhm=limit-back-plus))
    table("R415-route",rows,write)
    require(min(min(q["series_spare_mOhm"],q["ESR_until_limit_mOhm"]) for q in rows
            if q["solder_mOhm"]<=80.)>0. and min(q["series_spare_mOhm"] for q in rows)<0.,
            "R415 hot feed/return and cap ESR controls")

    # .478 A = 240 mA processor + 235 mA distributed + 3 mA interlock.
    # Diversify the loading across the individual known ports. The all-at-
    # port stress also bounds positive DC transfer from every other load on
    # this connected network by the discrete maximum principle.
    ports={"U201.2":"U201.1","U202.1":"U202.2","U202.4":"U202.2","U801.1":"U801.2",
           "R814.1":"R815.2","U804.8":"U804.4","U803.5":"U803.2",
           "U805.5":"U805.2","U1404.1":"U1404.2","U406.5":"U406.2","U1403.5":"U1403.3","U807.5":"U807.2",
           "U808.5":"U808.3","U809.5":"U809.3","U1402.5":"U1402.2","U1402.6":"U1402.2","R508.1":"R509.2","C801.1":"C801.2","C201.1":"C201.2","C204.1":"C204.2"}
    backs=("U151.3","U151.4","U151.17")
    frames=[
          ("acquire",.130,.120,0.),("mount",.240,.230,.244),
          ("mount-veto",.240,.2313,.244),("traffic",.240,.235,.1836),("traffic-veto",.240,.236,.1836),
          ("no-card",.240,.235,0.),("excess",.400,.235,.244)]
    branches={"U1404.1","U406.5","U202.1","U202.4","U1403.5","U807.5","U808.5","U809.5"}
    trunks=sorted(set(ports)-branches)
    cases=[]
    for (phase,processor,digital,socket),style,rate,pg in product(frames,
          ("distributed","redistribute","all-at-meter","all-at-tap","isolated-sensor","sensor-on-worst"),(1.,1.10),backs):
        full=processor+digital+PROTECTION_A+socket
        v0=(divider(-1,.002)-.030 if phase=="acquire" else 3.25)-.005
        voltage_drop=full*(source*rate+LINK_MAX*1000)
        # Project the logic bank to C204. Move the bank in the second case.
        for load,sink in ports.items():
            if style in ("isolated-sensor","sensor-on-worst") and load not in branches:
                continue
            if style=="all-at-tap" and load!="R814.1":
                continue
            def transfer(port):
                return d(load,port)
            def back(port):
                return g(sink,port)-g(sink,pg)
            if style in ("all-at-meter","all-at-tap"):
                pos=full*d(load)
                neg=full*back(sink)
                if load=="R814.1" and style!="all-at-tap":
                    # The dedicated sense spur has only the 53.2k divider
                    # as a termination. Place 100 µA there and all remaining
                    # current at the far end of the switched supply trunk.
                    pos=(full-.0001)*transfer("C801.1")+.0001*d(load)
                    neg=(full-.0001)*back("C801.2")+.0001*back(sink)
            elif style in ("isolated-sensor","sensor-on-worst"):
                # Keep the direct all-digital and all-board injections on the
                # isolated sense spur as destructive overload controls. Bound
                # its own load by the ENTIRE interlock allocation. Assign all
                # remaining current, including socket and both logic domains,
                # to worst mutual +3V3 and independently to worst GND.
                adjacent=max(transfer(a) for a in trunks)
                sinkmax=max(back(p) for p in (*ports.values(),"J801.6"))
                own=PROTECTION_A if style=="isolated-sensor" else .030
                pos=(full-own)*adjacent+own*max(transfer(a) for a in branches)
                neg=full*sinkmax
            else:
                pos=(processor*transfer("U201.2")+socket*transfer("U801.1")+
                       PROTECTION_A*transfer("U804.8")+digital*(
                     max(transfer(a) for a in ports) if style=="redistribute" else transfer("C204.1")))
                neg=(processor*back("U201.1")+socket*back("J801.6")+
                     PROTECTION_A*back("U804.4")+digital*(
                     max(back(a) for a in ports.values()) if style=="redistribute" else back("C204.2")))
            # Keep 5 mV additional voltage reserve above. Charge the measured
            # return shift independently even for the full-at-meter stress.
            terminal=v0-(voltage_drop+(pos+max(neg,0.))*rate)*.001
            limit=3.
            if load in ("U202.1","U202.4","U1402.5","U1402.6"):
                limit=3.19395 if phase=="acquire" else 3.11605
            if load in ("C801.1","R814.1"):
                limit=3.11605
            # J801 full-load endpoint, including a second return penalty.
            # The ramp intentionally starts at zero and is checked in buck.
            card=""
            if load=="U801.1" and phase.startswith("traffic"):
                card=1000*(terminal-3.)-socket*(200.+rate*delivery)-rate*max(
                        0.,full*(g("J801.6","J801.6")-g("J801.6",pg)))
            cases.append(dict(phase=phase,style=style,hot_factor=rate,return_to=pg,load=load,sink=sink,
                   draw_mA=full*1000,guarded_output_V=v0,source_mOhm=source*rate,
                   joining_mOhm=join*rate,link_total_mOhm=LINK_MAX*1000,common_mV=voltage_drop,
                   meter_mOhm=rate*d(load),branch_mV=rate*pos,return_mV=rate*neg,
                   terminal_V=terminal,limit_V=limit,spare_mV=(terminal-limit)*1000,
                   SD_3V3_mOhm=delivery*rate,J801_spare_mV=card))
    def overload(d):
        return (d["phase"]=="excess" or d["style"]=="all-at-tap" or
                (d["load"] in branches and d["style"] in ("redistribute","all-at-meter")))
    for d in cases:
        d["overload"]=overload(d)
    normal=[d for d in cases if not overload(d)]
    require(all(any(r["load"]==probe and r["style"]==test and r["phase"]=="mount" and
            r["draw_mA"]>=716.99 for r in cases) for probe in branches for test in
            ("redistribute","all-at-meter","isolated-sensor","sensor-on-worst")),
            "isolated branch overload witness")
    table("terminals",cases,write)
    min_main=min(normal,key=lambda d:d["spare_mV"])
    min_card=min(r["J801_spare_mV"] for r in normal if r["J801_spare_mV"]!="")
    print("Worst endpoint mV",min_main["spare_mV"],min_main["load"],min_main["phase"],"J801",min_card)
    require(min_main["spare_mV"]>0 and min_card>0 and
            min(d["spare_mV"] for d in cases)<0,"installed routes and overload")

    fb=[]
    for pg,h,amps in product(backs,(.080,.100),(.253,.6616,.717,1.,3.18)):
        paths=(("C155.2","C156.2","C157.2","C179.2") if h<.1 else
               ("U201.1","C201.2","C204.2","C801.2","U804.4","J801.6"))
        for contact in paths:
            def offset(a):
                return amps*(ret["U151.5",a,contact,h]-ret["U151.5",a,pg,h])
            sense=-3.19*offset("R156.2")-.0165*offset("R174.1")
            fb.append(dict(mesh_mm=h,contact=contact,return_to=pg,load_A=amps,
                     R156_GND_mV=offset("R156.2"),R174_GND_mV=offset("R174.1"),
                     added_output_mV=sense,bias_350uV_spare_mV=.35-1.1*abs(sense)))
    table("ground-error",fb,write)
    print("Return correction, max mV",max(abs(d["added_output_mV"]) for d in fb if d["load_A"]<=.717))
    require(min(d["bias_350uV_spare_mV"] for d in fb if d["load_A"]<=.717)>0 and
            max(d["load_A"] for d in fb)>=3.18,"ground pickup bound")

    # Different local grounds enter the comparator ratios at different
    # weights. U804A uses 5V_VIN, B uses measured SD_3V3, and both compare
    # with the common R814/815 reference. Include the Kelvin-leg losses.
    diffs=[]
    for h,i in product((.075,.100),(.1836,.2271,.244,.6616)):
        paths=["J801.6","C801.2","U801.2"]
        returns=["U804.4"]
        if h==.100:
            paths+=["C201.2","C204.2","U201.1"]
            returns=backs
        for load,pg in product(paths,returns):
            def sense(a):
                if h==.075:
                    return i*ret["U804.4",a,load,h]
                return i*(g(a,load)-g(a,pg)-g("U804.4",load)+g("U804.4",pg))
            # Upper 0.1 mA for each Kelvin divider.
            def kelvin(net,a,b):
                return (r(net,a)-r(net,b,a))*.0001
            reference=kelvin("+3V3","R814.1","C801.1")
            meter=r("SD_3V3","R816.1")*.0001
            common=sense("R815.2")*(1-1/5.32)-reference/5.32
            warn=sense("R821.2")*(1-1/(1+110000./10014.3))-common
            veto=sense("R817.2")*(1-1/5.02)-meter/5.02-common
            diffs.append(dict(mesh_mm=h,load=load,return_to=pg,current_A=i,
                      Kelvin_reference_uV=1000*reference,Kelvin_card_uV=1000*meter,
                      R821_uV=sense("R821.2")*1000,R815_uV=sense("R815.2")*1000,
                      R817_uV=sense("R817.2")*1000,warning_diff_mV=warn,veto_diff_mV=veto,
                      extra_to_3mV=3.-1.1*max(abs(warn),abs(veto))))
    table("ground-veto",diffs,write)
    print("Remaining 3mV comparator allocation",min(r["extra_to_3mV"] for r in diffs))
    require(min(r["extra_to_3mV"] for r in diffs)>0,"threshold displacement")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write",action="store_true")
    dc(ap.parse_args().write)
