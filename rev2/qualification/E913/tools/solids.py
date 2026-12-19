"""Independently inspect all local STEP placements as meshed by KiCad 9 / Open CASCADE.

Read back the binary positions, triangle indices and node transforms. Use the
actual triangle projections for multi-part stepped packages. No supplier model
credit for a proxy, including board overhang, connector access and lead tails.
"""
from collections import defaultdict,Counter
import json
from pathlib import Path
import struct
import sys
import numpy as np
import shapely as sh
from results import HOME,require,table,output,sha,read,fitted

src=Path(sys.argv[1])
raw=src.read_bytes()
magic,version,n,js,kind=struct.unpack_from("<4s4I",raw)
require((magic,version,n,kind)==(b"glTF",2,len(raw),0x4e4f534a),"glTF header")
end=20+js
doc=json.loads(raw[20:end])
require(struct.unpack_from("<2I",raw,end)==(len(raw)-end-8,0x004e4942),"binary header")
require(doc["asset"]["extras"]["generator"]=="KiCad 9.0.9","exporter")
nodes=doc["nodes"]
require(doc["scenes"]==[dict(nodes=[0])] and set(nodes[0])=={"children"} and
        sorted(nodes[0]["children"])==list(range(1,len(nodes))),"flat assembly")
def field(i):
    ac=doc["accessors"][i]
    v=doc["bufferViews"][ac["bufferView"]]
    cols={"VEC3":3,"SCALAR":1}[ac["type"]]
    code={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}[ac["componentType"]]
    start=end+8+v.get("byteOffset",0)+ac.get("byteOffset",0)
    require(("byteStride" not in v or v["byteStride"]==cols*np.dtype(code).itemsize) and v["buffer"]==0,"packed positions")
    return np.frombuffer(raw,dtype=code,count=ac["count"]*cols,offset=start).reshape(-1,cols)
def model(q):
    x,y,z,w=q.get("rotation",[0.,0.,0.,1.])
    R=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])
    T=np.array(q.get("translation",[0,0,0]))*1000
    require(np.allclose(R.T@R,np.eye(3)) and "matrix" not in q and "scale" not in q,"mount transform")
    local=[]
    triangles=[]
    for p in doc["meshes"][q["mesh"]]["primitives"]:
        require(p.get("mode",4)==4,"triangles")
        v=field(p["attributes"]["POSITION"]).astype(float)*1000
        local.append(v)
        points=v@R.T+T
        facets=field(p["indices"]).reshape(-1,3)
        triangles.append(points[facets])
    return T,np.vstack(local),np.concatenate(triangles)
parts,pins=fitted()
sites={q["reference"]:q for q in read(HOME/"checks/fit.csv") if q["reference"]!="J201"}
catalog={q["reference"]:q for q in read(HOME/"assembly/models.csv")}
deltas=json.loads((HOME/"delta.json").read_text())
sheets=deltas["envelopes"]
shape=defaultdict(list)
base=None
for node in nodes[1:]:
    key=node["name"]
    pos,loc,tris=model(node)
    if key not in sites:
        require(base is None and key.startswith("=>"),key)
        base=loc.min(axis=0),loc.max(axis=0)
        continue
    shape[key].append((pos,loc,tris))
require(set(shape)==set(sites) and len(sites)==367 and len(nodes)==369+sum(len(v)-1 for v in deltas["groups"].values()),"367 fitted components")
multi={k for k,v in shape.items() if len(v)>1}
require(multi==set(deltas["groups"]),"step envelopes")
require(np.allclose(base,([ -22.8,0.,-10.],[98.,1.44,89.]),atol=1e-5),"laminate extents")
def projection(a):
    faces=sh.polygons(a[:,:,[0,2]])
    return sh.union_all(faces[sh.area(faces)>1e-10],grid_size=1e-6)
solids={}
for r,bodies in shape.items():
    footprint=sites[r]
    x=float(footprint["x_mm"])
    y=float(footprint["y_mm"])
    t=footprint["side"]=="Top"
    outlines=[]
    for off,loc,tris in bodies:
        require(np.allclose(off[[0,2]],(x,y),atol=1e-5,rtol=0),(r,off,(x,y)))
        require(abs(off[1]-(1.56 if t else -.12))<.00001,(r,off[1]))
        outlines.append(projection(tris))
    projected=sh.union_all(outlines)
    height=np.concatenate([t[:,:,1].ravel() for _,_,t in bodies])
    height=height-1.56 if t else -.12-height
    points=np.concatenate([v for _,v,_ in bodies])
    extent=np.ptp(points,axis=0)[[0,2,1]]
    if r in sheets:
        require(np.allclose(extent,sheets[r],atol=1e-5,rtol=0),(r,extent,sheets[r]))
    solids[r]=(projected,float(height.min()),float(height.max()),extent,t)

from math import hypot, radians, sin
import re
from shapely.affinity import rotate
from selection import BASE

fp=json.loads(Path(sys.argv[2]).read_text())["fp"]
for r,a in solids.items():
    row=sites[r]
    theta=float(row["rotation_deg"])
    x,y=fp[r]["xy"]
    # Include stepped ends, mounting offsets and the bottom-side reflection.
    require(len(shape[r])==fp[r]["models"]==len(catalog[r]["file"].split()),r)
    if r in sheets:
        boxes=[]
        for plane in deltas["groups"].get(r,{"full":sheets[r]}).values():
            l,w,h=plane[:3]
            dx,dy=plane[3:] or (0.,0.)
            if not a[-1]:dy=-dy
            boxes.append(sh.box(x+dx-l/2,y+dy-w/2,x+dx+l/2,y+dy+w/2))
        expected=rotate(sh.union_all(boxes),-theta,origin=(x,y))
        require(a[0].symmetric_difference(expected).area<.0001,(r,"mesh position or angle"))
    court=sh.union_all([sh.Polygon(t) for t in fp[r]["court"] if len(t)>2])
    require(court.buffer(.00001).covers(a[0]),(r,"outside native courtyard"))
    require(abs(a[1])<.00001 and a[2]>.05 and abs(a[2]-a[3][2])<.00001,(r,"seating plane"))

# Evaluate a sufficient condition for no contact over a continuous interval.
# Each outline point moves by at most the chord for its radius from the pick
# origin. Pairwise sum with independent XY errors. A negative value asks for a
# tighter calculation. It is not proof of interference.
def travel(r,deg=2.,xy=.10):
    x,y=fp[r]["xy"]
    radius=max(hypot(i-x,j-y) for i,j in sh.get_coordinates(solids[r][0]))
    return 2*radius*sin(radians(deg)/2)+hypot(xy,xy)
refs=sorted(solids)
places=[travel(r) for r in refs]
tight=[travel(r,1.,.05) for r in refs]
rows=[]
plane=[solids[r][-1] for r in refs]
outlines=np.array([solids[r][0] for r in refs])
for r,a in sorted(solids.items()):
    j=refs.index(r)
    distances=sh.distance(a[0],outlines)
    distances[np.array(plane)!=plane[j]]=np.inf
    distances[j]=np.inf
    def margin(offset):
        d=distances-offset[j]-np.array(offset)
        i=np.argmin(d)
        return round(float(d[i]),5),refs[i]
    d,b=margin(np.zeros(len(refs)))
    m,c=margin(places)
    n,e=margin(tight)
    require(d>0,(r,b,d))
    rows.append(dict(reference=r,side=sites[r]["side"],model=("studied" if r in sheets else catalog[r]["class"]),
                     solids=len(shape[r]),L_mm=round(float(a[3][0]),5),W_mm=round(float(a[3][1]),5),
                     H_mm=round(a[2],5),seated=True,court_covers=True,gap_mm=d,nearest=b,
                     lower_50um_1deg_mm=n,paired_50um_1deg=e,lower_100um_2deg_mm=m,paired_100um_2deg=c))
table("checks/solids.csv",rows)

# Recover the failing pair from the sealed STEP control at its actual rotation.
# Those two files describe plain rectangular prisms. Production geometry may
# still include mold flash, solder and leads outside the nominal dimensions.
def legacy(r):
    rec,=[v for v in read(BASE/"assembly/models.csv") if v["reference"]==r]
    p,=[v for v in read(BASE/"assembly/placements.csv") if v["Ref"]==r]
    x,y=float(p["PosX"]),-float(p["PosY"])
    require(p["Side"]=="bottom" and float(p["Rot"]) in (0.,180.) and [x,y]==fp[r]["xy"],r)
    step=(BASE/"cad"/rec["file"].split("/",1)[1]).read_text()
    coords=np.array([list(map(float,s.split(","))) for s in
        re.findall(r"CARTESIAN_POINT\('',\(([^)]*)\)\)",step) if s.count(",")==2])
    u,v,_=np.ptp(coords,axis=0)
    require(np.allclose((u,v),{"C205":(3.61,2.11),"U202":(4.8,4.2)}[r]),(r,u,v))
    return sh.box(x-u/2,y-v/2,x+u/2,y+v/2)
overlap=legacy("C205").intersection(legacy("U202")).area
gap=solids["C205"][0].distance(solids["U202"][0])
flash=solids["C205"][0].distance(solids["U202"][0].buffer(.25,join_style="mitre"))
require(1.18<overlap<1.20 and abs(gap-.725)<1e-5 and abs(flash-.475)<1e-5,(overlap,gap,flash))
# Refine the loose screen analytically on every remaining pair. Maximize
# each vertical projection over |yaw| <= 2 degrees. For these rectangles
# arctan(a/b) > 2 degrees. Thus the maximum is at an endpoint.
from math import atan2,cos
def vertical(r,deg=2.):
    lo,bot,hi,top=solids[r][0].bounds
    a,b=(hi-lo)/2,(top-bot)/2
    require(np.allclose(((lo+hi)/2,(bot+top)/2),fp[r]["xy"]) and
       abs(a*b*4-solids[r][0].area)<.0001 and atan2(a,b)>radians(deg),r)
    return a*sin(radians(deg))+b*cos(radians(deg))
refine={}
for i,a in enumerate(refs):
    distances=sh.distance(solids[a][0],outlines)-places[i]-np.array(places)
    for j in np.nonzero(distances<=0)[0]:
        b=refs[j]
        if j<=i or plane[i]!=plane[j]:continue
        require(a in ("C127","C128") and b=="L121",(a,b))
        gap_y=abs(fp[a]["xy"][1]-fp[b]["xy"][1])-vertical(a)-vertical(b)-.20
        require(gap_y>.14,(a,b,gap_y))
        # Negative control: moving L121 0.70 mm toward the bank violates nominal clearance.
        from shapely.affinity import translate
        require(translate(solids[b][0],yoff=.70).intersection(solids[a][0]).area>.05,"inductor shift")
        refine[a+"_"+b]=round(gap_y,6)
require(len(refine)==2,"expect both inductor projections")
# Include a further 0.25 mm outward growth of both DBV bodies separately.
growth={}
for r in ("U122","U202","U1201","U1202"):
    i=refs.index(r)
    distances=sh.distance(solids[r][0].buffer(.25,join_style="mitre"),outlines)
    distances[np.array(plane)!=plane[i]]=np.inf
    distances[i]=np.inf
    safety=distances-tight[i]-np.array(tight)-.36*radians(1.)
    j=np.argmin(safety)
    require(safety[j]>0,(r,refs[j],safety[j]))
    growth[r]={"neighbor":refs[j],"remaining_50um_1deg_mm":round(float(safety[j]),6)}
require(min(row["lower_50um_1deg_mm"] for row in rows)>0,"tight interval")
summary=dict(refined_100um_2deg_mm=refine,DBV_extra_250um=growth,placements=len(rows),meshed_solids=len(nodes)-2,models=dict(Counter(row["model"] for row in rows)),
    min_gap_mm=min((row["gap_mm"],row["reference"],row["nearest"]) for row in rows),
    legacy_C205_U202_overlap_mm2=round(overlap,6),C205_U202_gap_mm=round(gap,5),
    C205_U202_extra_250um_flash_mm=round(flash,5),
    screen="Pairwise chord plus XY sensitivity. Include real tolerances and fixture, mating and enclosure at FAI.",
    tight_unproven=[row["reference"] for row in rows if row["lower_50um_1deg_mm"]<=0],
    loose_before_refinement=[row["reference"] for row in rows if row["lower_100um_2deg_mm"]<=0])
print(summary)
output("checks/solids.json",summary)
# Reuse the KiCad review mesh without its wall clock stamp.
del doc["asset"]["extras"]["generated_at"]
doc["asset"]["extras"]["usage"]="E9.13 HOLD - placement visualization. See checks/solids.csv for limitations."
b=json.dumps(doc,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()
b+=b" "*(-len(b)%4)
(HOME/"assembly/layout-HOLD.glb").write_bytes(struct.pack("<4s4I",magic,version,len(raw)+len(b)-js,len(b),kind)+b+raw[end:])
