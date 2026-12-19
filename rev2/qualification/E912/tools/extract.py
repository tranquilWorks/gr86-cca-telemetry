"""Reuse the sealed solvers with the new six-layer board, pad locations and plotted section lengths."""
import collections
import csv
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
from results import HOME,BASE,read,require,table,output,sha
sys.path.insert(0,str(HOME.parent))
import rails

def load(work):
    data=json.loads((work/"evidence/board.json").read_text())
    geo=json.loads((work/"geometry.json").read_text())
    for name in ("v","t"):
        require(geo[name]==data[name],name)
    # rails.network uses four track layers indexed into a physical six-layer stack.
    copper=(0,2,3,5)
    rails.reference={"p":[dict(p,l=[copper.index(k) for k in p["l"] if k in copper]) for p in data["p"]]}
    return geo,data

def reuse(work):
    os.environ["OMP_NUM_THREADS"]=os.environ.get("JOBS","6")
    os.environ["PYTHONPATH"]=str(HOME.parent)
    out=work/"readback"
    for f in ("supply","signal_sweep","transients"):
        s=(HOME.parent/(f+".py")).read_text().replace("E8","E912").replace("E7","E8").replace(".1505 if ver=='E8' else .3505",".3505")
        if f=="supply":
            s=s.replace("import port\n","import port\nfrom extract import load\n").replace(
                "        geo=json.loads((work/fn).read_text())","        geo=json.loads((work/fn).read_text())\n        if label=='E912':load(work.parent)")
        (out/(f+".py")).write_text(s)
    (out/"modes.cpp").write_bytes((HOME.parent/"modes.cpp").read_bytes())
    for f in ("signal_sweep","transients","supply"):
        launch="import sys,runpy;sys.path[:0]=sys.argv[1:3];sys.argv=sys.argv[3:];runpy.run_path(sys.argv[0],run_name='__main__')"
        subprocess.run([os.environ["CAM"],"-c",launch,HOME/"tools",HOME.parent,out/(f+".py"),out],check=True)
    for name in ("parallel","modes","steps","sensor","heat"):
        rows=read(out/(name+".csv"))
        if name=="sensor":
            require(len(rows)==1536 and all(r["in_window"]=="True" and 4.9<=float(r["lo_V"])<=float(r["hi_V"])<=5.1 for r in rows),name)
            for row in rows:
                if row["version"]=="E912":
                    row["version"]="E911_components_on_E912_copper"
        table("checks/lines/"+name+".csv",rows)
    table("checks/lines/usb-pour.csv",read(out/"results/usb-pour.csv"))

def coupon(work):
    import math
    decks={}
    tasks=[]
    # L4 width and gap, L6 width and gap in mm. Includes the review trial
    # on explicitly assumed 203 and 200 um L4 reference geometries.
    specs=[
        ("E912",.160,.035,.574,.15,.23,.21,.23,4.6),
        ("7628B",.150,.030,.624,.15,.23,.21,.23,4.6),
        ("trial203",.203,.030,.518,.18,.20,.21,.23,4.4),
        ("trial200",.200,.030,.524,.18,.20,.21,.23,4.6)]
    for stack,h4,t4,back,w4,g4,w6,g6,dk4 in specs:
        for layer,w,g,h,t,er in [("L4",w4,g4,h4,t4,dk4),("L6",w6,g6,.203,.070,4.4),("launch",.22,.23,.203,.070,4.4)]:
            for lid,side,d in itertools.product(([back,back+t4+h4,1.2] if layer=="L4" else [1.2]),[.3505,1.],[-.10,-.05,0,.05,.10]):
                for mesh in ((1,2,3) if d==0. else (2,)):
                    params=(int(layer=="L4"),mesh,w*(1-d),g+w*d,h*(1+d),t*(1-d),er-d*2,side,lid)
                    j=decks.setdefault(params,len(decks))
                    tasks.append((j,stack,layer,d,params))
    raw="".join(" ".join(map(str,[j,*params]))+"\n" for params,j in decks.items())
    vals=subprocess.check_output([work/"readback/modes"],input=raw,text=True)
    readings={int(r["id"]):r for r in csv.DictReader(io.StringIO(vals))}
    require(len(readings)==len(decks),"mode solves")
    rows=[]
    for j,stack,layer,d,params in tasks:
        inner,mesh,w,g,h,t,er,side,lid=params
        require(w>0 and g>0 and h>0 and t>0 and abs(w+g-{"L4":.38,"L6":.44,"launch":.45}[layer])<1e-8,params)
        z=2*float(readings[j]["odd_ohm"])
        rows.append(dict(stack=stack,layer=layer,stress=d,mesh=mesh,width=w,gap=g,dielectric=h,copper=t,Dk=er,side=side,lid=lid,
                         differential_ohm=z,ps_mm=readings[j]["odd_ps_mm"],within_81_99=81<=z<=99))
    require(len(rows)==280,"coupon count")
    table("checks/lines/coupons.csv",rows)
    groups=[]
    for stack,layer in itertools.product([s[0] for s in specs],("L4","L6","launch")):
        z=[r for r in rows if r['stack']==stack and r['layer']==layer]
        typical=[r["differential_ohm"] for r in z if r["mesh"]==2 and r["stress"]==0]
        prod=[r["differential_ohm"] for r in z if r["mesh"]==2]
        require(len(prod)==(30 if layer=="L4" else 10),(stack,layer))
        other=[r["differential_ohm"] for r in z if r["mesh"]==3]
        groups.append(dict(stack=stack,layer=layer,nom_min=min(typical),nom_max=max(typical),
            max_mesh_change=max(abs(a-b) for a,b in zip(typical,other,strict=True)),tested=len(prod),
            min_ohm=min(prod),max_ohm=max(prod),misses=sum(not 81<=v<=99 for v in prod)))
    table("checks/lines/tolerance.csv",groups)
    print("Solved",len(rows),"coupon cases including nominal mesh challenges")

if __name__=="__main__":
    work=Path(sys.argv[1]).resolve()
    load(work)
    reuse(work)
    coupon(work)
