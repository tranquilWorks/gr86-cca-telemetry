"""Screen external access at the 52 factory secondary joints on E9.20."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import sys

from gerbonara import GerberFile
import shapely as sh

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path.insert(0,str(E/"factory"))
sys.path.insert(0,str(E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from model_check import xyz,bounds
from body_screen import project,allowance,swept
from cam_geometry import object_shape


def table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f,strict=True))


def bodies():
    rows=table(E/"factory/landmarks-HOLD.csv")
    sites={row["ref"]:row for row in rows}
    assert len(sites)==len(rows)==451
    shapes={}
    for row in sites.values():
        for key in "origin_x_mm origin_y_mm axis_x axis_y step_normal_z".split():
            row[key]=float(row[key])
        models=row["review_models"].split()
        assert [sha256((E/"cad/models"/name).read_bytes()).hexdigest()for name in models
                ]==row["model_sha256"].split(),row["ref"]
        for name in models:
            k=Path(name).stem
            if k in shapes:
                continue
            data=(E/"cad/models"/name).read_text()
            db=dict(re.findall(r"^#(\d+)\s*=\s*([^;]*);",data,re.M))
            vertices=re.findall(r"VERTEX_POINT\([^#]*#(\d+)",data)
            shapes[k]=bounds({xyz(db[i]) for i in vertices})
    parts=json.loads((E/"parts.json").read_bytes())
    base={r:project(m,shapes,parts[r])for r,m in sites.items()}
    envelope={r:swept(m,*base[r][:2]) for r,m in sites.items()}
    return sites,base,envelope


def pairs(base,envelope):
    result=[]
    for a,b in [("J706","R1215"),("J706","R1214"),("C407","R151"),("C405","L121")]:
        p,r,_=base[a]
        q,t,_=base[b]
        nominal=p.distance(q)
        def radial(xy,a):
            return nominal-allowance(r,xy,a)-allowance(t,xy,a)
        result.append(dict(first=a,second=b,nominal_mm=nominal,radial_50um_1deg_mm=radial(.05,1),
            radial_100um_2deg_mm=radial(.10,2),swept_100um_2deg_mm=envelope[a].distance(envelope[b]),
            status="HOLD"))
    assert min(r["radial_50um_1deg_mm"] for r in result)>0
    assert result[-1]["radial_100um_2deg_mm"]<0
    assert min(r["swept_100um_2deg_mm"] for r in result)>.1268
    return result


def key(g):
    return sha256(sh.normalize(g).wkb).digest()


def masks(work,extension):
    plans=[]
    for sub in ("readback","read10"):
        (path,)=(work/sub/"films").glob("*."+extension)
        items=GerberFile.open(path).objects
        assert items and all(g.polarity_dark for g in items)
        plans.append([object_shape(g) for g in items])
    assert Counter(key(g)for g in plans[0])==Counter(key(g)for g in plans[1])
    return list(sh.get_parts(sh.union_all(plans[0])))


def point_on_ring(origin,p,aperture,angle):
    """Midpoint of the exposed annulus along a ray in the unmirrored top view."""
    x,y=origin.coords[0]
    u,v=(math.cos(math.radians(angle)),math.sin(math.radians(angle)))
    ray=sh.LineString([(x,y),(x+5*u,y+5*v)])
    # Slots are straight-sided obrounds. Build in the actual drill frame.
    a,b=p["drill"]
    assert a==b or (a<b and p["ang"]==0)
    center=sh.LineString([(x,y-(b-a)/2),(x,y+(b-a)/2)]) if a!=b else origin
    hole=center.buffer(a/2,quad_segs=128)
    edge=ray.intersection(aperture)
    assert edge.geom_type=="LineString" and edge.covers(origin)
    side=ray.intersection(hole).length
    assert edge.length>side
    pt=ray.interpolate((side+edge.length)/2)
    assert aperture.contains(pt) and not hole.covers(pt)
    return pt,min(pt.distance(hole),pt.distance(aperture.boundary))


def padface(p):
    return sh.union_all([sh.Polygon([(u,-v)for u,v in part])for part in p["poly"]])


def target(j):
    return j["ref"],j["num"],*j["xy"]


def ids(p):
    return p["ref"]+"."+(p["num"] or "NPTH")


def compare_joints(sites,holes):
    seen=Counter((p["ref"],p["num"],p["n"],*p["xy"],*p["drill"],sites[p["ref"]]["face"])
                 for p in holes)
    rows=table(E/"checks/manual-joints-HOLD.csv")
    expected=Counter((j["ref"],j["pin"],j["net"],*(float(j[k])for k in ("x","y","drill_x","drill_y")),
                     {"Top":"F","Bottom":"B"}[j["face"]])for j in rows)
    assert len(rows)==len(seen)==sum(seen.values())==52 and seen==expected and all(j["status"]=="HOLD"for j in rows)


def joints(work,d,sites,base,envelope):
    holes=[p for p in d["p"] if p["attr"]==0]
    compare_joints(sites,holes)
    # Restore the prior D1001 position on this same pin geometry.
    # Keep the two adverse controls separate from the issued measurements.
    from shapely.affinity import translate
    own={(p["ref"],p["num"]):padface(p)for p in d["p"]if p["ref"] in ("D1001","J706")}
    for pin,leg,old,new in (("7","2",.213701,.322592),("6","1",.289235,.380142)):
        other=own["D1001",leg]
        contact=own["J706",pin]
        assert round(contact.distance(translate(other,xoff=-.106,yoff=.025)),6)==old
        assert round(contact.distance(other),6)==new and old<.30<new
    print("PASS J706.6 and .7 retain the two adverse D1001 positions and clearances")
    drawings={face:masks(work,ext) for face,ext in (("F","gts"),("B","gbs"))}
    lands=[(p,padface(p)) for p in d["p"] if p["poly"]]
    rows=[]
    for p in sorted(holes,key=target):
        a,num,x,y=target(p)
        face="F" if sites[a]["face"]=="B" else "B"
        same=[b for b in sites if sites[b]["face"]==face]
        pin=padface(p)
        others=[(z,ids(q))for q,z in lands if q is not p and (0 if face=="F" else 5) in q["l"]]
        g0,b0=min((pin.distance(base[b][0]),b)for b in same)
        gs,bs=min((pin.distance(envelope[b]),b)for b in same)
        gp,bp=min((pin.distance(z),b)for z,b in others)
        o=sh.Point(x,-y)
        opening,=[h for h in drawings[face] if h.covers(o)]
        rim=opening.intersection(pin)
        # Every foreign pad or hole, any other opening and the entire
        # continuously swept component footprint are conservative obstacles.
        obstacles=[*others,*[(envelope[b],b) for b in same],
                   *((h,"opening")for h in drawings[face] if h is not opening)]
        local=[(z,b) for z,b in obstacles if z.distance(o)<6.0]
        candidates=[]
        for angle in range(0,360,15):
            pt,spare=point_on_ring(o,p,rim,angle)
            clear,near=min((pt.distance(z),b) for z,b in local)
            assert clear+pt.distance(o)<6.0
            if spare>.060:
                candidates.append((clear,-angle,near,spare,pt.x,-pt.y))
        # Preserve the previously screened direction when the D1001
        # shift opens another equally clear contact on the same joint.
        prior={"6":225,"7":135}.get(num) if a=="J706" else None
        clear,angle,near,spare,px,py=max(candidates,
            key=lambda z:(round(z[0],7),-z[1]==prior,z[1]))
        if prior is not None:
            assert -angle==prior and clear>1.62022
        rows.append(dict(ref=a,pin=num,net=p["n"],x_mm=x,y_mm=y,solder_face=face,body=b0,
            nominal_body_mm=g0,swept_body=bs,swept_mm=gs,adjacent_pad=bp,pad_gap_mm=gp,
            direction_deg=-angle,contact_x_mm=px,contact_y_mm=py,contact_edge_mm=spare,
            edge_less_0p05_mm=spare-.05,edge_less_0p1_mm=spare-.10,obstruction=near,
            tip_clear_mm=clear,spare_0p5_mm=clear-.5-.1,
            spare_1p5_mm=clear-1.5-.1,status="HOLD"))
    return rows


def controls(d,sites):
    holes=[p for p in d["p"] if p["attr"]==0]
    def refuse(sites,holes):
        try:
            compare_joints(sites,holes)
        except AssertionError:
            return
        raise AssertionError("accepted wrong contact record")
    refuse(sites,holes[:-1])
    refuse(sites,[*holes,holes[0]])
    refuse(sites,[*holes[:-1],holes[0]])
    for arg in ({"xy":[0,0]},{"num":"wrong"},{"drill":[1.85,1.85]},{"n":"wrong"}):
        refuse(sites,[{**holes[0],**arg},*holes[1:]])
    for ref in ("J701","J706","J1201","C407"):
        side="B" if sites[ref]["face"]=="F" else "F"
        refuse({**sites,ref:{"face":side}},holes)
    print("PASS 11 altered joint, registration and mirror inventories refused")


def issue(name,rows,write):
    text=io.StringIO()
    out=csv.DictWriter(text,fieldnames=list(rows[0]),lineterminator="\n")
    out.writeheader()
    for row in rows:
        out.writerow({k:(round(v,6)+0.0 if isinstance(v,float) else v)for k,v in row.items()})
    path=HERE/(name+"-HOLD.csv")
    if write:
        path.write_bytes(text.getvalue().encode())
    assert path.read_bytes()==text.getvalue().encode(),name


def main(work,write):
    refs={
      E/"cad/GR86_Rev1.kicad_pcb":"2ab5be5a64c80f0f2a74e048dee976b81f4850d0efa3d2e983ef08b0670d77a7",
      E/"parts.json":"9b5f460b0ddf868c7cd64619a0f87ab24685702d7e3e2f52e0c3b9b0bb7d042d",
      E/"factory/landmarks-HOLD.csv":"58e70bb77d420eefdf0932dc7539d3652e19c131497a2136cecf2f7e32cdc085",
      E/"checks/manual-joints-HOLD.csv":"260a125baabd7b7795c785fe637a8c59c6ca033879e596ed6eeebb1c5e1cabae",
      work/"evidence/board.json":"bb140bcef8f30c64b0b713c52bd41eec89ac9c5779939802e54449a9c1c48e9e",
    }
    for path,expected in refs.items():
        assert sha256(path.read_bytes()).hexdigest()==expected,path
    d=json.loads((work/"evidence/board.json").read_bytes())
    sites,base,envelope=bodies()
    controls(d,sites)
    focus=pairs(base,envelope)
    rows=joints(work,d,sites,base,envelope)
    assert len(rows)==52 and Counter(v["solder_face"] for v in rows)=={"F":6,"B":46}
    for k in ("swept_mm","pad_gap_mm","contact_edge_mm","tip_clear_mm",
              "edge_less_0p05_mm","edge_less_0p1_mm","spare_0p5_mm","spare_1p5_mm"):
        value,ref,pin=min((v[k],v["ref"],v["pin"])for v in rows)
        print(k,round(value,6),ref,pin,"nonpositive",sum(round(v[k],6)<=0 for v in rows))
    assert min(v["spare_0p5_mm"]for v in rows)>.74
    assert min(v["swept_mm"]for v in rows)>.50
    assert min(v["pad_gap_mm"]for v in rows)>.32
    assert min(v["edge_less_0p05_mm"]for v in rows)>.04
    assert {(v["ref"],v["pin"],v["x_mm"],v["y_mm"]) for v in rows if v["spare_1p5_mm"]<=0}=={
        ("J203","2",15.54,38.5),("J1201","S1",23.82,-3.22)}
    assert all((round(v["edge_less_0p1_mm"],6)<=0)==(v["ref"]=="J1201")for v in rows)
    assert all(v["direction_deg"]=={"6":225,"7":135}[v["pin"]]for v in rows
               if v["ref"]=="J706" and v["pin"] in ("6","7"))
    issue("secondary",rows,write)
    issue("placement",focus,write)
    print("PASS 52 opposite-face screenings, four body pairs and adverse sensitivities. Physical fit HOLD.")


if __name__=="__main__":
    if not __debug__ or len(sys.argv)<2 or sys.argv[2:] not in ([],["--write"]):
        raise SystemExit("Use replay.sh with assertions enabled.")
    main(Path(sys.argv[1]),len(sys.argv)>2)
