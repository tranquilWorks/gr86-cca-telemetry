"""DFM screen of the saved six-layer layout, two drill programs and actual mask art.

Units mm. See the process note for limits that must be agreed with JLCPCB.
Use trace centrelines and circular/oblong drill spines to avoid chord errors.
"""
from collections import Counter
import json
import sys
from pathlib import Path
from math import hypot
import shapely as sh
from shapely.affinity import rotate
from gerbonara import GerberFile
from results import HOME, output, table, require
sys.path.insert(0,str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape

work=Path(sys.argv[1])
src=work/"readback/films"
data=json.loads((work/"evidence/board.json").read_text())
base=HOME/"checks/dfm"
def shape(p):
    return sh.union_all([sh.Polygon(poly) for poly in p["poly"] if len(poly)>=3])
def hits(seq,other,maxdist,same=False):
    geo=[x[-1]for x in seq]
    tree=sh.STRtree([x[-1]for x in other])
    a,b=tree.query(geo,predicate="dwithin",distance=maxdist)
    for i,j in zip(a,b):
        if not same or j>i:yield seq[i],other[j]
def gap(p,q):
    return round(p[-1].distance(q[-1])-p[-2]-q[-2],6)
def report(a,b,d,guide):
    p,q=sh.shortest_line(a[-1],b[-1]).coords
    return dict(first=a[0],second=b[0],net_first=a[1],net_second=b[1],gap_mm=d,guide_mm=guide,
        first_X=round(p[0],5),first_Y=round(p[1],5),second_X=round(q[0],5),second_Y=round(q[1],5))
def spine(p):
    x,y=p["xy"]
    w,h=p["drill"]
    if w==h:return sh.Point(x,y)
    t=(max(w,h)-min(w,h))/2
    return rotate(sh.LineString([(x-t,y),(x+t,y)]),-p["ang"]+(90 if h>w else 0),origin=(x,y))
vias=[(f"via{i}",v["n"],v["d"]/2,sh.Point(*v["xy"]))for i,v in enumerate(data["v"])]
ph=[(p["ref"]+"."+(p["num"] or "peg"),p["n"],min(p["drill"])/2,spine(p))
    for p in data["p"] if max(p["drill"])>0]
drills=vias+ph
pthring=[(min(p["size"])-min(p["drill"]))/2 for p in data["p"] if p["num"] and max(p["drill"])>0]
rows=[]
for a,b in hits(drills,drills,4.,True):
    d=gap(a,b)
    g=.20 if a[0].startswith("via") and b[0].startswith("via") else .45
    rows.append(dict(**report(a,b,d,g),kind="via-via" if g==.20 else "via-pad" if a[0].startswith("via") else "pad-pad"))
low=[r for r in rows if r["gap_mm"]<r["guide_mm"]]
drill_min={kind:min(r["gap_mm"]for r in rows if r["kind"]==kind)for kind in set(r["kind"]for r in rows)}
print("drill",drill_min,"near",Counter(r["kind"]for r in low),"ring",min(pthring))
def fragments(polys):
    return [g for line in polys if len(line)>2 for g in sh.get_parts(sh.Polygon(line).buffer(0)) if not g.is_empty]
samples=[]
narrow=[]
parallel=[]
mask_rows=[]
web={}
same_net=capped=0
for layer in range(6):
    tracks=[(f"seg{i}",v["n"],v["w"]/2,sh.LineString([v["a"],v["b"]]))
            for i,v in enumerate(data["t"]) if v["l"]==layer]
    pads=[(p["ref"]+"."+p["num"],p["n"],0.,shape(p))
          for p in data["p"] if layer in p["l"]and p["num"]]
    zones=[(f"zone{i}",v["n"],0.,sh.union_all(fragments(v['fill'])))
           for i,v in enumerate(data["z"])if v["l"]==layer and not v["keep"] and v["fill"]]
    via_pads=[(f"via{i}",v["n"],v["w"]/2,sh.Point(*v["xy"]))for i,v in enumerate(data["v"])]
    def record(label,guide,choices):
        if not choices:return
        d,a,b=min(choices,key=lambda it:(it[0],it[1][0],it[2][0]))
        samples.append(dict(layer=layer+1,measure=label,**report(a,b,d,guide)))
        narrow.extend(dict(layer=layer+1,measure=label,**report(a,b,t,guide))for t,a,b in choices if t<guide-.000002)
    # On inner layers a plated hole must also clear adjacent planes/pours.
    for h,label,target in ((vias,"via",.20),([a for a in ph if not a[0].endswith(".peg")],"pth",.28 if layer in(0,5)else .30),
             ([a for a in ph if a[0].endswith(".peg")],"npth",.20)):
        choices=[(gap(a,b),a,b) for a,b in hits(h,tracks+pads+via_pads,4.) if a[1]!=b[1] or label=="npth"]
        record(label+"-feature",target,choices)
        choices=[(gap(a,b),a,b) for a,b in hits(h,zones,2.) if a[1]!=b[1] or label=="npth"]
        record(label+"-zone",target,choices)
    if tracks:
        check=[]
        for a,b in hits(tracks,tracks,3.,True):
            d=gap(a,b)
            if a[1]!=b[1]:
                check.append((d,a,b))
            elif .000002<d<.25:
                # Many segments terminate at a via, bend or pad. Count a distinct
                # parallel run separately from a continuous bend in one trace.
                (ax,ay),(bx,by)=a[-1].coords
                (cx,cy),(dx,dy)=b[-1].coords
                length=hypot(bx-ax,by-ay)
                if not length or abs((cx-dx)*(ay-by)-(cy-dy)*(ax-bx))>.000001:continue
                start,end=sorted(((x-ax)*(bx-ax)+(y-ay)*(by-ay))/length for x,y in ((cx,cy),(dx,dy)))
                overlap=min(end,length)-max(start,0.)
                if overlap>.00001:
                    parallel.append(dict(layer=layer+1,overlap_mm=round(overlap,6),**report(a,b,d,.25)))
        record("track-track",.15 if layer in (0,5)else .09,check)
        record("track-pad",.15 if layer in (0,5)else .10,
            [(gap(a,b),a,b) for a,b in hits(tracks,pads+via_pads,2.) if a[1]!=b[1]])
    if layer in (0,5):
        record("pad-pad",.15,[(gap(a,b),a,b)for a,b in hits(pads,pads,.5,True) if a[1]!=b[1]])
        ext="gts" if layer==0 else "gbs"
        mask=GerberFile.open(next(src.glob("*."+ext))).objects
        require(all(m.polarity_dark for m in mask),"mask")
        # Copper uses native +y down; flip the artwork opening.
        from shapely.affinity import scale
        polygons=list(sh.get_parts(sh.union_all([object_shape(m)for m in mask])))
        holes=[(f"{ext}{i}","",0.,scale(p,xfact=1,yfact=-1,origin=(0,0)))for i,p in enumerate(polygons)]
        gaps=[(gap(a,b),a,b)for a,b in hits(holes,holes,.35,True)]
        mask_rows.extend(dict(layer=layer+1,**report(a,b,d,.2))for d,a,b in gaps if d<.20-.00001)
        web[layer+1]=min(t[0]for t in gaps)
        print("mask",layer,len(holes),web[layer+1])
        # Associate even common windows with every exposed land.
        allowed={a[0]:{b[1]for b in pads if a[-1].intersects(b[-1])}for a in holes}
        record("opening-track",.09,[(gap(a,b),a,b)for a,b in hits(holes,tracks,2.) if b[1] not in allowed[a[0]]])
        record("opening-via",.09,[(gap(a,b),a,b)for a,b in hits(holes,via_pads,1.) if b[1] not in allowed[a[0]]])
        same_net+=sum(1 for a,b in hits(holes,tracks,2.) if b[1] in allowed[a[0]] and gap(a,b)<.09)
        capped+=sum(1 for a,b in hits(holes,via_pads,1.) if b[1] in allowed[a[0]] and gap(a,b)<.09)
# Measure actual spaces that remain between parallel edges. Segment-only
# reports include embedded ends in pads, planes and adjoining segments.
    if tracks:
        traces=tracks+via_pads+pads+zones
        union={}
        for row in [r for r in parallel if r["layer"]==layer+1]:
            n=row["net_first"]
            a,b=[next(q for q in tracks if q[0]==row[k])for k in ("first","second")]
            (ax,ay),(bx,by)=a[-1].coords
            length=hypot(bx-ax,by-ay)
            ux,uy=(bx-ax)/length,(by-ay)/length
            start,end=sorted((x-ax)*ux+(y-ay)*uy for x,y in b[-1].coords)
            m,z=max(0.,start),min(end,length)
            cx,cy=b[-1].coords[0]
            side=1 if ux*(cy-ay)>uy*(cx-ax) else -1
            pts=[(ax+t*ux-side*u*uy,ay+t*uy+side*u*ux)for t,u in ((m,a[-2]),(z,a[-2]),
                  (z,a[-2]+row["gap_mm"]),(m,a[-2]+row["gap_mm"]))]
            q=sh.Polygon(pts)
            if n not in union:
                union[n]=sh.union_all([g.buffer(w,quad_segs=24) if w else g for _,net,w,g in traces if net==n])
            void=q.difference(union[n])
            row["gap_area_mm2"]=round(void.area,7)
            row["actual_fraction"]=round(min(1.,void.area/q.area),5)
print("narrow",Counter((r["measure"],r["layer"])for r in narrow))
print("parallel",len(parallel),"mask",len(mask_rows))
for kind,t in (("drill",low),("minimum",samples),("below",narrow),("parallel",parallel),("mask",mask_rows)):
    if t:table(base/(kind+".csv"),t)
    else:(base/(kind+".csv")).unlink(missing_ok=True)

require(not low and not narrow and not mask_rows,"review every clearance exception")
require(len(vias)==808 and len(ph)==73 and len(pthring)==52,"drill coverage")
require(min(pthring)>=.254 and min(p["d"]for p in data["v"])>=.20,"drill geometry")
require(min(t["w"]for t in data["t"])>=.15,"track width")
require(min(min(p["size"])for p in data["p"]if p["num"] and p["l"] and max(p["drill"])==0)>=.25,"SMD")
for p in data["p"]:
    x,y=p["drill"]
    if x==y:
        if not p["num"] and x:require(x>=.50,p["ref"])
    else:
        require(p["num"] and min(x,y)>=.50 and max(x,y)>=2*min(x,y),p["ref"])
# These raw edge pairs have no gap through filled copper. The last one
# is the end of the joined ESD tee itself on USB_DM. Keep it visible as
# an explicit supplier question without granting a waiver or resizing USB.
flags=[r for r in parallel if r["gap_area_mm2"]>0]
require(len(flags)==1 and len(parallel)==4 and flags[0]["net_first"]=="USB_DM" and
        flags[0]["overlap_mm"]==.025 and flags[0]["gap_mm"]==.22,"unreviewed same-net spacing")
require(any(t==dict(n="USB_DM",l=0,w=.18,a=[20.5,-3.45],b=[20.1,-3.05])for t in data["t"]),"joined tee")
control=json.loads((work/"original.json").read_text())
def retained(g,n,kind):
    return sorted(json.dumps(t,sort_keys=True)for t in g[kind]if t["n"]==n)
for n in ("USB_DP","USB_DM","SD_CLK","SD_CLK_MCU","SD_DAT0","SD_DAT1","SD_DAT2","SD_DAT3"):
    require(bool(retained(data,n,"t")),n)
    for kind in ("t","v"):
        require(retained(control,n,kind)==retained(data,n,kind),(n,kind))
for n in ("USB_DP","USB_DM"):
    require(len(retained(data,n,"t"))>0,"pair")
old=retained(control,"IMU_INT_MCU","t")
new=retained(data,"IMU_INT_MCU","t")
def total(lines):
    return sum(sh.LineString([r["a"],r["b"]]).length for r in map(json.loads,lines))
require(any("56.299813" in x for x in old)and not any("56.299813" in x for x in new),"hairpin control")
require(total(old)-total(new)>2.3,"interrupt stub")
old_gap=hypot(17.16-16.61,4.445-3.72)-.15-.325
new_gap=hypot(17.16-16.61,4.58-3.72)-.15-.325
require(old_gap<.45<new_gap and any(v["xy"]==[17.16,-4.58] and v["n"]=="GND"for v in data["v"]),"J1201 post")
output(base/"summary.json",dict(drill_min_mm=drill_min,component_ring_nominal_min_mm=min(pthring),web_min_mm=web,
    track_layer_counts=Counter(r["l"]+1 for r in data["t"]),minimum_width_mm=min(t["w"]for t in data["t"]),
    opening_track_same_net_pairs_below_90um=same_net,opening_via_same_net_pairs_below_90um=capped,
    geometry_flags=len(parallel),joined_tee=flags[0],U1301_original_mm=total(old),U1301_candidate_mm=total(new),
    J1201_old_drill_mm=old_gap,J1201_moved_drill_mm=new_gap,
    disposition="HOLD. Require JLCPCB confirmation of the existing USB tee, compensations, LDI and manufacturability on the signed multilayer stack."))
