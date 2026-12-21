"""Native timing-island spans, reference coverage, exposure and return transfer."""
from argparse import ArgumentParser
from pathlib import Path
import sys
import json
from math import dist,hypot,log,pi
from itertools import product
from tempfile import TemporaryDirectory
from subprocess import run
from collections import defaultdict
import shapely as sh
from board_readback import native,E,open_counts
from report import require,table
from rail_mesh import matrices
sys.path.insert(0,str(E/"interlock"))
from copper import cf,projection
from foil import shape

CLOCK=("CLOCK_SET","CLOCK_OUT","3V3_SYNC","CLOCK_VIN","3V3_RT","3V3_FB_ADJ")
BUDGET={"CLOCK_OUT":5.,"3V3_SYNC":25.}
SW=("3V3_SW","3V3_BOOT","5V_SW","5V_BOOT")
PRIMARY={"CLOCK_SET","CLOCK_OUT","3V3_SYNC"}

def outputs(name,rows,write,pilot):
    if not pilot:
        table("sync-"+name,rows,write)


def signal(d,write,pilot=False):
    opened=defaultdict(int) if pilot else open_counts()
    planes={l:sh.union_all([shape(z["fill"]) for z in d["z"] if
                     z["n"]=="GND" and z["l"]==l and not z["keep"]]) for l in (1,4)}
    for plane in planes.values():
        sh.prepare(plane)
    part={p["ref"]+"."+p["num"]:p for p in d["p"] if p["num"]}
    pads=defaultdict(list)
    edges=defaultdict(list)
    vias=defaultdict(list)
    for key,row in part.items():
        if key.split(".")[0] in {"U156","R178","R179","R180","R181","R182","C176"}:
            require(row["l"]==[0],"timing island passives must be on the same side")
        if row["n"]:pads[row["n"]].append(row)
    for t in d["t"]:
        if t["n"]:edges[t["n"]].append((t,sh.LineString([t["a"],t["b"]])))
    for v in d["v"]:vias[v["n"]].append(v)
    spans=[]
    links=[]
    for name in CLOCK:
        wire=edges[name];lands=pads[name];trans=vias[name]
        require(wire and lands and not opened[name],"incomplete clock net "+name)
        physical=sum(g.length for t,g in wire)
        missing_plane=0.
        remote=0.
        landing=sh.union_all([sh.Point(v["xy"]).buffer(.5) for v in trans])
        for t,g in wire:
            miss=g.difference(planes[1 if t["l"]<=2 else 4])
            missing_plane+=miss.length
            remote+=miss.difference(landing).length
        active=10. if name=="3V3_SYNC" else 0.
        cap=sum(g.length*cf(t["w"],t["l"]) for t,g in wire)
        # Approximate ground-facing land capacitance using the projected
        # rectangular envelope. Cross with a 50% fringe increase.
        plate=.00885419*4.4*sum(p["size"][0]*p["size"][1] for p in lands)/.203
        estimate=1.5*(cap+plate)+len(trans)+active
        limit=BUDGET.get(name)
        spans.append(dict(net=name,opens=opened[name],parts=len(lands),min_span_mm=projection(lands),
             routed_mm=physical,vias=len(trans),layers=" ".join(map(str,sorted({t["l"] for t,_ in wire}))),
             missing_center_mm=missing_plane,no_plane_far_mm=remote,trace_pF=cap,pad_pF=plate,
             active_pF=active,fringe_high_pF=estimate,budget_pF=limit or "",
             spare_pF=limit-estimate if limit else "",spare_with_probe2_pF=limit-estimate-2. if limit else ""))
        for other in sorted((set(CLOCK)|set(SW)|{"AUX3","SD_CLK_MCU","CORE_RAILS_GOOD"})-{name}):
            gap=1e12
            total=0.
            overlap=0.
            facing=0.
            nearby=0
            for (t,g),(u,q) in product(wire,edges[other]):
                if t["l"]!=u["l"]:
                    if {t["l"],u["l"]}=={2,3} and g.distance(q)<.80:
                        facing+=g.buffer(t["w"]/2).intersection(q.buffer(u["w"]/2)).area
                    continue
                center=g.distance(q)
                gap=min(gap,center-(u["w"]+t["w"])/2.)
                if center>3. or center==0:continue
                nearby+=1
                delta=[(b-a)/g.length for a,b in zip(t["a"],t["b"])]
                parallel=sum((b-a)*m/q.length for a,b,m in zip(u["a"],u["b"],delta))
                if abs(parallel)<.9999:continue
                length=sorted(sum((b-a)*m for a,b,m in zip(t["a"],u[k],delta)) for k in ("a","b"))
                coupled=max(0.,min(g.length,length[1])-max(0.,length[0]))
                if coupled<=.001:continue
                overlap+=coupled
                h,b=(.203,.070) if t["l"] in (0,5) else (.160,.035)
                rad=min(.90*h,.25*(t["w"]+b))
                scale=log(hypot(center,2*h)/center)/log(2*h/rad)
                total+=cf(t["w"],t["l"])*coupled*scale/(1.-scale*scale)
            if gap==1e12 and facing==0:continue
            proxy=total+.00885419*4.6*facing/.60
            full=5.50 if other!="5V_SW" else 16.
            dv=full*1000.*proxy/(10.+proxy)
            q=proxy*full
            # Pair charge relative to the programmed SET current integrated
            # over the shortest period. Not an oscillator jitter prediction.
            fraction=100.*q/(.97/85.436*1.e3*(1000./700.))
            links.append(dict(net=name,neighbor=other,closest_gap_mm=gap if gap!=1e12 else "",
                 close_pairs=nearby,parallel_mm=overlap,overlap_mm2=facing,
                 estimate_pF=proxy,edge_pC=q,kick_mV_10pF=dv,
                 fraction_SET_pct=fraction if name=="CLOCK_SET" else "",
                 fast_FB_mV=full*1000.*proxy/(323.4+proxy) if name=="3V3_FB_ADJ" else ""))
    grounds=[]
    for first,last in (("C176.2","U156.2"),("R178.2","U156.2"),("R180.2","U151.10"),
                       ("C176.1","U156.5"),("R182.1","U156.5"),("R182.2","U151.7"),("R179.1","U156.6"),("R178.1","U156.3")):
        a,b=part[first],part[last]
        require(a["n"]==b["n"],(first,last))
        radii=sorted(dist(a["xy"],v["xy"]) for v in vias["GND"])
        grounds.append(dict(source=first,target=last,net=a["n"],direct_span_mm=dist(a["xy"],b["xy"]),
                closest_GND_via_mm=radii[0],second_GND_via_mm=radii[1]))
    outputs("span",spans,write,pilot)
    outputs("adjacent",links,write,pilot)
    outputs("local",grounds,write,pilot)
    print("Clock geometry",[(r["net"],round(r["routed_mm"],3),r["vias"],
         round(r["no_plane_far_mm"],4),round(r["fringe_high_pF"],3)) for r in spans])
    print("Parallel aggressors",[(r["net"],r["neighbor"],round(r["parallel_mm"],3),round(r["estimate_pF"],5))
          for r in links if r["estimate_pF"]>1.e-6])
    require(not any(r["spare_pF"]!="" and r["spare_pF"]<0 for r in spans),"pin load budget")


def refs(d,write,pilot=False):
    with TemporaryDirectory() as folder:
        exe=Path(folder)/"foil"
        run(["g++","-std=c++17","-O3","-ffp-contract=off",E/"design/foil.cpp","-o",exe],check=True)
        names="U151.15 U151.16 U156.2 U156.4 R178.2 R180.2 C176.2 C155.2 C156.2 C157.2 C151.2 C152.2".split()
        records=matrices(exe,d,[("GND","U151.10",names,.090,False,(17,-5,54,30))])
    values={(r["port1"],r["port2"]):r["mOhm"] for r in records}
    out=[]
    for pg,site,amplitude in product(("U151.15","U151.16"),names[7:],(.253,.6616,1.,1.25,3.18)):
        def drift(sense):
            return amplitude*(values[sense,site]-values[sense,pg])
        v=drift("U156.2")
        b=drift("R180.2")
        out.append(dict(pg=pg,site=site,current_A=amplitude,osc_mV=v,
                        divider_mV=b,SET_return_mV=drift("R178.2")-v,
                        bypass_return_mV=drift("C176.2")-v,
                        opposing20mV_margin=20.-1.1*(abs(v)+abs(b))))
    outputs("returns",out,write,pilot)
    print("Clock GND 20 mV budget spare for resistive term",min(r["opposing20mV_margin"] for r in out))
    require(min(r["opposing20mV_margin"] for r in out)>0.,"ground transfer")

if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--write",action="store_true")
    a.add_argument("--pilot",type=Path)
    a.add_argument("--signals-only",action="store_true")
    cfg=a.parse_args()
    require(not(cfg.write and (cfg.pilot or cfg.signals_only)),"cannot publish scratch estimates")
    d=json.loads(cfg.pilot.read_text()) if cfg.pilot else native()
    signal(d,cfg.write,bool(cfg.pilot))
    if not cfg.signals_only:
        refs(d,cfg.write,bool(cfg.pilot))
