"""Measure both output loops on actual Gerber copper, including the shifted return.

Independent sensitivity. Sheet current only, no current through dielectric,
no mutual inductance, no relief from other planes. Currents at the copper
electrodes are spread over a finite area. Mesh values are estimates.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path
import json
import math
import os
import subprocess
import sys
from zipfile import ZipFile
import numpy as np
import shapely as sh
from gerbonara import GerberFile
from results import HOME,BASE,read,table,require,output
sys.path.insert(0,str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape

work=Path(sys.argv[1]).resolve()
solver=work/"sheet"
subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",HOME/"tools/sheet.cpp","-o",solver],check=True)
def mesh(mask,open_circuit=False):
    v=np.pad(mask,1)
    a=subprocess.run([solver,str(v.shape[1]),str(v.shape[0])],input=v.tobytes(),capture_output=True)
    if open_circuit:
        require(a.returncode==2 and a.stderr.strip()==b"open electrode","split-plane control")
        return
    require(a.returncode==0,a.stderr)
    r,flux,cells,its=a.stdout.split()
    return float(r),float(flux),int(cells),int(its)
for w,h in ((42,60),(180,8),(17,6)):
    test=np.ones((h,w),dtype=np.uint8)
    test[:,0]=2
    test[:,-1]=3
    r,flux,_,_=mesh(test)
    require(abs(r-(w-1)/h)<1.e-8 and abs(flux-1/h)<1.e-8,"exact strip")
    test[:,w//2]=0
    mesh(test,True)

def net(t):
    return (t.attrs.get(".N") or [""])[0] if isinstance(t.attrs,dict) else ""
def pad(t):
    return ".".join(t.attrs.get(".P",[])[:2]) if isinstance(t.attrs,dict) else ""
def artwork(rev):
    old=rev=="E911"
    geo=json.loads((work/("E911.json" if old else "geometry.json")).read_text())
    with ZipFile((BASE if old else HOME)/"checks/plots-HOLD.zip") as z:
        def readback(ext):
            member,=[k for k in z.namelist() if k.endswith(ext)]
            objects=GerberFile.from_string(z.read(member).decode()).objects
            require(all(t.polarity_dark for t in objects),"inspect polarity")
            return objects
        F,G=readback(".gtl"),readback(".g1")
    pads={pad(t):t for t in F if pad(t)}
    def contact(name,size):
        t=pads[name]
        x,y=t.x,t.y
        dx,dy=size
        c=sh.box(x-dx,y-dy,x+dx,y+dy)
        require(object_shape(t).covers(c),name)
        return c
    # Zipped plane is a set of positive regions. Select the single region
    # crossing the relevant ground barrels and include the physical annuli.
    plane,=[s for s in (object_shape(t) for t in G if type(t).__name__=="Region") if s.area>5000]
    clip=sh.box(41,-43,70,-20)
    region=plane.intersection(clip)
    def union(film,signal,box):
        return sh.union_all([object_shape(t).intersection(box)for t in film if net(t)==signal])
    ids=("C127","C128")
    actual={(v["xy"][0],-v["xy"][1]):v for v in geo["v"] if clip.contains(sh.Point(v["xy"][0],-v["xy"][1]))}
    lands={(f.x,f.y):f for f in G if type(f).__name__=="Flash" and clip.contains(sh.Point(f.x,f.y))}
    holes=[]
    rods=[(46.35,-24.50),(47.65,-24.50),(46.35,-28.50),(47.65,-28.50)]
    taps=[(60.475,-38.),(65.475,-38.) if old else (63.62,-38.10)]
    for xy in rods+taps:
        v=actual[xy]
        require(v["d"]==(.2 if xy in rods else .30) and v["n"]==net(lands[xy])=="GND" and
                region.covers(sh.Point(xy).buffer(v["d"]/2)),(rev,xy))
    # Other drill holes interrupt sheets even with copper on the annulus.
    for xy,v in actual.items():
        if xy not in rods+taps:holes.append(sh.Point(xy).buffer(v["d"]/2))
    void=sh.union_all(holes)
    via=[sh.Point(xy).buffer(.15) for xy in taps]
    ep=sh.union_all([sh.Point(xy).buffer(.10) for xy in rods])
    loc=sh.box(53,-40,69,-25)
    gnd=sh.box(57.8,-40,67,-36)
    plus=union(F,"5V_SOURCE",loc).difference(void)
    minus=union(F,"GND",gnd).difference(void)
    plane=region.union(union(G,"GND",clip)).difference(void)
    require(all(plus.covers(contact(ref+".1",(.13,.78))) and minus.covers(contact(ref+".2",(.13,.78)))
                for ref in ids),"TDK film electrodes")
    require(all(minus.buffer(-.025).covers(v) and plane.buffer(-.025).covers(v) for v in via),
            "annulus and plane connection")
    def loops():
        for key,film,points in (
            ("out",plus,[contact("L121.2",(.60,1.25))]+[contact(r+".1",(.13,.78))for r in ids]),
            ("L2",plane,[ep]+via)):
            for i,j in combinations(range(3),2):
                yield key+str(i)+str(j),film,points[i],points[j]
        for r,v in zip(ids,via):yield r,minus,contact(r+".2",(.13,.78)),v
        if not old:
            # Transfer resistances of the current split and link relative
            # to L121.2. A small spot at the tee is the trunk observer.
            nodes=[contact("L121.2",(.60,1.25)),contact("C127.1",(.13,.78)),
                   contact("C128.1",(.13,.78)),contact("R128.1",(.3,.5)),
                   sh.box(65.4,-33.95,65.6,-33.75),sh.box(61.46,-35.8,61.66,-35.6)]
            for i,j in combinations(range(6),2):
                if j>=3:yield "out"+str(i)+str(j),plus,nodes[i],nodes[j]
    return list(loops())
def raster(job):
    rev,row,h,etch,offset=job
    name,film,drive,sink=row
    if etch:film=film.buffer(-etch,quad_segs=4)
    x0,y0,x1,y1=film.bounds
    x=np.arange(x0+h*(.5+offset),x1,h)
    y=np.arange(y0+h*(.5+offset),y1,h)[:,None]
    def mask(s):
        sh.prepare(s)
        return sh.contains_xy(s,x,y)
    copper=mask(film).astype(np.uint8)
    a=mask(drive)
    b=mask(sink)
    require(np.all(copper[a]) and np.all(copper[b]) and not np.any(a&b) and min(a.sum(),b.sum())>0,name)
    copper[a]=2
    copper[b]=3
    return (copper,rev,name,h,etch,offset)
def profile(args):
    copper,rev,name,h,etch,offset=args
    r,f,n,k=mesh(copper)
    return dict(revision=rev,segment=name,pitch_mm=h,etch_each_mm=etch,offset=offset,squares=r,
                peak_cell_fraction=f,cells=n,iterations=k)

if __name__=="__main__":
    jobs=[]
    for rev in ("E911","E912"):
        faces=artwork(rev)
        for h,etch,offset in ((.1,0,0),(.070,0,.18),(.05,0,0),(.05,.025,.08),(.04,.025,0)):
            jobs.extend((rev,row,h,etch,offset) for row in faces)
    with ThreadPoolExecutor(min(4,int(os.getenv("JOBS",2)))) as pool:
        # GEOS preparation mutates geometry. Rasterize sequentially and give
        # only independent byte arrays to concurrent numerical solvers.
        rows=list(pool.map(profile,map(raster,jobs)))
    table("checks/power/TDK-sheet.csv",rows)
    transfer=[r for r in rows if r["segment"].startswith("out") and r["segment"][-1] in "345"]
    require(len(transfer)==60 and len(rows)==140,"trunk and tap coverage")
    for row in transfer:require(row["revision"]=="E912","trunk split")

    def resistance(items):
        # 20 um barrel plating. Treat one of the four EP vias as carrying the
        # whole path current for this vertical contribution. Do not use the
        # 1.6 mm board thickness as the drop to L2. Other planes give no credit.
        for idx in range(0,len(items),8):
            rr=items[idx:idx+8]
            group=rr[0]
            rev=group["revision"]
            q={v["segment"]:float(v["squares"]) for v in rr}
            require(len(q)==8,"path group")
            t=group["etch_each_mm"]
            for tag,temp,F,I,z in (("cold",-40,.07,.035,.2555),("nominal",20,.07,.035,.2555),
                                     ("hot",125,.06,.03,.26)):
                rho=.01724*(1+.00393*(temp-20))
                layer=rho/F
                plane=rho/I
                ep=rho*z/(math.pi*.20*.020)
                via=rho*z/(math.pi*.30*.020)
                commonF=.5*(q["out01"]+q["out02"]-q["out12"])*layer
                commonG=.5*(q["L201"]+q["L202"]-q["L212"])*plane+ep
                for i,chip in enumerate(("C127","C128"),1):
                    forward=q[f"out0{i}"]*layer
                    bridge=q[chip]*layer
                    ground=q[f"L20{i}"]*plane
                    tot=forward+bridge+ground+ep+via
                    require(0<commonG<ground+ep and 0<commonF<forward,"common path")
                    yield dict(revision=rev,pitch_mm=group["pitch_mm"],etch_each_mm=t,condition=tag,
                               ref=chip,temp_C=temp,top_um=round(F*1000),plane_um=round(I*1000),
                               out_mOhm=forward,return_land_mOhm=bridge,plane_mOhm=ground,
                               barrel_mOhm=via+ep,loop_mOhm=tot,shared_forward_mOhm=commonF,
                               shared_return_mOhm=commonG,resistive_930mA_mV=.93*tot,
                               one_cap_460mArms_mW=.46**2*tot)
    stats=list(resistance([r for r in rows if r not in transfer]))
    table("checks/power/TDK-loops.csv",stats)
    def get(key,r,tag,m,etch):
        a,=[t for t in stats if (t["revision"],t["ref"],t["condition"],t["pitch_mm"],t["etch_each_mm"])==(key,r,tag,m,etch)]
        return a["loop_mOhm"]
    pair=("C127","C128")
    nom={key:{r:get(key,r,"nominal",.05,0.) for r in pair} for key in ("E911","E912")}
    worst={r:max(a["loop_mOhm"] for a in stats if a["revision"]=="E912" and a["ref"]==r) for r in pair}
    delta=max(abs(1-get(k,r,t,.05,.025)/get(k,r,t,.04,.025)) for r in pair
              for k in ("E911","E912") for t in ("cold","nominal","hot"))
    require(delta<.04 and max(worst.values())<8.5 and all(nom["E912"][r]<nom["E911"][r] for r in pair),
            ("loop screen",delta,nom,worst))
    report=dict(nominal_mOhm=nom,worst_screen_mOhm=worst,largest_etched_mesh_delta_fraction=delta,
                solves=len(rows),controls="Three exact strips and three open strips",
                limitation="Cropped L2 only. Excludes solder, component impedance, via transition and EP spreading beyond barrels. Model only.")
    output("checks/power/TDK-loops.json",report)
    print(report)
