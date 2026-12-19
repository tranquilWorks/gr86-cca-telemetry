"""Independent CAM, aperture, clearance, component and fixture measurements. Run with CAM Python."""
from collections import Counter,defaultdict
from itertools import product
import json
import math
from pathlib import Path
import sys
import zipfile

from gerbonara import GerberFile
import shapely as sh
from shapely.affinity import rotate

from results import HOME, BASE, read, require, fitted, output, table, sha
from selection import GEOMETRY, LAND, CENTERS, PROTECTED, expand
sys.path.insert(0,str(HOME.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
from cam_geometry import object_shape

work=Path(sys.argv[1]).resolve()
board=json.loads((work/'evidence/board.json').read_text())
parts,pins=fitted()
factory=expand(read(HOME/'assembly/BOM.csv'))
smt={r["Designator"]:r["Layer"] for r in read(HOME/"assembly/SMT.csv")}
focus=set(json.loads((HOME/'delta.json').read_text())['selected'])|set(CENTERS)|set(PROTECTED)|set(LAND)
facts=json.loads((HOME/"checks/ipc.json").read_text())
require(sha(HOME/"checks/test.d356")==facts["test_sha256"],"D-356 identity")
with zipfile.ZipFile(HOME/"checks/plots-HOLD.zip") as pkg:
    require(len(pkg.namelist())==15,"plot count")
    for k in pkg.namelist():
        p=work/"readback/films"/Path(k).name
        require(pkg.read(k)==p.read_bytes() and ("film_sha256" not in facts or p.name not in facts["film_sha256"] or
                facts["film_sha256"][p.name]==sha(p)),k)

def layer(ext):
    return GerberFile.open(next((work/"readback/films").glob("*."+ext))).objects

def native(p):
    return sh.union_all([sh.Polygon([(x,-y) for x,y in a]) for a in p["poly"] if len(a)>=3])

def disk(pt,r):
    return sh.Point(pt[0],-pt[1]).buffer(r,quad_segs=48)

viaholes=[disk(v["xy"],v["d"]/2) for v in board["v"]]
holes=sh.STRtree(viaholes)
def closest(tree,q):
    i=tree.nearest(q)
    return i,q.distance(tree.geometries[i])

def raw(l):
    for t in board["t"]:
        if t["l"]==l:
            yield t["n"],"track",sh.LineString([(x,-y) for x,y in (t["a"],t["b"])]).buffer(t["w"]/2,quad_segs=48)
    for j,v in enumerate(board["v"]):
        yield v["n"],"via",disk(v["xy"],v["w"]/2)
    for p in board["p"]:
        if l in p["l"]:
            yield p["n"],p["ref"]+"."+p["num"],native(p)

def num(x):
    return round(float(x),6)

def mindist(q,features,tree,own):
    # Include the antipad boundary and unlike-net traces even when native DRC rounds up.
    for radius in (1.,4.,12.,30.,120.):
        keys=[i for i in tree.query(q.buffer(radius)) if features[i][0]!=own]
        if keys:
            d,i=min((q.distance(features[i][-1]),i) for i in keys)
            if d<radius:
                return num(d),features[i][0],features[i][1]
    raise ValueError(own)

lands=defaultdict(dict)
masks=defaultdict(dict)
apertures=defaultdict(list)
by_pad=[]
via_touch=[]
maskweb=[]
summary={}
for level,side,ext in [(0,"Top","t"),(5,"Bottom","b")]:
    mi=layer("g"+ext+"s")
    require(all(m.polarity_dark for m in mi),side+" mask polarity")
    mask=list(sh.get_parts(sh.union_all([object_shape(m) for m in mi])))
    masktree=sh.STRtree(mask)
    cu=layer("g"+ext+"l")
    for o in cu:
        if not isinstance(o.attrs,dict) or ".P" not in o.attrs:
            continue
        r,n,*_=o.attrs[".P"]
        if r in factory and n:
            lands[r][n]=sh.union_all([lands[r].get(n,sh.Polygon()),object_shape(o)])
    st=layer("g"+ext+"p")
    for o in st:
        r,=o.attrs[".C"]
        require(smt.get(r)==side and o.polarity_dark,(r,side))
        apertures[r].append(object_shape(o))
    require({o.attrs[".C"][0] for o in st}=={r for r,s in smt.items() if s==side},side)
    summary[side]=dict(paste_objects=len(st),paste_sites=len({o.attrs[".C"][0] for o in st}),
                       openings=len(mask),mask_objects=len(mi),copper_objects=len(cu))
    for v,h in zip(board["v"],viaholes):
        idx,d=closest(masktree,h)
        if d<.251:
            via_touch.append(dict(side=side,net=v["n"],x_mm=v["xy"][0],y_mm=v["xy"][1],drill_mm=v["d"],
                                  annulus_OD_mm=v["w"],drill_to_mask_mm=num(d),open_mm2=num(h.intersection(mask[idx]).area),
                                  annulus_to_mask_mm=num(d-(v["w"]-v["d"])/2),
                                  action="filled and copper capped" if d-(v["w"]-v["d"])/2<.05 else "check tent registration or cap"))
    features=list(raw(level))
    tree=sh.STRtree([a[-1] for a in features])
    for r in sorted(smt):
        if smt[r]!=side:
            continue
        for n,q in sorted(lands[r].items()):
            if q.is_empty:continue
            ix=masktree.query(q,predicate="intersects")
            op=sh.union_all([mask[i] for i in ix])
            if op.is_empty:
                by_pad.append(dict(side=side,reference=r,pad=n,net=pins[r].get(n),land_mm2=num(q.area),mask_mm2=0))
                continue
            masks[r][n]=op
            stn=sh.union_all([x for x in apertures[r] if x.intersects(q)])
            near=closest(holes,q)[1]
            charge=stn
            net=pins[r].get(n,"")
            d,dnet,feature=mindist(q,features,tree,net)
            by_pad.append(dict(side=side,reference=r,pad=n,net=net,land_mm2=num(q.area),mask_mm2=num(op.area),
                               exposed_mm2=num(q.intersection(op).area),paste_mm2=num(charge.area),
                               exposed_paste_mm2=num(q.intersection(op).intersection(charge).area),
                               via_drill_mm=num(near),unlike_feature_mm=d,other_net=dnet,other_feature=feature))
    for r in ("U1301","U1401"):
        if smt[r]!=side:continue
        for n in ([3,5,8,9,10,12,13] if r=="U1301" else [9,10]):
            a,b=(masks[r][str(k)] for k in (n,n+1))
            u,v=(sh.union_all([p for p in apertures[r] if p.intersects(lands[r][str(k)])]) for k in (n,n+1))
            require(u.distance(v)>.18 and not u.is_empty and not v.is_empty,(r,n))
            maskweb.append(dict(ref=r,first=n,second=n+1,mask_mm=num(a.distance(b)),stencil_mm=num(u.distance(v)),
                                copper_mm=num(lands[r][str(n)].distance(lands[r][str(n+1)])),
                                process="common mask, separate paste" if a.intersects(b) else "separate mask and paste"))

require(len(apertures)==356 and "U401" not in apertures and "C407" not in apertures,"factory paste")
require({r["reference"] for r in by_pad}==set(smt),"SMT label coverage")
require(all(r.get("exposed_paste_mm2",0)>0 for r in by_pad),"A pad lacks stencil or exposed copper")
require(len(by_pad)==1020,"pad group drift")
table("checks/pad-audit.csv",by_pad)
table("checks/fine-pitch.csv",maskweb)
table("checks/via-openings.csv",via_touch)
print("Film inspection",summary,len(by_pad),"pad groups",len(via_touch),"via openings within 0.251 mm")
print("Paste or mask exceptions",[(r["reference"],r["pad"]) for r in by_pad if not r.get("exposed_paste_mm2")][:32])

# Center-to-center pitch is gap plus one full axial pad length. Dimensions
# below come from the independent Gerber shapes, including oblique C506.
ranges={"CPF_0603":((.8,.8),(1.,1.),(.7,1.1)),
        "TNPW_1206":((1.75,1.75),(1.15,1.15),(1.80,1.80)),
        "TNPW_0805":((1.,1.),(.90,.90),(1.45,1.45)),
        "TNPW_0603":((.70,.70),(.90,.90),(1.,1.)),
        "CRCW_0603":((.75,.75),(.75,.75),(1.,1.)),
        "WE_HCI1365":((6.,6.),(4.5,4.5),(5.,5.)),
        "TDK_C3216_683":((2.,2.4),(1,1.2),(1.1,1.6)),
        "MURATA_GCM18_1U":((.6,.8),(.6,.7),(.6,.8)),
        "AVX_TCJ_B":((1.2,1.2),(1.4,1.4),(2.8,2.8)),
        "PANASONIC_C65":((2.1,2.1),(3.5,3.5),(1.6,1.6)),
        "TDK_C3225_225":((2,2.4),(1,1.2),(1.9,2.5)),
        "TDK_C1608_682":((.6,.8),(.6,.8),(.6,.8)),
        "KEMET_C0G_0603":((.65,.65),(.95,.95),(1.,1.)),
        "TDK_CGA6_336":((2,2.4),(1,1.2),(1.9,2.5)),
        "SEMCO_3225_J":((1.69,1.81),(1.32,1.44),(2.74,2.86)),
        "ROHM_KTR03":((1.,1.),(.5,.5),(.8,.8)),
        "TDK_CGA3_103":((.60,.80),(.60,.80),(.60,.80)),
        "SEMCO_1608":((.63,.73),(.71,.81),(.80,.90)),
        "LITTELFUSE_SMCJ_A":((0,4.2),(2.4,4),(3.3,5)),
        "LITTELFUSE_SMCJ_CA":((0,4.2),(2.4,4),(3.3,5)),
        "VISHAY_WSL2512_18":((4.06,4.06),(1.65,1.65),(3.68,3.68))}
# Body L min/max, body W min/max, band min/max. mm. Bracket the projection
# across the short terminal, minimum wettable strip and maximum package.
# C65 effective tab model. C = 7.3 +/- 0.2, width 0.6..0.8. P is a reference.
# Apply 0.25 mm allowance to P=2.1. Incoming tab projection >=2.3 mm per side is a hold point.
bodies={"CPF_0603":(1.45,1.65,.7,.9,.1,.5),
        "TNPW_1206":(3.,3.3,1.45,1.75,.25,.75),
        "TNPW_0805":(1.9,2.1,1.10,1.40,.20,.60),
        "TNPW_0603":(1.50,1.60,.75,.95,.1,.5),
        "CRCW_0603":(1.50,1.65,.75,.95,.1,.5),
        "WE_HCI1365":(12.,14.,2.,4.,1.5,2.5),
        "TDK_C3216_683":(3.,3.6,1.4,1.9,.2,1.30),
        "MURATA_GCM18_1U":(1.50,1.70,.70,.90,.20,.50),
        "AVX_TCJ_B":(3.3,3.7,2.,2.4,.60,1.1),
        "PANASONIC_C65":(7.10,7.50,.60,.80,2.30,2.9),
        "TDK_C3225_225":(2.8,3.6,2.2,2.8,.2,.8),
        "TDK_C1608_682":(1.5,1.7,.70,.90,.20,.70),
        "KEMET_C0G_0603":(1.45,1.75,.65,.95,.20,.50),
        "TDK_CGA6_336":(2.8,3.6,2.2,2.8,.2,.8),
        "SEMCO_3225_J":(2.9,3.5,2.3,2.7,.30,.90),
        "ROHM_KTR03":(1.50,1.70,.70,.90,.1,.5),
        "TDK_CGA3_103":(1.50,1.70,.70,.90,.20,.70),
        "SEMCO_1608":(1.50,1.70,.70,.90,.10,.50),
        "VISHAY_WSL2512_18":(6.096,6.604,2.926,3.434,.508,1.016),
        "LITTELFUSE_SMCJ_A":(7.75,8.13,2.90,3.20,.76,1.52),
        "LITTELFUSE_SMCJ_CA":(7.75,8.13,2.90,3.20,.76,1.52)}
for items in (ranges,bodies):items["SEMCO_3225_V"]=items["SEMCO_3225_GPS"]=items["SEMCO_3225_J"]
for items in (ranges,bodies):items["SEMCO_1608_EN"]=items["SEMCO_1608"]
for items in (ranges,bodies):items["MURATA_GCM18_1U_I32"]=items["MURATA_GCM18_1U"]
bodies["C907"]=(1.8,2.2,1.1,1.4,.1,.65)
ranges["CS2012_475"]=((.9,.9),(1.,1.),(1.45,1.45))
for ref in ("C1407","C503","CS2012_475"):bodies[ref]=bodies["C907"]
ranges["WSL1206"]=((1.80,1.80),(1.65,1.65),(1.93,1.93))
bodies["WSL1206"]=(2.946,3.454,1.346,1.854,.254,.762)
# Inspect legacy copper again, even when only the order code changed. The
# family ranges below bound physical electrodes. They are separate from any
# manufacturer's reflow pattern and the contract assembler's process.
inherited={
    **dict.fromkeys("R1121".split(),"RT1206"),
    **dict.fromkeys("R1122 R1123 R1205 R1213 R103 R501 R503 R161 R169 R121 R133 R134 R132 R124 R129 R137".split(),"RT0603"),
    **dict.fromkeys("R1131".split(),"PTFR0603"),
    **dict.fromkeys("R1101".split(),"PTFR0805"),
    **dict.fromkeys("R115 R116".split(),"HVCB0603"),
    **dict.fromkeys("R505".split(),"RT0805"),
    **dict.fromkeys("R511 R513 R521 R523".split(),"RNCF0805"),
    **dict.fromkeys("R512 R522 R514 R524 R162 R155 R156 R168".split(),"RNCF0603"),
    **dict.fromkeys("R160".split(),"RN73C2A"),
    **dict.fromkeys("R153 R131 R136".split(),"WSLP0603"),
    **dict.fromkeys("R165".split(),"CRM2512"),
    "C166":"TDK_C3216_683",
    **dict.fromkeys(["C151","C155","C157","C201","C803"],"TY_3225"),
    "C801":"KEMET_0805",
}
bodies.update(
    RT0603=(1.5,1.7,.7,.9,.10,.40),RT0805=(1.9,2.1,1.15,1.35,.15,.55),
    RT1206=(3.0,3.2,1.5,1.7,.20,.60),HVCB0603=(1.47,1.85,.67,.93,.12,.50),
    RNCF0603=(1.45,1.65,.70,.90,.10,.50),RNCF0805=(1.85,2.15,1.1,1.4,.20,.60),
    PTFR0603=(1.4,1.8,.6,1.,.10,.50),PTFR0805=(1.8,2.2,1.05,1.45,.2,.6),
    RN73C2A=(1.8,2.2,1.05,1.45,.2,.6),WSLP0603=(1.266,1.774,.506,1.014,.127,.635),
    CRM2512=(6.1,6.5,2.9,3.3,.4,2.),TY_3225=(2.9,3.5,2.3,2.7,.3,.9),
    KEMET_0805=(1.7,2.3,1.05,1.45,.25,.75))
ranges.update(WSLP0603=((.5,.5),(1.02,1.02),(1.02,1.02)),
              CRM2512=((2.7,2.7),(2.45,2.45),(3.70,3.70)),
              TY_3225=((1.8,2.7),(1.,1.5),(1.8,3.3)))
require(len(inherited)==46 and not set(inherited)&set(LAND),"legacy electrode inventory")
for ref,series in inherited.items():
    if ref.startswith("R"):require(parts[ref]["MPN"].startswith(series),(ref,series))
    if series=="TY_3225":require(parts[ref]["MPN"]=="MCAST32MSB7226KPNA01",ref)
require(parts["C166"]["MPN"]==parts["C159"]["MPN"]=="C3216C0G2A683JT000E" and
        parts["C801"]["MPN"]=="C0805C106J8RACAUTO","historic case")
dims=[]
require(len(apertures["Q153"])==3 and pins["Q153"]=={"1":"3V3_ENABLE","2":"GND","3":"3V3_DISCHARGE_GATE"},"DMN mapping")
for numpad,(xc,yc) in {"1":(49.,-43.025),"2":(49.,-44.925),"3":(51.,-43.975)}.items():
    pad=lands["Q153"][numpad]
    require(max(abs(x-y) for x,y in zip(pad.bounds,(xc-.45,yc-.4,xc+.45,yc+.4)))<.00004,"Q153 lands")
    require(min(a.symmetric_difference(pad).area for a in apertures["Q153"])<.001,"Q153 stencil")
    record,=[p for p in by_pad if p["reference"]=="Q153" and p["pad"]==numpad]
    require(record["via_drill_mm"]>=.10 and record["unlike_feature_mm"]>=.14999,"Q153 clearance")
require(len(apertures["U403"])==5 and pins["U403"]=={"1":"GPS_5V_IN","2":"GND","3":"3V3_VIN",
        "4":"unconnected-(U403-NC-Pad4)","5":"GPS_3V3"},"TPS709 pin order and EN")
for numpad,(xc,yc) in {"1":(37.70,-5.05),"2":(37.70,-6.00),"3":(37.70,-6.95),
                       "4":(40.30,-6.95),"5":(40.30,-5.05)}.items():
    pad=lands["U403"][numpad]
    require(max(abs(x-y) for x,y in zip(pad.bounds,(xc-.55,yc-.3,xc+.55,yc+.3)))<.00004,"DBV0005A lands")
    require(min(a.symmetric_difference(pad).area for a in apertures["U403"])<.001,"DBV stencil")
    record,=[p for p in by_pad if p["reference"]=="U403" and p["pad"]==numpad]
    require(record["via_drill_mm"]>=.37999 and record["unlike_feature_mm"]>=.19999,"DBV clearance")
from supervisor import NETS,PADS
require(len(apertures["U154"])==4 and pins["U154"]==NETS,"U154 pin order")
for n,(x,y,w) in enumerate(PADS,1):
    xc,yc=37.18-x,-4.96-y
    pad=lands["U154"][str(n)]
    require(max(abs(a-b) for a,b in zip(pad.bounds,(xc-.5*w,yc-.655,xc+.5*w,yc+.655)))<.00004,"U4 lands")
    require(min(a.symmetric_difference(pad).area for a in apertures["U154"])<.001,"U4 stencil")
    record,=[p for p in by_pad if p["reference"]=="U154" and p["pad"]==str(n)]
    require(record["via_drill_mm"]>=.19999 and record["unlike_feature_mm"]>=.14999,"U4 clearance")
for r in sorted((set(LAND)-{"D101","C407","Q153","U403","U154"})|set(inherited)|{"C102","C125","C126","C907","C503","C1407"}):
    spec=LAND.get(r,inherited.get(r,r))
    a,b=lands[r]["1"],lands[r]["2"]
    first,second=a.centroid,b.centroid
    angle=math.degrees(math.atan2(second.y-first.y,second.x-first.x))
    c=rotate(a,-angle,origin="centroid").bounds
    length,width=c[2]-c[0],c[3]-c[1]
    gap=first.distance(second)-length
    if r in inherited and spec in ranges:
        for value,(lo,hi) in zip((gap,length,width),ranges[spec],strict=True):
            require(lo-.00004<=value<=hi+.00004,(r,value,lo,hi))
    elif spec in GEOMETRY:
        for actual,required,(lo,hi) in zip((gap,length,width),GEOMETRY[spec][:3],ranges[spec],strict=True):
            require(abs(actual-required)<.00004 and lo-.00004<=actual<=hi+.00004,(r,actual,required))
    stencil=apertures[r]
    require(len(stencil)==2 and abs(stencil[0].area-stencil[1].area)<.00001 and
            all(min(q.hausdorff_distance(p) for p in stencil)<.0002 for q in (a,b)),r)
    require(abs(a.area-b.area)<.00001,(r,"unbalanced copper"))
    L0,L1,W0,W1,T0,T1=bodies[spec]
    # ±50 um placement error. Largest of 25 um copper retreat or 50 um mask
    # shift from nominal. Intersection is the larger loss. Include a 1 degree rotation.
    placement=.05+math.hypot(L1,W1)*math.sin(math.radians(.5))
    inner=gap/2+.05
    outer=gap/2+length-.05
    axial=min(min(x/2+d,outer)-max(x/2+d-e,inner)
              for x,d,e in product((L0,L1),(-placement,placement),(T0,T1)))
    transverse=min(min(w/2+d,width/2-.05)-max(-w/2+d,-width/2+.05)
                   for w,d in product((W0,W1),(-placement,placement)))
    toe=outer-(L1/2+placement)
    # Worst-case corner cutout allowance. Report side underhang separately.
    radius=GEOMETRY[spec][3] if spec in GEOMETRY else .25
    # Inscribe the guaranteed full-length rectangle in the rounded pad.
    # Clip the *land* edges, then intersect the actual terminal. Subtracting
    # two pad radii from a narrow centered lead would remove the lead itself.
    half_strip=width/2-.05-radius
    strip=min(min(w/2+d,half_strip)-max(-w/2+d,-half_strip)
              for w,d in product((W0,W1),(-placement,placement)))
    require(0<strip<=transverse+1e-9 and strip>=transverse-2*radius-1e-9,(r,strip))
    area=axial*strip
    require(axial>0 and transverse>0 and toe>0 and area>0,(r,axial,transverse,toe,area))
    pr=[p for p in by_pad if p["reference"]==r]
    near_via=min(p["via_drill_mm"] for p in pr)
    near_copper=min(p["unlike_feature_mm"] for p in pr)
    require(near_via>=.10 and near_copper>=.14999,(r,near_via,near_copper))
    dims.append(dict(ref=r,MPN=parts[r]["MPN"],drawing=spec,gap_mm=num(gap),length_mm=num(length),width_mm=num(width),
                     min_axial_overlap_mm=num(axial),min_transverse_overlap_mm=num(transverse),inner_strip_mm2=num(area),inner_strip_width_mm=num(strip),
                     min_toe_mm=num(toe),min_side_land_mm=num(width/2-.05-W1/2-placement),
                     each_land_mm2=num(a.area),each_paste_mm2=num(stencil[0].area),
                     area_ratio_120um=num(stencil[0].area/(stencil[0].length*.12)),
                     each_100um_mm3=num(stencil[0].area*.1),each_120um_mm3=num(stencil[0].area*.12),
                     mask_web_mm=num(masks[r]['1'].distance(masks[r]['2'])),
                     via_drill_mm=near_via,unlike_copper_mm=near_copper))
table("checks/lands.csv",dims)
require(len(dims)==103,"two-terminal population")
print("Geometry passed",len(dims),"critical two-terminal sites")

# Independent fixture calculation at the actual bare extensions (F98).
courts={}
for r in sorted(set(factory)|{'U401','J201'}):
    fp=board['fp'][r]
    courts[r]=sh.union_all([sh.Polygon(t) for t in fp["court"] if len(t)>2])
    require(not courts[r].is_empty,r)
def nearest(r,shape):
    return min((shape.distance(courts[j]),j) for j in courts if j!=r and board['fp'][j]['l']==board['fp'][r]['l'])
fixture=[]
for old in read(BASE/'checks/07b/targets.csv'):
    ref,n=old["ref"],old["pad"]
    x,y=[float(old[k]) for k in ("x_mm","y_mm")]
    land,opening=lands[ref][n],masks[ref][n]
    stencil,=[a for a in apertures[ref] if a.intersects(land)]
    pt=sh.Point(x,-y)
    require(land.contains(pt) and opening.contains(pt) and not stencil.contains(pt),ref)
    center=board['fp'][ref]['xy'][0]
    length=1.80  # RNCF 16 maximum. Keep the broader envelope across drawing issues.
    near,other=nearest(ref,sh.Point(x,y))
    drift=.02+.50*math.tan(math.radians(2))
    room=abs(x-center)-length/2-.05
    tip=room-.15-.03-drift
    neighbor=near-.15-.20-drift
    shank=min(room-.20-drift,neighbor)
    paste=pt.distance(stencil)-.05-.03-drift
    edge=min(pt.distance(opening.boundary)-.05,pt.distance(land.boundary)-.025)-.03-drift
    require(tip>0 and shank>.075 and edge>.025 and paste>0,(ref,n,tip,shank,edge,paste))
    require(abs(edge-float(old["mask_etch_margin_mm"]))<.000001 and
            abs(paste-float(old["paste_margin_mm"]))<.000001,(ref,n))
    fixture.append(dict(reference=ref,pad=n,net=pins[ref][n],x_mm=x,y_mm=y,
                        tip_radius_mm=.03,registration_mm=.02,stroke_mm=.5,tilt_deg=2,shaft_radius_mm=.20,
                        nearest=other,court_distance_mm=num(near),tip_after_fillet_mm=num(tip),shaft_mm=num(shank),
                        reserve_mask_mm=num(edge),paste_space_mm=num(paste),old_100um_tip_pass=edge>.095))
table("checks/fixture.csv",fixture)
require(not all(r['old_100um_tip_pass'] for r in fixture),"coarse needle must be rejected")
# Compare the actual stamped copper regions. A projection through a body does not
# give access for a probe or a soldering iron.
deltas=json.loads((HOME/"delta.json").read_text())
env=deltas["envelopes"]
body=[]
for r in sorted(courts):
    fp=board["fp"][r]
    x,y=fp['xy']
    a,b=nearest(r,courts[r])
    row=dict(reference=r,side="Top" if fp['l']==0 else "Bottom",mpn=parts[r].get('MPN',""),
             x_mm=x,y_mm=y,rotation_deg=fp['angle'],court_gap_mm=num(a),nearest_court=b,
             court_minus_2x150um_mm=num(a-.30))
    if r in env:
        l,w,h=env[r]
        boxes=[]
        for plane in deltas["groups"].get(r,{"full":(l,w,h)}).values():
            u,v,_=plane[:3]
            dx,dy=plane[3:] or (0.,0.)
            if fp["l"]!=0:dy=-dy
            boxes.append(sh.box(x+dx-u/2,y+dy-v/2,x+dx+u/2,y+dy+v/2))
        rect=rotate(sh.union_all(boxes),
                    -fp["angle"],origin=(x,y))
        room,adj=nearest(r,rect)
        row.update(body_L_mm=l,body_W_mm=w,body_H_mm=h,body_to_nearest_court_mm=num(room),neighbor=adj,
                   body_minus_2x150um_mm=num(room-.30),own_court_covers=courts[r].covers(rect))
        require(courts[r].buffer(.000005).covers(rect),(r,"model axes, dimensions or offset"))
    body.append(row)
table("checks/fit.csv",body)
# Verify actual native GCT shell slots and posts. Length S is the z dimension,
# not the in-plane slot length. Account separately for the retained 0.95 mm stake.
usb=[p for p in board['p'] if p['ref']=='J1201' and max(p['drill'])>0]
require(Counter(tuple(p['drill']) for p in usb)==Counter({(.6,1.4):2,(.6,1.7):2,(.65,.65):2}),"USB drills")
require(all(p['num']=='S1' and p['n']=='GND' for p in usb if p['drill'][0]==.6),"shell net")
require(all(pins['J1201'][g+n]==net for g in ('A','B') for n,net in
            [('1','GND'),('4','USB_HOST_VBUS'),('6','USB_DP'),('7','USB_DM'),('9','USB_HOST_VBUS'),('12','GND')]),"USB pins")
require(abs(abs(usb[0]['xy'][0]-usb[1]['xy'][0])-5.78)<1e-6,"USB post pitch")
cap=[p for p in board['p'] if p['ref']=='C407']
require(all(p['drill']==[2.,1.] and p['size']==[2.75,1.75] for p in cap) and
        math.dist(*[p['xy'] for p in cap])==5 and board['fp']['C407']['l']==5 and
        next(p for p in cap if p['num']=='1')['xy']==[41.675,-5.63],"EDLC polarity, barrel, pitch or side")
require(all(r["drill_to_mask_mm"]>0 for r in via_touch),"unintended exposed drilled via")
touch,=[r for r in via_touch if r['x_mm']==69.7071 and r['y_mm']==39.9071 and r['side']=='Bottom']
require(touch['annulus_to_mask_mm']<0,"TP504 cap designation")
# Project actual top copper features into the ceramic-free interior between IMU pads.
# Do not infer an IMU inner keepout from top-layer DRC alone.
x,y=board['fp']['U1301']['xy']
interior=sh.box(x-.87,-y-.62,x+.87,-y+.62)
intrusions=[(n,r) for n,r,g in raw(0) if g.intersects(interior)]
output("checks/mechanical.json",dict(plots=summary,pad_groups=len(by_pad),critical=len(dims),bodies=len(env),
    contact_min_mm={k:min(q[k] for q in fixture) for k in ("reserve_mask_mm","paste_space_mm","shaft_mm")},
    C407=next(q for q in body if q["reference"]=="C407"),USB_drills=sorted([(p["xy"],p["drill"]) for p in usb]),
    all_vias=len(board["v"]),TP504=touch,cap_review_sides=sum(r['action'].startswith("filled") for r in via_touch),
    IMU_interior_track_pad_via=intrusions))
print("F98 contacts verified",len(fixture),"fit rows",len(body),"IMU interior track/pad/via intrusions",intrusions)
