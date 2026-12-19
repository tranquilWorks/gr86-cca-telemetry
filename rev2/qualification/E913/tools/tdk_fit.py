"""CGA6 controlled land study. Reconcile native geometry, CAM, enclosure, process and terminal bands."""
import json
import csv
import sys
from pathlib import Path
from itertools import product
import math
import numpy as np
import shapely as sh
from shapely.affinity import rotate,translate
from results import HOME,BASE,read,output,table,require,pack

work=Path(sys.argv[1]).resolve()
board=json.loads((work/"evidence/board.json").read_text())
pins={(r["ref"],r["pad"]):r for r in read(HOME/"checks/pin-map.csv")}
films={(r["reference"],r["pad"]):r for r in read(HOME/"checks/pad-audit.csv")}
tdk={r["ref"]:r for r in read(HOME/"checks/lands.csv") if r["ref"] in ("C127","C128")}
via={tuple(v["xy"]):v for v in board["v"]}
out=HOME/"checks/power"
# The radial edges below face the flat centres of the horizontal pads.
for x,y in ((60.475,38.),(63.62,38.1)):
    v=via[x,y]
    require(v["d"]==.30 and v["w"]==.60 and v["n"]=="GND",v)
    require(any(t["n"]=="GND" and t["l"]==0 and t["w"]==.60 and [x,y] in
               (t["a"],t["b"]) for t in board['t']),x)
for r,x in zip(("C127","C128"),(57.96,63.14)):
    require(board["fp"][r]["xy"]==[x,38.] and board["fp"][r]["angle"]==0,r)
    for n,sign in (("1",-1),("2",1)):
        p=pins[r,n]
        require(abs(float(p["x_mm"])-x-sign*1.58)<1.e-6 and float(p["y_mm"])==38.
            and float(p["size_x_mm"])==1.08 and float(p["size_y_mm"])==2.30 and
            p["side"]=="Top" and p["net"]==("5V_SOURCE" if n=="1" else "GND"),p)
        require(abs(float(films[r,n]["exposed_paste_mm2"])-2.473053)<.00002 and
                abs(float(films[r,n]["exposed_paste_mm2"])-float(films[r,n]["land_mm2"]))<.002,(r,n))
# Study left pad against C127's ground escape and right pad against its own return.
def gap_check(name,x,g,l,w,new=False):
    ext=g/2+l
    under=x-ext-60.475
    # Reproduce the old escape independently. In the new layout the GND
    # drill is in the body gap and the next copper on the right is R128.1.
    top=x+g/2-63.620 if new else 65.475-x-ext
    if new:under=min(under,63.620-x+g/2)
    nxt=round(65.61-x-ext,6) if new else None
    # ±50 um placement, ±1 degree, 50 um common mask or etch encroachment.
    d=.05+math.hypot(3.6,2.8)*math.sin(math.pi/360)
    band=min(min(body/2+offset,ext-.05)-max(body/2+offset-.2,g/2+.05)
             for body,offset in product((2.8,3.6),(-d,d)))
    toe=ext-.05-1.8-d
    return dict(return_site='in gap' if new else 'outboard',R128_clear_mm=nxt,test=name,C128_x=x,PA_mm=g,PB_mm=l,PC_mm=w,span_mm=2*ext,
                manufacturer=2<=g<=2.4 and 1<=l<=1.2 and 1.9<=w<=2.5,
                ground_to_positive_mm=round(under-.30,6),unlike_hole_mm=round(under-.15,6),
                same_net_hole_mm=round(top-.15,6),same_net_annulus_mm=round(top-.30,6),
                minimum_band_mm=round(band,6),minimum_toe_mm=round(toe,6))
choices=[gap_check("sealed control",63.,1.8,1.15,2.7),
         gap_check("nominal on control",63.,2.2,1.10,2.3),
         gap_check("nominal centred between vias",63.075,2.2,1.10,2.3),
         gap_check("retained return",63.055,2.08,1.04,2.30),
         gap_check("nominal in gap",63.14,2.20,1.10,2.30,True),
         gap_check("selected",63.14,2.08,1.08,2.30,True)]
a,b,c,old,nominal,d=choices
j=pins["R128","1"]
require(abs(float(j["x_mm"])-float(j["size_x_mm"])/2-65.61)<1.e-6 and j["net"]=="5V_SOURCE" and
        old["same_net_hole_mm"]==.190 and d["same_net_hole_mm"]==.41 and d["R128_clear_mm"]==.35 and
        d["same_net_annulus_mm"]==.26,"new return and jumper")
require(not a["manufacturer"] and b["ground_to_positive_mm"]==.025 and b["unlike_hole_mm"]==.175
        and c["ground_to_positive_mm"]==.100 and c["unlike_hole_mm"]==.25 and
        d["ground_to_positive_mm"]==float(tdk["C128"]["unlike_copper_mm"]) and
        d["same_net_hole_mm"]==float(films["C128","2"]["via_drill_mm"]) and
        d["unlike_hole_mm"]==float(films["C128","1"]["via_drill_mm"])==float(tdk["C128"]["via_drill_mm"]),"C128 clearances")
table(out/"TDK-options.csv",choices)
# Independent offsets to every inner and outer edge. A positive edge
# change enlarges that land. The +/-40 um study includes equality.
def finished(label,pa,pb,pc,edge):
    for a,b,c,d,e,f,g,h in product((-edge,edge),repeat=8):
        gap=round(pa-b-c,6)
        lengths=round(pb+a+b,6),round(pb+c+d,6)
        widths=round(pc+e+f,6),round(pc+g+h,6)
        clean=(2.<=gap<=2.4 and min(lengths)>=1 and max(lengths)<=1.2 and
               min(widths)>=1.90 and max(widths)<=2.5)
        yield dict(art=label,edge_mm=edge,left=a,left_inner=b,right_inner=c,right=d,
                   top1=e,bottom1=f,top2=g,bottom2=h,gap=gap,L1=lengths[0],L2=lengths[1],
                   W1=widths[0],W2=widths[1],inside=clean)
finish=[]
for edge in (.025,.04,.05):
    for label,pb in (("first candidate",1.04),("selected",1.08)):
        small=list(finished(label,2.08,pb,2.30,edge))
        require(len(small)==256 and all(k["inside"] for k in small)==(label=="selected" and edge<=.04),
                "etch sensitivity")
        finish.extend(small)
table(out/"TDK-etch.csv",finish)
space=[]
for g,l,x,new in product(range(200,241,2),range(100,121,2),range(62950,63201,5),(False,True)):
    q=gap_check("grid",x/1000,g/100,l/100,2.30,new)
    # Treat process targets and board rules separately. Keep >=80 um pad
    # length margin to the manufacturer's lower endpoint. 100 um planning
    # limit for toe and 180 um for same-net drill reserve with a filled cap.
    q["drc_screen"]=q["ground_to_positive_mm"]>=.15 and q["unlike_hole_mm"]>=.25 and (not new or q["R128_clear_mm"]>=.15)
    q["process_screen"]=(q["drc_screen"] and q["ground_to_positive_mm"]>=.20 and q["same_net_hole_mm"]>=.18 and
                        (not new or (q["same_net_annulus_mm"]>=.09 and q["R128_clear_mm"]>=.20)) and
                        q["minimum_band_mm"]>=.20 and q["minimum_toe_mm"]>=.10 and 108<=l<=112 and g>=208)
    space.append(q)
valid=[q for q in space if q["process_screen"]]
require(len(space)==23562 and any(q["return_site"]=="in gap" and q["C128_x"]==63.14 and q["PA_mm"]==2.08 and q["PB_mm"]==1.08 for q in valid),"optimisation")
# A right shift can meet unlike-copper clearance only by moving the
# opposite land onto its return drill. This is a different check from DRC.
nom=[q for q in space if q["return_site"]=="outboard" and q["PA_mm"]==2.20 and q["PB_mm"]==1.10 and q["drc_screen"]]
require(nom and max(q["same_net_hole_mm"] for q in nom)==0.,"nominal via exposure")
# With this via the 2.2 x 1.10 proposal still leaves <0.20 mm minimum
# terminal projection after the specified placement & registration errors.
require(nominal["minimum_band_mm"]<.20 and not any(q["PA_mm"]==2.20 and q["PB_mm"]==1.10 for q in valid),"nominal band")
f=work/"tdk-grid.csv"
table(f,space)
pack(f,out/"TDK-grid.csv.gz")
# A direct polygon intersection for each end of both sites. Use minimum 0.20 mm
# wettable strip. No assumption of an upper bound on TDK's terminal length.
# Give mask, stencil and placed chip independent ±50 um offset vectors. Reserve
# another 25 um normal copper loss. Symmetric area, asymmetric process errors.
active=[]
for r in ("C127","C128"):
    cx,cy=board["fp"][r]["xy"]
    for pad,sign in (("1",-1),("2",1)):
        poly=next(p["poly"] for p in board["p"] if p["ref"]==r and p["num"]==pad)
        land=sh.union_all([sh.Polygon(z) for z in poly if len(z)>2])
        q=translate(land,-cx,-cy)
        require(abs(q.area-float(films[r,pad]["land_mm2"]))<.001,(r,pad,q.area))
        copper=q.buffer(-.025,quad_segs=16)
        for mask_x,mask_y,paste_x,paste_y in product((-.05,.05),repeat=4):
            open_area=translate(q,mask_x,mask_y).intersection(copper)
            print_area=translate(q,paste_x,paste_y).intersection(open_area)
            for L,W,angle,dx,dy in product((2.8,3.6),(2.2,2.8),(-1,0,1),(-.05,.05),(-.05,.05)):
                strip=sh.box(L/2-.20,-W/2,L/2,W/2)
                strip=translate(rotate(strip,angle+(180 if sign==-1 else 0),origin=(0,0)),dx,dy)
                overlap=print_area.intersection(strip).area
                bare=open_area.intersection(strip).area
                active.append(dict(ref=r,pad=pad,mask_x=mask_x,mask_y=mask_y,paste_x=paste_x,paste_y=paste_y,
                    body_L=L,body_W=W,rotation=angle,place_x=dx,place_y=dy,
                    exposed_mm2=round(open_area.area,6),printed_mm2=round(print_area.area,6),
                    terminal_on_copper_mm2=round(bare,6),terminal_on_paste_mm2=round(overlap,6),
                    fraction_min_terminal=round(overlap/(.20*W),6)))
f=work/"tdk-registration.csv"
table(f,active)
pack(f,out/"TDK-registration.csv.gz")
summary=[]
for r,pad in product(("C127","C128"),("1","2")):
    t=[v for v in active if v["ref"]==r and v["pad"]==pad]
    require(len(t)==768 and min(q["terminal_on_paste_mm2"] for q in t)>.39,(r,pad))
    summary.append(dict(ref=r,pad=pad,cases=len(t),**{key:min(q[key] for q in t)
        for key in ("terminal_on_copper_mm2","terminal_on_paste_mm2","printed_mm2","fraction_min_terminal")}))
table(out/"TDK-fit.csv",summary)
print("CGA6",len(space),"geometries",len(valid),"screened",len(active),"registration trials",summary[0])
