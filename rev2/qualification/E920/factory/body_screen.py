"""Project all verified K9 and K10 local bounding boxes with both faces in one frame."""
from itertools import combinations
import json
import math
from pathlib import Path
import re

import shapely as sh
from model_patch import PATTERNS


def project(row,extents,part):
    x,y=row["origin_x_mm"],row["origin_y_mm"]
    ux,uy=row["axis_x"],row["axis_y"]
    sign=row["step_normal_z"]
    assert sign=={"F":1,"B":-1}[row["face"]]
    def rect(a,b):
        # Local Y = normal cross local X. A split housing and tails use
        # separate rectangles to avoid counting empty corners as material.
        xy=[(x+u*ux-sign*v*uy,y+u*uy+sign*v*ux) for u in a for v in b]
        return sh.convex_hull(sh.MultiPoint(xy))
    polygons=[]
    height=0
    for name in row["review_models"].split():
        a,b,z=extents[Path(name).stem]
        assert z[0]>=-1e-7 and z[1]>0,(name,z)
        height=max(height,z[1])
        polygons.append(rect(a,b))
    budget=re.match("([0-9.]+)",part.get("Height",""))
    if row["ref"]=="U151":
        # TI RTE0016F maximum package outline, not a nominal body.
        assert part["MPN"]=="TPS57112CQRTERQ1" and budget and float(budget[1])==.80
        assert row["review_models"]=="REVIEW_E920_RTE0016F.step" and abs(height-.80)<1e-6
        polygons.append(rect((-1.55,1.55),(-1.55,1.55)))
    assert not budget or height>=float(budget[1]),(row["ref"],height,budget[1])
    # Apply the project review allowances for generic ceramic and
    # resistor bodies even if an inherited solid is nominal only.
    land=part["Footprint"].split(":")[-1]
    if land in PATTERNS and land.startswith(("R_","C_")):
        w,h,t,offset=PATTERNS[land]
        polygons.append(rect((offset-w/2,offset+w/2),(-h/2,h/2)))
        height=max(height,t)
    outline=sh.union_all(polygons)
    assert outline.is_valid and not outline.is_empty
    radius=max(math.hypot(a-x,b-y)for a,b in sh.get_coordinates(outline))
    return outline,radius,height


def allowance(radius,xy,angle):
    assert radius>0 and xy>=0 and 0<=angle<=180
    return math.sqrt(2)*xy+2*radius*math.sin(math.radians(angle/2))


def swept(row,geometry,radius,xy=.10):
    """Enclose continuous ±2° rotation about the actual origin with XY uncertainty.

    Between consecutive half-degree samples each vertex arc differs from its
    chord by at most the sagitta at the farthest vertex. Inflate both axes by
    that bound. The convex hull includes all interpolated vertices and edges.
    """
    x,y=row["origin_x_mm"],row["origin_y_mm"]
    delta=xy+radius*(1-math.cos(math.radians(.25)))
    pieces=[]
    for poly in sh.get_parts(geometry):
        vertices=[]
        for half in range(-4,5):
            theta=math.radians(half*.5)
            u,v=math.cos(theta),math.sin(theta)
            for a,b in sh.get_coordinates(poly):
                cx=x+(a-x)*u-(b-y)*v
                cy=y+(a-x)*v+(b-y)*u
                vertices.extend((cx+i,cy+j)for i in (-delta,delta)for j in (-delta,delta))
        pieces.append(sh.convex_hull(sh.MultiPoint(vertices)))
    result=sh.union_all(pieces)
    assert sh.covers(result,geometry)
    return result


def screen(root,parts):
    assembly=json.loads((root/"assembly.json").read_bytes())
    extents=assembly["models"]
    rows=assembly["parts"]
    assert len(rows)==451 and len(extents)>145
    sites={m["ref"]:m for m in rows}
    assert len(sites)==451
    outline={r:project(m,extents,parts[r])for r,m in sites.items()}
    sweep={r:swept(m,*outline[r][:2])for r,m in sites.items()}
    # Keep the optical screen which rejected the former R531 site.
    # Translating the full enclosure is exact at unchanged origin angle.
    from shapely.affinity import translate
    assert sites["R531"]["face"]==sites["U501"]["face"]
    dx=14.300-sites["R531"]["origin_x_mm"]
    dy=-21.970-sites["R531"]["origin_y_mm"]
    prior=translate(sweep["R531"],xoff=dx,yoff=dy)
    overlap=prior.intersection(sweep["U501"]).area
    gap=sweep["R531"].distance(sweep["U501"])
    assert abs(overlap-.001417382064013505)<1e-9 and gap>.080,(overlap,gap)
    print("R531 to U501 prior overlap mm²",round(overlap,9),"retained swept gap mm",round(gap,9))
    close={r:[]for r in sites}
    count=0
    stress=0
    for a,b in combinations(sites,2):
        if sites[a]["face"]!=sites[b]["face"]:
            continue
        count+=1
        p,r,_=outline[a]
        q,s,_=outline[b]
        distance=p.distance(q)
        assert distance>0,(a,b,"model interference")
        base=distance-allowance(r,.05,1)-allowance(s,.05,1)
        severe=distance-allowance(r,.10,2)-allowance(s,.10,2)
        stress+=int(severe<=0)
        interval=sweep[a].distance(sweep[b])
        assert interval<=distance
        if interval<=1e-7:
            print("Review swept bounds",a,b,"overlap area mm2",sweep[a].intersection(sweep[b]).area)
        close[a].append((distance,base,severe,interval,b))
        close[b].append((distance,base,severe,interval,a))
    assert count==52031 and all(gap>1e-7 for v in close.values()for _,_,_,gap,_ in v)
    result={}
    for a,neighbors in close.items():
        pairs=[]
        for i in range(4):
            row=min(neighbors,key=lambda v:(round(v[i],8),v[-1]))
            pairs.append((round(row[i],6),row[-1]))
        (d,near),(nom,nom_near),(worst,worst_near),(gap,candidate)=pairs
        result[a]=dict(screen_height_mm=outline[a][2],body_neighbor=near,body_mm=d,
            sample_neighbor=nom_near,gap_at_50um_1deg_mm=nom,
            stress_neighbor=worst_near,gap_at_100um_2deg_mm=worst,
            swept_neighbor=candidate,swept_gap_mm=gap)
    assert allowance(2,0,0)==0 and abs(allowance(1,0,180)-2)<1e-12
    assert abs(allowance(2,.1,0)-math.sqrt(.02))<1e-12
    for col in ("body_mm","gap_at_50um_1deg_mm","gap_at_100um_2deg_mm","swept_gap_mm"):
        print("Projected",col,min((rec[col],a)for a,rec in result.items()))
    print("PASS",count,"same-face projections.",stress,"stress margins nonpositive. Qualification HOLD.")
    (root/"body.json").write_text(json.dumps(result))
