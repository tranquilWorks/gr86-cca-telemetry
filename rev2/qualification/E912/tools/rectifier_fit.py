"""Reconstruct both diode anodes and the cathode window pattern independently
from the plotted layers. Coordinates are mm in board axes (Y down)."""
from pathlib import Path
from itertools import product
from collections import Counter
from math import dist
import json
import sys
from shapely import box, union_all
from shapely.affinity import rotate, translate, scale
from gerbonara import GerberFile
from results import HOME, BASE, read, require, fitted, output, table

sys.path.insert(0,str(HOME.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
from cam_geometry import object_shape
work=Path(sys.argv[1]).resolve()
parts,pins=fitted()
out=HOME/"checks/protection"
require(parts["D101"]["MPN"]=="SDT15150VP5-13D" and parts["D101"]["LCSC"]=="C7310058"
        and pins["D101"]=={"1":"REV_BLOCKED_12V","2":"FUSED_12V"} and
        parts["D1111"]["MPN"]=="S5JHE3_A/H","D101 identity")
for folder in ("assembly","assembly/fallback"):
    for file in ("CPL.csv","SMT.csv"):
        row,=[r for r in read(HOME/folder/file)if r["Designator"]=="D101"]
        require((row["Layer"],float(row["Mid X"][:-2]),float(row["Mid Y"][:-2]),float(row["Rotation"]))
                 ==("Top",23.4,-32.5,180.),"K on the right of the placed part")
origin=(23.4,32.5)
def block(x,y,w,h):
    x+=origin[0]
    y+=origin[1]
    return box(x-w/2,y-h/2,x+w/2,y+h/2)
# PowerDI-5 2026-02-06 p1. X2 from centreline to inner edge of K.
k=block(4.86/2-1.31,0,4.86,3.36)
guide=[block(-1.31-.852-.7,sign*.92,1.4,1.39) for sign in (-1,1)]
a=[block(-3.562+.74,sign*.92,1.48,1.43) for sign in (-1,1)]
tiles=[block(1.12+x,y,1.34,1.38)for x,y in product((-1.64,0,1.64),(-.84,.84))]
def same(found,expected):
    return len(found)==len(expected) and all(any(p.hausdorff_distance(q)<.00002 and
        p.symmetric_difference(q).area<.00015 for q in found) for p in expected)
def load(d,ext):
    return GerberFile.open(next(d.glob("*."+ext))).objects
def read_shape(o):
    return scale(object_shape(o),xfact=1,yfact=-1,origin=(0,0))
rows=[]
for version,project in (("9",work/"readback"),("10",work/"ten")):
    cu=load(project/"films","gtl")
    printed=load(project/("films" if version=="9" else "print"),"gtp")
    lands=[(o.attrs[".P"][1],read_shape(o)) for o in cu if isinstance(o.attrs,dict) and
           o.attrs.get(".P",("",))[0]=="D101" and o.polarity_dark]
    mask=[]
    for o in load(project/"films","gts"):
        p=read_shape(o)
        if any(p.intersects(x) for x in [*a,k]):
            require(o.polarity_dark,version)
            mask.append(p)
    st=[read_shape(o) for o in printed if o.attrs.get(".C",("",))[0]=="D101" and o.polarity_dark]
    require(same([q for i,q in lands if i=="1"],[k]) and same([q for i,q in lands if i=="2"],a)
        and len(lands)==3 and same(mask,[k,*a]) and same(st,[*a,*tiles]),("PowerDI5 artwork",version))
    require(not same([a[0]],a) and not same([k],a) and not same([k,*a],st),"missing lead / reversal / solid print")
    for pad,shape in (("K",k),("A1",a[0]),("A2",a[1])):
        apertures=[p for p in st if p.intersects(shape)]
        charge=union_all(apertures)
        ratio=charge.area/shape.area
        clearance=min(p.distance(q)for p in apertures for q in st if p is not q)
        web=min(shape.distance(q) for q in [k,*a] if q is not shape)
        area=min(p.area/(p.length*.12)for p in apertures)
        require((.67<=ratio<=.69 if pad=="K" else abs(1-ratio)<1e-6) and
                clearance>.2999 and web>.40999 and area>2.5 and charge.difference(shape.buffer(.0001)).is_empty,pad)
        rows.append(dict(plotter=version,terminal=pad,pin=1 if pad=="K" else 2,net=pins["D101"]["1" if pad=="K"else"2"],
            x_mm=shape.centroid.x,y_mm=shape.centroid.y,area_mm2=shape.area,mask_web_mm=web,
            window_count=len(apertures),paste_mm2=charge.area,coverage=ratio,stencil_dam_mm=clearance,
            volume_100um_mm3=charge.area*.10,volume_120um_mm3=charge.area*.12,min_area_ratio_120um=area))
table(out/"PowerDI5-film.csv",rows)

# Sweep case limits and outer contacts, then repeat with a shortened 0.5 mm
# solderable length. Do not infer guaranteed limits for typical E2 / D2.
fits=[]
for condition,shift,yaw,lead in (("stress",.15,1.5,.05),("build",.075,.5,.03)):
    for pad,land,direction,y,wspan in (("K",k,1,0,(1.70,1.88)),("A1",a[0],-1,-.92,(.80,.99)),
                                      ("A2",a[1],-1,.92,(.80,.99))):
        safe=land.buffer(-.05,join_style="mitre")
        reference=k if pad=="K" else guide[0 if pad=="A1" else 1]
        nominal=reference.buffer(-.05,join_style="mitre")
        control=[]
        samples=[]
        for E,length,b,dx,dy,angle,pitch in product((6.4,6.6),(.50,.65,.75,.95),wspan,
                (-shift,shift),(-shift,shift),(-yaw,yaw),(-lead,lead) if y else (0,)):
            p=block(direction*(E-length)*.5,y+pitch,length,b)
            u=translate(rotate(p,angle,origin=origin),dx,dy)
            overlap=u.intersection(safe)
            toe=safe.bounds[2]-u.bounds[2] if pad=="K" else u.bounds[0]-safe.bounds[0]
            side=min(safe.bounds[3]-u.bounds[3],u.bounds[1]-safe.bounds[1])
            control.append(nominal.intersection(u).area/p.area)
            samples.append((overlap.area,overlap.area/p.area,toe,side,min(u.distance(q)for q in [k,*a]if q is not land)))
        area,fraction,toe,side,isolation=map(min,zip(*samples))
        require(area>.30 and fraction>.70 and toe>0 and isolation>.20,(pad,area,fraction,toe,isolation))
        if condition=="build":
            if pad!="K":require(.94<min(control)<.96,"missed original underlap")
            require(fraction>.99999 and toe>.10 and side>0,(pad,fraction,toe,side))
        fits.append(dict(case=condition,translation_mm=shift,rotation_deg=yaw,pitch_error_each_mm=lead,
                         terminal=pad,poses=len(samples),min_exposed_mm2=area,min_contact_fraction=fraction,guide_min_contact=min(control),
                         min_toe_mm=toe,signed_side_mm=side,min_neighbor_distance_mm=isolation))
table(out/"PowerDI5-contacts.csv",fits)
# Tab centroid selected at 1.12 mm from land drawing. Vary independently
# of placement as a process sensitivity only. Check actual plated area,
# attachment, coplanarity and current sharing by X-ray and temperature.
overlap=[]
for dx,dy,angle,sx,sy in product((-.15,.15),(-.15,.15),(-1.5,1.5),(-.25,0,.25),(-.10,0,.10)):
    tab=translate(rotate(block(1.12+sx,sy,3.549,3.05),angle,origin=origin),dx,dy)
    wet=tab.intersection(k.buffer(-.05,join_style="mitre")).area/tab.area
    print_fraction=min(tab.intersection(translate(union_all(tiles),x,y)).area/tab.area
                       for x,y in product((-.05,.05),repeat=2))
    overlap.append((wet,print_fraction))
require(min(q[0] for q in overlap)>.92 and min(q[1]for q in overlap)>.52,"tab sensitivity")
baseline=json.loads((work/"E911.json").read_text())
board=json.loads((work/"geometry.json").read_text())
changes=[]
for net in ("FUSED_12V","REV_BLOCKED_12V","PROTECTED_12V","CAN_RX_MCU","PORT_FAULT_N","OIL_DVDT","OIL_OVP"):
    case=dict(net=net)
    for rev,obj in (("old",baseline),("new",board)):
        route=[t for t in obj["t"] if t["n"]==net]
        case[rev+"_mm"]=sum(dist(t["a"],t["b"])for t in route)
        case[rev+"_vias"]=sum(v["n"]==net for v in obj["v"])
        case[rev+"_segments"]=len(route)
        old=Counter((t["l"],tuple(t["a"]),tuple(t["b"]),t["w"])for t in baseline["t"]if t["n"]==net)
        if rev=="new":
            for t in route:
                if (t["l"],tuple(t["a"]),tuple(t["b"]),t["w"]) in old:continue
                x,y=[abs(u-v)for u,v in zip(t["a"],t["b"])]
                require(min(x,y,abs(x-y))<1e-5,("angle",t))
    rr=[r for r in read(HOME/"checks/runs.csv")if r["net"]==net]
    require(len(rr)==len(route) and abs(sum(float(r["mm"])for r in rr)-case["new_mm"])<.0001,net)
    case["plane_clearance_total_mm"]=sum(float(r["gap_mm"])for r in rr)
    # Centerline coverage by the local antipad is tested in sections.py.
    changes.append(case)
table(out/"PowerDI5-routes.csv",changes)
require(sum(row["new_vias"]-row["old_vias"] for row in changes)==0 and
        all(row["new_mm"]<row["old_mm"] for row in changes if row["net"] in ("CAN_RX_MCU","OIL_DVDT","OIL_OVP")),
        "route transfer")
# Worst branch with either anode carrying all current. No parallel
# path credit. Worst hot resistivity and manufacturing deductions.
fused=[t for t in board["t"]if t["n"]=="FUSED_12V"]
fork=(19.658,32.5)
require(len(fused)==3 and all(fork in (tuple(t["a"]),tuple(t["b"])) and t["l"]==0 for t in fused),"Y tap")
ends={tuple(q):t for t in fused for q in (t["a"],t["b"]) if tuple(q)!=fork}
require(set(ends)=={(15.275,32.5),(20.578,31.58),(20.578,33.42)},"both leads")
def hot(endpoint):
    return .01724*(1+.00393*105)*dist(endpoint,fork)/(.060*ends[endpoint]["w"]*.80)
hotlegs=[hot((20.578,y))for y in (31.58,33.42)]
one=hot((15.275,32.5))+max(hotlegs)
require(abs(hotlegs[0]-hotlegs[1])<1e-8 and one<1.8 and min(t["w"] for t in fused)>=1.30,"feed symmetry")
dual=hot((15.275,32.5))+sum(hotlegs)/4
output(out/"PowerDI5.json",dict(one_leg_mOhm=one,two_balanced_mOhm=dual,full_current_mV=one*.8,
        one_leg_loss_mW=one*.8**2,outer_contact_poses=sum(r["poses"]for r in fits),tab_poses=len(overlap),
        tab_sensitivity_min_exposed=min(r[0]for r in overlap),tab_min_raw_paste_fraction=min(r[1]for r in overlap),
        hold="Confirm E2 and D2 extremes, centering, stencil registration, tab voiding, polarity and heat with JLCPCB."))
print("PowerDI5",len(rows),"K9/K10 terminals,",sum(r["poses"]for r in fits),"outer poses, mOhm",one)
