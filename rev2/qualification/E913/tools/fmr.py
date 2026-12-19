"""FMR lead and plated slot fit. Read actual G85 output, mask openings and copper on each side."""
from math import atan2, cos, degrees, hypot, radians, sin, sqrt
from pathlib import Path
import json
import sys
from itertools import product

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
require(parts["C407"]["MPN"]=="FMR0H104ZF" and
        pins["C407"]=={"1":"/GPS/GPS_STORE","2":"GND"},"polarity")
slots=read_excellon(src/"GR86_Rev1-PTH.drl","PTH",6)
pitch=5.
centers=((41.675,5.63),(36.675,5.63))
# The lower permitted finished opening has both dimensions reduced by 80 um.
# For a capsule, reducing either dimension monotonically shrinks the aperture.
# Use the largest terminal section on BOTH legs. The exact part sheet of
# 17 Dec gives max LT1=0.6, LT2=0.5, G=0.5 mm, spacing 5 +/-0.5.
def fit(length,width,pitch_error,dx,dy,align,theta,w,t):
    rad=(width-.08)/2
    travel=(length-width)/2
    tx,ty=cos(radians(theta)),sin(radians(theta))
    return rad-max(hypot(max(0,abs(pitch_error/2+dx+x*tx-y*ty)-travel),dy+x*ty+y*tx)
                   for x,y in product((-w/2,w/2),(-t/2,t/2)))-align


def fit_grid():
    for name,length,width in (("E911",1.,1.),("round trial",1.2,1.2),
                              ("slot trial",1.8,.9),("E913",2.,1.)):
        for w,t in ((.60,.50),(.50,.60)):
            for s,x,y,angle in product((-.50,0,.50),(-.05,.05),(-.05,.05),range(-5,6)):
                radius=fit(length,width,s,x,y,.025,angle,w,t)
                yield dict(option=name,length_mm=length,width_mm=width,lead_width=w,lead_thickness=t,
                           lead_pitch=pitch+s,hole_dx=x,hole_dy=y,rotation=angle,assembly_radius=.025,
                           reserve_mm=radius)


rows=list(fit_grid())
table("checks/FMR-fit.csv",rows)
extrema={}
for name in sorted({r["option"] for r in rows}):
    sub=[r["reserve_mm"] for r in rows if r["option"]==name]
    extrema[name]=dict(minimum_mm=min(sub),misses=sum(v<=0 for v in sub),n=len(sub))
require(len(rows)==1056 and extrema["E911"]["minimum_mm"]<0 and extrema["E913"]["minimum_mm"]>.030,"insertion")
# Full continuous bound, independent of the sampled angles. The 5 degree
# term bounds either transverse projection, with X and Y signs independent.
# Reserve the exact support of the 25 um-radius residual assembly disk.
corner=.30+.25*sin(radians(5))
strict=.46-hypot(max(0,.25+.05+corner-.50),.05+corner)-.025
require(strict>.035,strict)
# Even without the 5 deg assumption the full lead diagonal fits with the
# nominal midline registered, including the manufacturer's drill tolerance.
centred=.46-hypot(.30,.25)-.05
require(centred>0,centred)
# Counterexample independent of registration or tolerance on the legacy drill:
# two aligned rectangular blades at the maximum pitch, G=0.50 and widths
# 0.60 and 0.50. Equal offset is not assumed. The total play must absorb 0.5 mm.
round_play=sum(sqrt(.50**2-(.50/2)**2)-a/2 for a in (.60,.50))
require(round_play<.5,"sealed holes should fail")
# A blade can twist relative to the line through the two lead centres.
# Rotation of that LINE also moves each centre. Bound both motions, with a
# separate residual disk for centring, straightness and tilt through the PCB.
poses=[]
for yaw in (0.,.25,.50,.75,1.,2.,3.,5.):
    # x shift in addition to half the pitch deviation. y is the full
    # transverse shift. Only TOTAL blade angle is allowed to reach 5 degrees.
    dx=2.75*(1-cos(radians(yaw)))
    dy=2.75*sin(radians(yaw))
    lower=.46-hypot(max(0,.25+dx+.05+corner-.50),.05+dy+corner)-.025
    # Independent corner witness: short axis of a 0.50 x 0.60 blade
    # along x, maximum pitch, adverse hole XY and transverse centring.
    witness=fit(2.,1.,.50,.05-dx,.05+dy+.025,0,yaw,.50,.60)
    center=.25+hypot(dx,dy)+.025
    poses.append(dict(yaw_deg=yaw,extra_axial_mm=dx,transverse_mm=dy,
                      insertion_bound_mm=lower,single_pose_mm=witness,tip_offset_bound_mm=center,
                      admitted=yaw<=.50))
require(all(r["insertion_bound_mm"]>.020 and r["tip_offset_bound_mm"]<.30
            for r in poses if r["admitted"]),"blade twist plus pair rotation")
require(poses[-1]["single_pose_mm"]<0,"negative yaw control")
table("checks/FMR-pose.csv",poses)
# Limit the fitted package body centre INCLUDING mould-to-lead offset.
# Do not use the package centre for hole alignment. The neighbouring body
# must remain within its displaced courtyard on the rear.
body=sh.box(39.175-5.5,5.63-3.5,39.175+5.5,5.63+3.5)
def clearance_to_body(part):
    return min(body.distance(sh.Polygon([(x,-y) for x,y in q])) for q in part["court"])
gap,rear=min((clearance_to_body(d),ref) for ref,d in board["fp"].items()
             if d["l"]==5 and d["court"] and not d["dnp"] and ref!="C407")
reserve=gap-.15-.15-2*hypot(5.5,3.5)*sin(radians(.50)/2)
require(reserve>.16 and rear=="R412",(reserve,rear))
# A wider trial preserves nominal ring and the 2:1 slot ratio, but collides
# with two conductors. Compute the supporting distance on each segment.
traces=json.loads((work/"geometry.json").read_text())['t']
cases=[]
for k,net,layer,origin in ((1,'3V3_VIN',0,[44.1,-5.]),(2,'3V3_ISO_ENABLE',3,[33.35,-6.8])):
    t,=[r for r in traces if r['n']==net and r['l']==layer and r['a']==origin]
    edge=sh.LineString([t['a'],t['b']])
    cx,y=centers[k-1]
    for width in (1.,1.05,1.10):
        sx,sy=width+.375,width/2+.375
        # Preserve the radius ratio when resizing in KiCad.
        radius=.40*(2*sy)/1.75 if k==1 else sy
        # Rounded rectangle = inner rectangular core expanded by the radius.
        dx,dy=sx-radius,sy-radius
        core=sh.box(cx-dx,-y-dy,cx+dx,-y+dy) if dy else sh.LineString([(cx-dx,-y),(cx+dx,-y)])
        gap=edge.distance(core)-radius-t['w']/2
        cases.append(dict(C407_pad=k,net=net,layer=layer,hole_width_mm=width,
                          copper_length_mm=2*sx,copper_width_mm=2*sy,edge_gap_mm=gap,rule_mm=.15))
        if width==1.: require(gap>.18,"minimum clearance at selected size")
        if width==1.10: require(gap<.15,"larger slot should fail")
table("checks/FMR-copper.csv",cases)
layers={}
for side,layer,ext in (("Top",0,"t"),("Bottom",5,"b")):
    cu=GerberFile.open(next(src.glob("*.g"+ext+"l")))
    mask=GerberFile.open(next(src.glob("*.g"+ext+"s")))
    def land(i):
        return sh.union_all([object_shape(o) for o in cu.objects if isinstance(o.attrs,dict) and
                              list(o.attrs.get(".P",()))[:2]==["C407",str(i)]])
    openings=sh.union_all([object_shape(o)for o in mask.objects if o.polarity_dark])
    for i,(x,y) in enumerate(centers,1):
        slot,=[h for h in slots if h.coordinates()==(1.,x-.5,y,x+.5,y)]
        foil=land(i)
        axis=sh.LineString([slot.start,slot.end])
        require(foil.contains(axis) and openings.contains(axis),side)
        ring=axis.distance(foil.boundary)-.5
        # The support of a slotted hole in every direction is a convex combination
        # of the two axial half-extents. Inflation by 65 um bounds independent +130 um.
        finished=ring-.065-hypot(.05,.05)-.025
        wet=axis.distance(openings.boundary)-.5-.065-hypot(.05,.05)-.05
        require(ring>.374 and finished>.21 and wet>.18,(side,i,ring,finished,wet))
        layers[f"{side} pad {i}"]=dict(ring_mm=ring,finished_model_mm=finished,exposed_mm=wet)
# Explicitly check top iron access to the protruding tails after the SMT run.
for i,(x,y) in enumerate(centers,1):
    def distance_to(part):
        return min(sh.Point(x,-y).distance(sh.Polygon(q)) for q in part["court"])
    sep,name=min((distance_to(d),ref) for ref,d in board["fp"].items()
                if d["l"]==0 and d["court"] and not d["dnp"])
    clearance=sep-1.0-.15-.10-.30
    require(clearance>.10,(i,name,sep))
    layers[f"Top pad {i}"].update(nearest_component=name,axis_to_courtyard_mm=sep,
                                 upright_tool_r1_after_placement_lead_and_alignment_mm=clearance)
# Evaluate the solder-fill extremes. JLCPCB must establish the actual profile
# and acceptable joint fill. Calculated free volume is not a solder recipe.
volume=[]
for d,t,lead in product((-.08,0,.13),(1.44,1.60,1.76),(.3*.3,.5*.4,.6*.5)):
    area=(1+d)+3.141592653589793*((1+d)/2)**2
    volume.append(dict(size_delta=d,board_mm=t,section_mm2=lead,barrel_void_mm3=(area-lead)*t))
table("checks/FMR-void.csv",volume)
output("checks/FMR.json",dict(footprint=parts["C407"]["Footprint"],negative_control_round_pitch_play_mm=round_play,
       grid=extrema,paired_lead_yaw_limit_deg=.5,blade_total_twist_limit_deg=5,
       residual_disk_including_tilt_mm=.025,pose_minimum_mm=min(r["insertion_bound_mm"] for r in poses if r["admitted"]),
       rear_neighbour=rear,rear_body_reserve_after_displacements_and_yaw_mm=reserve,
       continuous_margin_mm=strict,rotationally_free_centered_mm=centred,
       layers=layers,minimum_tail_at_0p25mm_standoff=4.-1.76-.25,
       maximum_installed_height_at_0p25mm_standoff=12.+.25,
       approval="HOLD. Confirm exact straight leads, finished slots, plated fill, polarity, solder process, actual case, charge and logistics."))
print("PASS C407",len(rows),"grid, continuous",strict,"round control",round_play)
