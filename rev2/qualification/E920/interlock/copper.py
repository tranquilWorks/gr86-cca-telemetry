"""Select-line and warning-path estimates from the native six-layer readback.
Use the standalone KiCad + CAM workflow. No board or manufacturing file writes.
"""
import argparse
from collections import defaultdict
from itertools import product
from math import dist, sqrt, log, pi, hypot
import sys
from check import BASE,require,save

sys.path.append(str(BASE.parent/"auxiliary"))
from board_readback import native,open_counts



def cf(width,layer):
    # A microstrip proxy at w+t. The inner route has an additional plane
    # on its far side. Challenge that route with full er and +20% C.
    outer=layer in (0,5)
    h,thick,er=(.203,.070,4.4) if outer else (.160,.035,4.6)
    u=(width+thick)/h
    ee=(er+1)/2+(er-1)/2/sqrt(1+12/u) if outer else er
    z=(60*log(8/u+u/4) if u<=1 else 120*pi/(u+1.393+.667*log(u+1.444)))/sqrt(ee)
    return sqrt(ee)/(.299792458*z)*(1. if outer else 1.20)


def projection(pads):
    points=[p["xy"] for p in pads]
    connected=[points.pop(0)]
    length=0.
    while points:
        d,i=min((dist(a,b),i) for a in connected for i,b in enumerate(points))
        length+=d
        connected.append(points.pop(i))
    return length


def inventory(d,write):
    opens=open_counts()
    # SD_REF screen covers parasitics. C810 is accounted independently.
    # Active pin loads are per-pin sensitivities. No capacitor is claimed
    # as a guaranteed IC value. Count U802 and U806 selector pins independently.
    criteria={
        # R531/R532 now grant U501 locally. Keep the full 250 pF
        # timing pressure on common PG after removing the seventh pin.
        "CORE_RAILS_GOOD":(6,10.,250.),"OIL_ON":(1,10.,100.),
        "PORT_FAULT_N":(2,10.,100.),"SENSOR_ENABLE":(1,5.,47.),
        "GPS_EN":(2,5.,50.),"SUP_RESET_RAW":(3,5.,40.),"ESP_EN":(1,10.,50.),
        "SUP_RESET_DELAY":(1,5.,100.),"RUN":(1,5.,50.),"RUN_OK":(2,5.,60.),"RUN_SENSE":(0,0.,60.),"RUN_DIV":(1,5.,25.),
        "SENSOR_GOOD":(3,5.,50.),"CORE_GOOD_MCU":(1,10.,40.),
        "INPUT_MON":(1,5.,25.),
        "/Storage/SD_Interlock/INPUT_MON_MID":(0,0.,1.5),
        "/Storage/SD_Interlock/SD_REF_MID":(0,0.,1.5),
        "/Storage/SD_Interlock/MON_RETURN":(0,0.,1.5),"CARD_MON":(1,5.,25.),"SD_REF":(2,5.,25.),
        "SD_SWITCH_ON":(2,6.,25.),"SD_BUS_ON":(5,2.9,25.),
        # Previous four-by-3 pF selector allocation + 2.5 pF
        # for U808 (1.1 pF typical). Preserve U806.9 loading here.
        "SD_CARD_TRIP":(2,4.,20.),"SD_GATE_DROP":(2,4.,20.),
        "SD_PERMIT_SRC":(1,4.,10.),"SD_PERMISSION":(2,3.5,42.),
        "SD_POWER_EN":(2,5.,25.),"SD_ARM":(2,6.,25.),
        "SD_CLOCK_REQ":(3,4.,15.),"SD_CLEAR_N":(2,5.,15.),
        "SD_CLK_MCU":(1,5.,40.),"SD_CLK_LINK":(1,3.75,40.),"SD_CLK":(1,3.75,40.),
        "SD_CLK_SINK":(1,5.,40.),
        "SD_CMD":(2,4.,40.),"SD_CMD_CARD":(1,3.,40.),
        "SD_DAT0":(2,4.,40.),"SD_DAT0_CARD":(1,3.,40.)}
    inventory=[]
    for net,(num,load,target) in criteria.items():
        pads=[p for p in d["p"] if p["n"]==net]
        wires=[t for t in d["t"] if t["n"]==net]
        vias=[v for v in d["v"] if v["n"]==net]
        conductors=[p for p in pads if p["ref"].startswith("U")]
        require(len(conductors)==num,(net,conductors))
        surface=sum(p["size"][0]*p["size"][1] for p in pads)
        plate=.00885419*4.4*surface/.203
        span=projection(pads)
        actual=sum(dist(t["a"],t["b"]) for t in wires)
        total=sum(dist(t["a"],t["b"])*cf(t["w"],t["l"]) for t in wires)
        # Open segments are a planning proxy only. Do not award a route
        # result from a short stub when other tracks are still missing.
        missing=max(0.,1.5*span-actual) if opens[net] else 0.
        for factor,pin,v,probe in ((1,load,.6,0),(1.5,load,1.,0),(1.5,load*1.5,1.,10.),
                                   (2,load*2,1.,25.)):
            route=factor*(total+missing*cf(.2,2)+plate)+v*(len(vias)+opens[net])
            active=pin*num+1.02*{"INPUT_MON":16.,"SD_PERMISSION":27.,"SENSOR_ENABLE":33.}.get(net,0.)
            summed=route+active+probe
            inventory.append(dict(net=net,opens=opens[net],pin_count=num,pads=len(pads),via_count=len(vias),
              tracks=len(wires),copper_mm=actual,MST_mm=span,open_allowance_mm=missing,
              track_pF=total,pad_plate_pF=plate,fringe_ratio=factor,via_pF=v,
              wire_budget_pF=route,per_pin_pF=pin,active_pF=active,probe_pF=probe,
              per_node_pF=summed,screen_pF=target,spare_pF=target-summed))
    save("copper",inventory,write)
    # Also screen the external capacitance actually presented to U805.
    # The generic pin screen above intentionally includes the driving pin.
    # Model U803 and U807 independently rather than assuming equal loads.
    driven=[]
    for net,data,a in (("SD_CLOCK_REQ",(5.,1.6),15.),("SD_CLEAR_N",(5.,0.),15.)):
        for row in inventory:
            if row["net"]!=net:
                continue
            for load in (1.,1.5,2.):
                c=row["wire_budget_pF"]+row["probe_pF"]+load*sum(data)
                driven.append(dict(net=net,fringe_ratio=row["fringe_ratio"],
                     route_pF=row["wire_budget_pF"],probe_pF=row["probe_pF"],
                     U803_pF=load*data[0],U807_pF=load*data[1],external_pF=c,
                     target_pF=a,allowance_pF=a-c))
    save("clock-load",driven,write)
    require(min(r["allowance_pF"] for r in driven if r["fringe_ratio"]==1.5 and
        not r["probe_pF"] and r["U803_pF"]==5.)>0 and min(r["allowance_pF"] for r in driven)<0,
        "U805 external load and adverse controls")
    return inventory

def coupling(d,inventory,write):
    import shapely as sh
    from shapely.geometry import LineString
    # Data from the actual zone fills. The two inner reference planes serve
    # both the adjacent outer and buried layers. Do not credit split planes.
    ground={j:sh.union_all([sh.Polygon(poly).buffer(0) for z in d["z"]
                     if z["n"]=="GND" and z["l"]==j and not z["keep"]
                     for poly in z["fill"] if len(poly)>2]) for j in (1,4)}
    for plane in ground.values():
        sh.prepare(plane)
    # Pairwise screen on the same layer. A via pair, a crossed trace or a land
    # may also couple. Include the minimum distance even without parallel run.
    sensitive=set(("INPUT_MON","SD_REF","CARD_MON","SD_BUS_ON","SD_SWITCH_ON",
            "/Storage/SD_Interlock/INPUT_MON_MID","/Storage/SD_Interlock/SD_REF_MID","/Storage/SD_Interlock/MON_RETURN",
            "SD_CLK","SD_CLK_MCU","SD_CLK_LINK","SD_CLOCK_REQ","SD_CLEAR_N","SD_GATE_DROP","SD_CARD_TRIP",
            "SD_POWER_EN","SD_PERMISSION","SD_PERMIT_SRC","GPS_EN","SUP_RESET_RAW","ESP_EN","RUN","RUN_OK","RUN_SENSE","RUN_DIV",
            "SENSOR_ENABLE","SENSOR_GOOD","SUP_RESET_DELAY","SD_CMD","SD_DAT0","SD_CMD_CARD","SD_DAT0_CARD","3V3_FB_ADJ","3V3_RT"))
    omit={"GND",""}
    geometry=[LineString([t["a"],t["b"]]) for t in d["t"]]
    candidates=sh.STRtree(geometry)
    opens=open_counts()
    coverage=[]
    coupled=[]
    for net in sorted(sensitive):
        length=0.
        missing=0.
        nominal=.0
        connected=0
        vias=[v["xy"] for v in d["v"] if v["n"]==net]
        landings=sh.union_all([sh.Point(a).buffer(.50) for a in vias])
        away=0.
        returns=[v["xy"] for v in d["v"] if v["n"]=="GND"]
        longest=max((min(dist(a,b) for b in returns) for a in vias),default=0.)
        contacts=[p for p in d["p"] if p["n"]==net]
        min_gap=1e9
        closest=""
        pairs=defaultdict(list)
        for i,t in enumerate(d["t"]):
            if t["n"]!=net:
                continue
            layer=t["l"]
            g=geometry[i]
            plane=ground[1 if layer<3 else 4]
            length+=g.length
            uncovered=g.difference(plane)
            missing+=uncovered.length
            away+=uncovered.difference(landings).length
            nominal+=cf(t["w"],layer)*g.length
            h,thick=(.203,.070) if layer in (0,5) else (.160,.035)
            # Thin round-wire image approximation. Ignore shielded other
            # layers. Report only longitudinal overlap for this estimate.
            for k in candidates.query(g,predicate="dwithin",distance=2.):
                j=int(k)
                u=d["t"][j]
                if u["l"]!=layer or u["n"] in omit or u["n"]==net:
                    continue
                measured=g.distance(geometry[j])
                gap=measured-.5*(t["w"]+u["w"])
                if (gap,u["n"])<(min_gap,closest):
                    min_gap,closest=gap,u["n"]
                delta=[(b-a)/g.length for a,b in zip(t["a"],t["b"])]
                angle=sum((b-a)*m/geometry[j].length for a,b,m in zip(u["a"],u["b"],delta))
                if abs(angle)<.9999 or measured<=0:
                    continue
                p=sorted(sum((b-a)*m for a,b,m in zip(t["a"],u[key],delta)) for key in ("a","b"))
                overlap=max(0.,min(g.length,p[1])-max(0.,p[0]))
                if overlap<.001:
                    continue
                # The image line is 2h farther from the real wire. Fit
                # self potential with the smaller transverse dimension.
                a=min(.9*h,t["w"]*.25+thick*.25)
                q=log(hypot(measured,2*h)/measured)/log(2*h/a)
                cm=cf(t["w"],layer)*overlap*q/(1-q*q)
                pairs[u["n"],layer].append((cm,gap,overlap,t["a"],t["b"]))
        for p in contacts:
            connected+=int(ground[1 if p["l"][0]<3 else 4].intersects(sh.Point(p["xy"])))
        coverage.append(dict(net=net,opens=opens[net],routed_mm=length,
            pads=len(contacts),pads_over_GND=connected,trace_C_pF=nominal,
            missing_centerline_GND_mm=missing,nearest_trace=closest,
            gap_mm=min_gap if closest else "",via_count=len(vias),longest_nearest_GND_via_mm=longest,
            gap_beyond_0p5mm_via_mm=away,verified_continuity=False))
        for (neighbor,layer),lines in sorted(pairs.items()):
            cap=sum(x[0] for x in lines)
            critical=max(lines)
            kick=3460*cap/(10+cap)
            coupled.append(dict(net=net,opens=opens[net],neighbor=neighbor,layer=layer,
                   parallel_mm=sum(x[2] for x in lines),minimum_gap_mm=min(x[1] for x in lines),
                   worst_a_mm=critical[3],worst_b_mm=critical[4],
                   image_proxy_pF=cap,step3p46_into10pF_mV=kick,
                   comparator_allowance3_mV=3.-kick if net in ("INPUT_MON","CARD_MON","SD_REF") else ""))
    save("reference",coverage,write)
    save("parallel",coupled,write)
    return coverage,coupled


def budget(records,write):
    # Connector side capacitance of the card is additional to every
    # on-board pad. Add D801 separately from its copper land.
    cases=[]
    for lines in (("SD_CLK_MCU","SD_CLK_LINK","SD_CLK"),("SD_CMD","SD_CMD_CARD"),
                  ("SD_DAT0","SD_DAT0_CARD"),("CORE_RAILS_GOOD","CORE_GOOD_MCU")):
        for index in range(4):
            group=[[d for d in records if d["net"]==n][index] for n in lines]
            for cap in (0.,5.,10.,15.):
                pg=lines[0].startswith("CORE")
                deck=sum(r["per_node_pF"] for r in group)
                esd=0. if pg else .5
                total=deck+cap+esd
                limit=250. if pg else 40.
                cases.append(dict(nets=" ".join(lines),open=sum(r["opens"] for r in group),
                   case=index,estimated_board_pF=deck,diode_pF=esd,
                   extra_or_card_pF=cap,total_pF=total,limit_pF=limit,
                   slack_pF=limit-total,remaining_after_esd_pF=limit-deck-esd))
    save("loads",cases,write)


def sensor(pairs,write):
    # SD edge next to U904A output. Confirm its *actual* anti-alias branch
    # before converting charge to the single-edge ADC disturbance.
    from xml.etree.ElementTree import parse
    tree=parse(BASE.parent/"checks/native.xml")
    nets={n.get("name"):{a.get("ref")+"."+a.get("pin") for a in n.iter("node")} for n in tree.iter("net")}
    values={c.get("ref"):c.findtext("value").split()[0] for c in tree.iter("comp") if c.findtext("value")}
    require(nets["AUX3_AMP"]=={"R933.1","R935.1","U904.1"} and
            nets["ADC_AUX3"]=={"C933.1","R935.2","U905.6"} and "C933.2" in nets["GND"] and
            values["C933"]=="4.7n" and values["R935"]=="100R","AUX3 output filter")
    current=sum(r["image_proxy_pF"] for r in pairs if r["neighbor"]=="AUX3_AMP" and
                r["net"]=="SD_DAT0_CARD")
    records=[]
    for (version,cap),fraction,amplifier,edge,mhz,factor in product(
             (("stage66",.1071655781),("native",current)),(.8,1.),(5.,50.,500.),(.5,1.,3.),(10.,20.),(1.,2.,5.)):
        q=3.46*cap*factor
        injected=q/(4700.*fraction)
        amp_step=q/(10.+cap*factor)
        # A rectified train at one full positive charge per clock is an
        # intentionally hostile control. Linear coupling alternates sign.
        drift=q*mhz*1e-6*amplifier
        records.append(dict(version=version,proxy_pF=cap,geometry_factor=factor,
                 C933_factor=fraction,driver_ohm=amplifier,edge_ns=edge,
                 SD_clock_MHz=mhz,charge_pC=q,edge_peak_mA=q/edge,
                 unfiltered_10pF_mV=1e3*amp_step,ADC_one_edge_mV=1e3*injected,
                 equivalent_sensor_mV=1e3*injected*(1.e6+4020.)/(4020.*181.),
                 rectified_mV=1e3*drift,tau_ns=(amplifier+100*1.033)*4.7*fraction))
    save("sensor-coupling",records,write)
    print("Parallel DAT0 to AUX3 estimate pF",current,"verify actual calibration and aliases")


def guard(d,write):
    pads=[p for p in d["p"] if p["ref"]=="U804"]
    require(len(pads)==8,"dual comparator")
    rows=[]
    for ref in (q for q in pads if q["n"]=="SD_REF"):
        for p in pads:
            span=dist(p["xy"],ref["xy"])
            if span<.1 or span>1.28:continue
            require(abs(span-1.27)<.001 and p["l"]==ref["l"]==[5],"U804 neighbors")
            w,length=sorted(ref["size"])
            require(sorted(p["size"])==[w,length],"U804 land geometry")
            # End-to-end ground guards and a neighboring plane are not
            # interchangeable. Give the thin track no shielding credit.
            h=.203
            r=min(.9*h,(w+.070)*.25)
            q=log(hypot(span,2*h)/span)/log(2*h/r)
            cap=cf(w,5)*length*q/(1-q*q)
            x=.5*(p["xy"][0]+ref["xy"][0])
            y=p["xy"][1]
            # Actual guard coverage over the adjacent pad length. A
            # dedicated centered segment is required on both output pairs.
            guarded=[(min(max(t["a"][1],t["b"][1]),y+length/2)-
                      max(min(t["a"][1],t["b"][1]),y-length/2),t["w"])
                     for t in d["t"] if t["l"]==5 and t["n"]=="GND"
                     and all(abs(t[k][0]-x)<1.e-6 for k in ("a","b"))]
            span_guard,width=max(guarded+[(0.,0.)])
            rows.append(dict(guard_mm=width,overlap_mm=span_guard,neighbor=p["n"],width_mm=w,length_mm=length,pitch_mm=span,
                             height_mm=h,radius_mm=r,unshielded_fF=cap*1.e3))
    require({r["neighbor"] for r in rows}=={"SD_BUS_ON","CORE_RAILS_GOOD","INPUT_MON","CARD_MON"},
                "adjacent pads of U804")
    save("comparator-pads",rows,write)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    d=native()
    guard(d,args.write)
    rows=inventory(d,args.write)
    coverage,pairs=coupling(d,rows,args.write)
    budget(rows,args.write)
    sensor(pairs,args.write)
    print("Copper estimates",len(rows),"nets checked",len(coverage),"parallel pairs",len(pairs))
    print("Require routed validation, actual loads and powered measurement. HOLD.")


if __name__=="__main__":
    main()
