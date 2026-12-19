"""Check installation interfaces against finished CAD and the exported artwork.

The tolerance cases are separate from manufacturer nominal geometry. Do not
substitute the pass at nominal for insertion capability or a solder joint.
"""
from collections import Counter
from itertools import product
from math import hypot, pi, sqrt
from pathlib import Path
import json
import sys
import shapely as sh
from gerbonara import GerberFile
from results import HOME, fitted, output, read, require, table

sys.path.insert(0,str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape
from drill_artwork import read_excellon

work=Path(sys.argv[1])
src=work/"readback/films"
board=json.loads((work/"evidence/board.json").read_text())
parts,pins=fitted()
root=HOME/"checks"
cpl={r["Designator"]:r for r in read(HOME/"assembly/CPL.csv")}
fp=board["fp"]
def sites(r):
    return [p for p in board["p"] if p["ref"]==r]
def point(p):
    return p["xy"][0],-p["xy"][1]
def objs(ext):
    return GerberFile.open(next(src.glob("*."+ext))).objects

holes={k:Counter(h.coordinates()for h in read_excellon(src/f"GR86_Rev1-{k}.drl",k,6))
       for k in ("PTH","NPTH")}
def hole(p,d,plated):
    x,y=point(p)
    require(p["drill"]==[d,d] and holes["PTH" if plated else "NPTH"][d,x,y,x,y]==1,p["ref"])

# Work in Gerber coordinates throughout. Match finite cut segments, not an
# infinite extended line or the panel bounding box.
profile=[sh.LineString([(o.x1,o.y1),(o.x2,o.y2)]) for o in objs("gm1") if type(o).__name__=="Line"]
def wall(x,y,dx,dy):
    segs=[s for s in profile if s.distance(sh.Point(x+dx,y+dy))<.00001 and
          s.distance(sh.Point(x-dx,y-dy))<.00001]
    require(len(segs)==1,("mating edge",x,y))
    return segs[0]

headers=[]
for ref,count in (("F1",12),("J706",8),("J705",6),*((f"J70{i}",4) for i in range(1,5)),
                  ("J202",2),("J203",2)):
    molex=count!=2
    require(parts[ref]["MPN"]==(f"043045{count:02d}02" if molex else "61300211121"),ref)
    f=fp[ref]
    x,y=f["xy"]
    require(f["l"]==0 and f["angle"]==(180 if ref in {f"J70{i}"for i in range(1,6)} else 90),ref)
    row=cpl[ref]
    require(row["Layer"]=="Top" and [float(row[a].removesuffix("mm")) for a in ("Mid X","Mid Y","Rotation")]==[x,-y,f["angle"]],ref)
    def local(p):
        X,Y=p["xy"]
        a,b=(y-Y,X-x) if f["angle"]==90 else (x-X,y-Y)
        return round(a,6),round(b,6)
    by={p["num"]:p for p in sites(ref) if p["num"]}
    require(len(by)==count and local(by["1"])==(0.,0.),ref)
    cols=count//2 if molex else 2
    for i in range(count):
        p=by[str(i+1)]
        require(local(p)==((i%cols)*3,(i//cols)*3) if molex else local(p)==(0,i*2.54),(ref,i))
        hole(p,1.02 if molex else 1.1,True)
        require(p["size"]==([1.55]*2 if molex else [1.7]*2),ref)
    pegs=[p for p in sites(ref) if not p["num"]]
    for peg in pegs:hole(peg,3.,False)
    span=(cols-1)*3
    nominal=([2.15,span-2.15] if count>=8 else [span/2]) if molex else []
    require(sorted(local(p)for p in pegs)==[(round(t,5),-4.32)for t in nominal],ref)
    if molex:
        seg=wall(0,-y+span/2,0,span/2+3.6) if f["angle"]==90 else wall(x-span/2,-89,span/2+3.6,0)
        edge=round(seg.distance(sh.Point(x,-y)),5)
        require(edge+.2+.075<10.16,ref)
    headers.append(dict(ref=ref,contacts=count,finished_mm=p["drill"][0],pin_one_x_mm=x,pin_one_y_up_mm=-y,
           ring_mm=round((p["size"][0]-p["drill"][0])/2,4),n_peg=len(pegs),
           peg_offsets_mm=" ".join(map(str,nominal)),row_edge_mm=edge if molex else "",
           reserve_to_10p16_after_200plus75um_mm=round(10.16-edge-.275,5) if molex else "",
           square_diagonal_nominal_mm=round(.64*sqrt(2),5),
           bore_minus_nominal_diagonal_mm=round(p["drill"][0]-.64*sqrt(2),5),
           default_hole_range_in_drawing=not molex))
require(sum(row["contacts"] for row in headers)==46 and sum(row["n_peg"] for row in headers)==9,"THT count")
require(all(row["ring_mm"]>=.254 for row in headers),"nominal annular ring")
table(root/"headers.csv",headers)
# For two free tails, centre pitch mismatch between them. Circumscribed
# diameter plus pitch difference is sufficient regardless of square rotation.
# Large pin alone is an interference counterexample for sharp corners.
probes=[]
for bore,w,hole_err,pin_err in product((.95,1.02,1.10,1.23),(.49,.64,.66,.79),(0.,.04,.10), (0.,.03,.15)):
    slack=bore-w*sqrt(2)-hole_err-pin_err
    probes.append(dict(bore_mm=bore,shaft_mm=w,hole_pitch_error_mm=hole_err,shaft_pitch_error_mm=pin_err,
                   diametral_allowance_mm=slack,guarantee_by_envelope=slack>0,
                   incoming_gate=bore>=1.02 and w<=.66 and hole_err<=.04 and pin_err<=.03))
require(min(p["diametral_allowance_mm"]for p in probes if p["incoming_gate"])>.016,"WR-PHD acceptance")
require(any(p["diametral_allowance_mm"]<0 for p in probes if p["bore_mm"]==1.10 and
            p["hole_pitch_error_mm"]==p["shaft_pitch_error_mm"]==0),"WR-PHD guard")
table(root/"header-fit.csv",probes)

# Read both mask faces, component-side paste and flashed copper.
def art(ext,attr,ref):
    groups=[]
    for o in objs(ext):
        v=o.attrs.get(attr) if isinstance(o.attrs,dict) else None
        if v and v[0]==ref:groups.append(object_shape(o))
    return groups
def film(ext):
    a=objs(ext)
    require(all(o.polarity_dark for o in a),ext)
    return sh.union_all([object_shape(o)for o in a])
def dims(q):
    x,y,u,v=q.bounds
    return round(u-x,5),round(v-y,5)
def aperture(q,at,r):
    candidates=[x for x in q if x.contains(at)]
    require(len(candidates)==1,(r,at,len(candidates)))
    return candidates[0]
mask_t,mask_b=[list(sh.get_parts(film(ext)))for ext in ("gts","gbs")]
r="J1201"
require(parts[r]["MPN"]=="USB4105-GF-A" and cpl[r]["Layer"]=="Bottom",r)
raw=art("gbp",".C",r)
# Four GND/VBUS pairs share a physical pad. Count each cutout once.
require(len(raw)==20 and len({x.wkb for x in raw})==16,"coincident pair count")
paste=list(sh.get_parts(sh.union_all(raw)))
posts=[p for p in sites(r) if not p["num"]]
for peg in posts:hole(peg,.65,False)
require(sorted(point(p)for p in posts)==[(16.61,3.72),(22.39,3.72)],"GCT bosses")
seg=wall(19.5,10.,4.6,0)
require(len(paste)==16 and seg.distance(sh.Point(19.5,10.))<.000001,"GCT exit")
expected=[]
for i in range(12):
    x=(16.3,17.1,17.75,18.25,18.75,19.25,19.75,20.25,20.75,21.25,21.90,22.70)[i]
    w=.60 if i in (0,1,10,11) else .30
    t=sh.Point(x,2.645)
    q=aperture(paste,t,r)
    expected.append((x,w))
    # End contacts have a locating-post relief. Test the footprint extent
    # and exposed area instead of assuming the cut is a rectangle.
    a,b,c,d=q.bounds
    require(dims(q)==(w,1.15) and hypot((a+c)*.5-x,(b+d)*.5-2.645)<.00001 and
            q.area>.90*w*1.15,(r,i,dims(q)))
lands={(point(p)[0],p["size"][0]) for p in sites(r) if p['num'] and p["num"]!="S1"}
require(set(expected)==lands,"GCT 16 contacts to 12 lands")
for n,s in {"A6":"USB_DP","B6":"USB_DP","A7":"USB_DM","B7":"USB_DM","A5":"USB_CC1","B5":"USB_CC2"}.items():
    require(pins[r][n]==s,(r,n))
slots=[]
for p in sites(r):
    if p["num"]!="S1":continue
    x,y=point(p)
    length=1.4 if y==7.40 else 1.7
    require(x in (15.18,23.82)and y in (3.22,7.40)and p["drill"]==[.6,length] and
            p["size"]==[1.12,round(length+.52,2)] and p["n"]=="GND",p["xy"])
    a=(length-.6)*.5
    require(holes["PTH"][.6,x,round(y-a,4),x,round(y+a,4)]==1,("GCT slot",x,y))
    t=sh.Point(x,y)
    q=aperture(paste,t,r)
    for geom in (q,aperture(mask_t,t,r),aperture(mask_b,t,r)):
        require(dims(geom)[0]==1. and abs(dims(geom)[1]-length-.40)<.009 and
                geom.centroid.distance(t)<.00001,(x,y,dims(geom)))
    # Conditional process check. Compare available alloy to 75% geometric
    # occupancy at nominal laminate even with a solid plug to z = 0.95 mm.
    # Neither barrel wetting nor a joint acceptance standard follows from volume.
    area=.6*(length-.6)+pi*.3**2
    for thick,stencil,fraction in product((1.44,1.60,1.76),(.10,.12,.15),(.45,.55)):
        available=q.area*stencil*fraction
        ideal=max(0.,.75*thick-.95)*area
        slots.append(dict(x_mm=x,y_up_mm=y,slot_mm=length,ring_mm=.26,mask_land_mm=.2,
            thickness_mm=thick,recess_mm=round(thick-.95,4),stencil_mm=stencil,alloy_fraction=fraction,
            area_mm2=round(q.area,5),alloy_mm3=round(available,6),ideal_minimum_mm3=round(ideal,6),
            insufficient_even_ideal=available<ideal))
require(len(slots)==72 and all(s["insufficient_even_ideal"]for s in slots if s["thickness_mm"]>=1.60),"stake volume")
table(root/"usb-shell.csv",slots)

# Owner patch on the top. Include component tolerance, 0.15 mm placement,
# 0.05 mask and 0.025 etch. Keep at least 0.4 mm of exposed toe.
r="U401"
require(r not in cpl and parts[r]["MPN"]=="PA1616D" and not art("gtp",".C",r)and not art("gbp",".C",r),r)
require(pins[r]["1"]=="GPS_3V3" and "NRESET" in pins[r]["2"] and
        pins[r]["4"]=="/GPS/VBACKUP" and pins[r]["11"]=="GPS_ANT_RF_BIASED" and
        pins[r]["13"]=="GPS_PPS_RAW","CDTop orientation")
patch=art("gtl",".P",r)
require(len(patch)==20,("PA1616D pads",len(patch)))
toes=[]
for p in sites(r):
    if not p["num"]:
        hole(p,1.20,False)
        require(point(p)==(54.5,-8.55),"antenna relief")
        continue
    i=int(p["num"])
    x,y=point(p)
    require(x==(46.70 if i<=10 else 62.30) and -y==2.25+1.5*(min(i,21-i)-1)
            and p["size"]==[2.,1.],("CDTop",i))
    t=sh.Point(x,y)
    a=aperture(patch,t,r)
    op=aperture(mask_t,t,r)
    require(dims(a)==(2.,1.) and op.intersection(a).area>1.9,(i,dims(op)))
    toe=min(max(abs(s-54.5)for s in (q.bounds[0],q.bounds[2]))-pen for q,pen in ((a,.025),(op,.05)))-8.10-.15
    require(toe>=.4,("tip access",i,toe))
    toes.append(dict(pad=i,net=p["n"],x_mm=x,y_up_mm=y,exposed_toe_mm=round(toe,6),
                     accessible_width_mm=.9,owner="U401 only",paste_mm2=0))
table(root/"owner-access.csv",toes)

# 885 series, p.3. Check both ends after rotation. The inferred alloy
# volume is an SPI challenge only. Wettable-end dimensions and Cu heat
# spreading still need supplier evidence.
fuses=[]
for ref,part,branch in (("F101","0885001.DR","FUSED_12V"),("F1101","08851.25DR","DISPLAY_FUSED_RAW")):
    require(parts[ref]["MPN"]==part and pins[ref]=={"1":"RAW_12V","2":branch},ref)
    foil=art("gtl",".P",ref)
    windows=art("gtp",".C",ref)
    require(len(foil)==2 and len(windows)==8 and len(sh.get_parts(sh.union_all(windows)))==8,ref)
    gap=foil[0].distance(foil[1])
    require(4.90<=gap<=4.95,ref)
    for p in sites(ref):
        if not p["num"]:continue
        t=sh.Point(*point(p))
        q=aperture(foil,t,ref)
        opening=aperture(mask_t,t,ref)
        panes=[a for a in windows if a.intersects(q)]
        require(len(panes)==4 and all(dims(a)==(1.42,1.90)for a in panes),ref)
        u=sh.union_all(panes)
        require(q.contains(u)and opening.contains(u)and abs(u.area-10.792)<1.e-5,ref)
        w,h=dims(q)
        require(5.60<=w<=5.65 and 7.23<=h<=7.28,ref)
        allowance=min(w-5.60,5.65-w,h-7.23,7.28-h,gap-4.90,4.95-gap)
        require(allowance>.02499,"885 centring")
        fuses.append(dict(ref=ref,pad=p["num"],x_mm=t.x,y_up_mm=t.y,L_mm=w,W_mm=h,gap_mm=round(gap,4),
                nominal_dimensional_room_mm=round(allowance,5),pad_mm2=round(q.area,6),
                windows=len(panes),paste_mm2=round(u.area,6),area_percent=round(u.area/q.area*100,4),
                window_edge_mm=round(q.boundary.distance(u),6),reference_Cu_um=35,design_Cu_um=70,
                within_reference_Cu=abs(70-35)<=1.8))
require(len(fuses)==4 and not any(p["within_reference_Cu"] for p in fuses),"foil mismatch control")
table(root/"fuse-print.csv",fuses)
output(root/"interfaces.json",dict(Micro_Fit_contacts=42,WR_PHD_contacts=4,
    WR_PHD_cases=len(probes),min_WR_PHD_guarded_diametral_mm=min(p["diametral_allowance_mm"]for p in probes if p["incoming_gate"]),
    min_edge_budget_mm=min(h["reserve_to_10p16_after_200plus75um_mm"]for h in headers if h["n_peg"]),
    GNSS_toe_min_mm=min(i["exposed_toe_mm"]for i in toes),
    USB_process_trials=len(slots),USB_insufficient_ideal=sum(s["insufficient_even_ideal"]for s in slots),
    F101_F1101_windows=sum(k["windows"]for k in fuses),JLC_stack_accepted=False,
    disposition="HOLD. Check all nine headers with mating and insertion gauges. Qualify selective solder of the four shell joints, thermal profile and fuse coordination on actual copper."))
print("Studied 9 headers, 20 owner pads, 4 shield joints and 4 fuse pads")
