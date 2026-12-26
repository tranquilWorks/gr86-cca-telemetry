"""Bound E920 common impedance from native filled copper and plated barrels.

The local plane estimate uses a quasi-static sheet inductance for the two
sides of each nearest ground plane. It is deliberately separate from the
DC matrix and does not claim a field extraction or known return currents.
"""
import argparse
from itertools import product
from math import dist,log,pi
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np
from shapely.geometry import box
from board_readback import native, E, open_counts
from report import table,require
sys.path.insert(0,str(E/"design"))
from foil import mesh,solve,STACKS


SOURCES="R153.1 C155.1 C156.1 C157.1 C158.1 R155.1 C179.1 R157.1 C170.1".split()
REMOTE="C201.1 C204.1 C801.1 U201.2 U202.1 U202.4 U801.1 R814.1 U804.8 U803.5 U805.5 U1402.5 U1402.6 U1403.5 U807.5 U808.5 U809.5 U406.5 U1404.1 R508.1".split()


def plane(edges,d,net):
    # Conductance of a square is thickness / rho in the DC model.
    # For longitudinal current with a nearby return plane replace each
    # square by µ0 h. In nH and mm, µ0 = 0.4π. Use plane center distances.
    # Approximate barrel self terms relative to nearby ground returns.
    z=STACKS['7628B']
    rho=.01724*(1+.00393*(125-20))
    copper=edges.copy()
    via=[v for v in d["v"] if v["n"]==net]
    require(not any(max(p["drill"]) for p in d["p"] if p["n"]==net),"PTH on AC route")
    returns=[v["xy"] for v in d["v"] if v["n"]=="GND"]
    seq=(0,2,3,5)
    a=0
    for v in via:
        radius=.5*v["d"]
        sep=min(dist(v["xy"],p) for p in returns)
        for first,last in zip(seq,seq[1:]):
            length=z[last]-z[first]
            ref=pi*v["d"]*.020/(rho*length)
            require(abs(copper["g"][a]-ref)<1.e-9,"via order")
            copper["g"][a]=1/(.2*length*log(2*max(2.,sep)/radius))
            a+=1
    value=copper["g"][a:]
    count=0
    for thick,h in ((.060,z[1]-z[0]),(.060*.5*(30/35),z[2]-z[1])):
        mask=np.abs(value-thick/rho)<1.e-9
        count+=int(mask.sum())
        value[mask]=1/(.4*pi*h)
    require(count==len(value),"layer assignment")
    return copper


def matrices(solver,d,groups):
    data=[]
    for net,src,nodes,h,ac,clip in groups:
        print("Reading",net,src,len(nodes),h,flush=True)
        n,edges=mesh(d,net,src,nodes,h=h,track_width=.80,clip=box(*clip) if clip else None)
        R,proof=solve(solver,n,edges,len(nodes))
        L,mag=solve(solver,n,plane(edges,d,net),len(nodes)) if ac else (None,None)
        for i,j in product(range(len(nodes)),repeat=2):
            # Average reciprocal entries only after the solver's independent
            # residual and reciprocity tests. One-way error stays visible.
            data.append(dict(net=net,source=src,port1=nodes[i],port2=nodes[j],mesh_mm=h,
                nodes=n,edges=len(edges),mOhm=.5*(R[i,j]+R[j,i]),
                sheet_nH=.5*(L[i,j]+L[j,i]) if ac else "",
                reciprocal_uOhm=1000*abs(R[i,j]-R[j,i]),
                reciprocal_pH=1000*abs(L[i,j]-L[j,i]) if ac else "",
                max_iterations=int(max(proof[:,0])),max_sheet_iterations=int(max(mag[:,0])) if ac else "",
                clip_mm=" ".join(str(v) for v in clip) if clip else ""))
    return data


def analysis(solver,d,write,ground=False):
    opens=open_counts()
    if ground:
        groups=[
          ("GND","U151.5","U151.3 U151.4 U151.17 R156.2 R174.1 C155.2 C156.2 C157.2 C179.2".split(),.08,False,(13,-3,58,30)),
          ("GND","C162.2","U405.2 C408.2 C411.2".split(),.08,False,(29,-12,61,20)),
          ("GND","U804.4","R821.2 R815.2 R817.2 J801.6 U801.2 C801.2".split(),.075,False,(67,50,102,78)),
          ("GND","U151.5","U151.3 U151.4 U151.17 R156.2 R174.1 C201.2 C204.2 C801.2 J801.6 U804.4 R821.2 R815.2 R817.2 U201.1 U202.2 U801.2 U803.2 U805.2 U1402.2 U1403.3 U807.2 U808.3 U809.3 U406.2 U1404.2 U802.7 R826.2 R808.2 R509.2 R1406.2".split(),
           .100,False,(10,-8,100,79))]
        table("return-mesh",matrices(solver,d,groups),write)
        return
    groups=[
        ("3V3_SOURCE","L151.2",SOURCES,.05,True,None),
        ("3V3_SOURCE","L151.2",SOURCES,.04,True,None),
        ("3V3_SERIES","R153.2",["R177.1"],.04,True,None),
        ("3V3_VIN","U152.9","U151.1 U151.2 U151.16 C175.1 C151.1 C152.1 R415.1 C162.1".split(),.04,False,None),
        ("GPS_VIN","R415.2",["U405.1","C408.1","C411.1"],.04,False,None),
        ("C175_RETURN","C175.2",["R176.1"],.04,False,None)]
    # The probes must be connected even if other branches are pending.
    # An unrelated opening remains a release blocker in the native DRC.
    print("DRC gaps",dict(opens))
    groups.append(("SD_3V3","U801.6",["J801.4","C803.1","R816.1"],.05,True,None))
    groups.append(("+3V3","R177.2",REMOTE,.05,True,None))
    data=matrices(solver,d,groups)
    table("source-mesh",data,write)
    for row in data:
        if row["port1"]==row["port2"] and row["port1"] in ("R153.1","R177.1","U151.1","J801.4"):
            print(row["port1"],"mΩ",row["mOhm"],"nH proxy",row["sheet_nH"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--ground",action="store_true")
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/"foil"
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(E/"design/foil.cpp"),
                        "-o",str(exe)],check=True)
        analysis(exe,native(),args.write,args.ground)


if __name__=="__main__":
    main()
