"""Reconcile each connector site with package NC, component-side layouts, copper and mating edge."""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import json
from math import sqrt, isclose
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

import shapely as sh
from gerbonara import GerberFile

E=Path(__file__).resolve().parents[1]
F=E.with_name("E914")
P=F/"package"
B=E.with_name("E913")
sys.path.insert(0,str(E.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from drill_artwork import read_excellon

# Molex SD-43045-001 H1, component side, mm. A, B and C are NOT interchangeable.
DRAWING={12:(21.65,15.,10.70),8:(15.65,9.,4.70),6:(12.65,6.,None),4:(9.65,3.,None)}
REFS={"F1":12,"J706":8,"J705":6,**{f"J70{i}":4 for i in range(1,5)}}


def check(v,why):
    if not v:
        raise ValueError(why)


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def save(data,path,write):
    import io
    s=io.StringIO()
    w=csv.DictWriter(s,data[0],lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    if write:
        path.write_text(s.getvalue())
    else:
        check(path.read_bytes()==s.getvalue().encode(),path)


def copper(board):
    layers=[]
    for layer in range(6):
        items=[(f"seg{i}",t["n"],t["w"]/2,sh.LineString([t["a"],t["b"]])) for i,t in enumerate(board["t"]) if t["l"]==layer]
        items.extend((f"via{i}",v["n"],v["w"]/2,sh.Point(v["xy"])) for i,v in enumerate(board["v"]))
        items.extend((p["ref"]+"."+p["num"],p["n"],0.,sh.union_all([sh.Polygon(q) for q in p["poly"] if len(q)>2]))
                     for p in board["p"] if layer in p["l"] and p["num"])
        for i,z in enumerate(board["z"]):
            if z["l"]==layer and z["fill"] and not z["keep"]:
                geom=sh.union_all([sh.Polygon(q).buffer(0) for q in z["fill"] if len(q)>2])
                items.append((f"zone{i}",z["n"],0.,geom))
        tree=sh.STRtree([x[-1] for x in items])
        layers.append((items,tree))
    return layers


def closest(layers,p,kind):
    core=sh.Point(p["xy"])
    pad=sh.Polygon(p["poly"][0])
    outer=kind=="PTH"
    bores=[]
    lands=[]
    for i,(items,tree) in enumerate(layers):
        limit=(.28 if i in (0,5) else .3) if outer else .2
        for token in tree.query(core,predicate="dwithin",distance=5.0):
            key,net,r,g=items[token]
            if outer and (net==p["n"] or key==p["ref"]+"."+p["num"]):
                continue
            gap=core.distance(g)-r-p["drill"][0]/2
            bores.append((round(gap-limit,6),i+1,key,limit,round(gap,6)))
            if outer:
                # A round pad uses its analytic radius. Bound the pin-1 rounded square by the exported polygon.
                delta=core.distance(g)-.775-r if p["num"]!="1" else pad.distance(g)-r
                lands.append((round(delta,6),i+1,key))
    return min(bores),min(lands) if outer else None


def run(board_path,tmp,write):
    data=board_path/"evidence/board.json"
    check(sha256(data.read_bytes()).hexdigest()=="18d74221de90e191eee006df5ab17aa1f1202fcdc19fe14e985a3919ccb96ebd","wrong CAM")
    board=json.loads(data.read_text())
    layers=copper(board)
    files=read(P/"review/film-hashes.csv")
    with ZipFile(P/"fabrication/E913-Gerber-NC-HOLD.zip") as z:
        check(len(z.namelist())==len(files)==15 and z.testzip() is None,"CAM members")
        for row in files:
            name=row["file"]
            raw=z.read(name)
            check(name==Path(name).name and sha256(raw).hexdigest()==row["sha256"],name)
            (tmp/name).write_bytes(raw)
    nc={k:Counter(h.coordinates() for h in read_excellon(tmp/f"GR86_Rev1-{k}.drl",k,6)) for k in ("PTH","NPTH")}
    check(nc["NPTH"].total()==21 and nc["PTH"].total()==861,"missing hits")
    outline=GerberFile.open(next(tmp.glob("*.gm1"))).objects
    lines=[sh.LineString([(o.x1,-o.y1),(o.x2,-o.y2)]) for o in outline if type(o).__name__=="Line"]
    hdr={x["ref"]:x for x in read(P/"review/headers.csv")}
    plan={(r["ref"],r["joint"]):r for r in read(P/"factory/manual-joints-HOLD.csv")}
    pos={x["Designator"]:x for x in read(P/"factory/CPL-HOLD.csv")}
    bom={x["Designator"]:x for x in read(P/"factory/BOM-HOLD.csv")}
    solid={x["reference"]:x for x in read(B/"checks/solids.csv")}
    fit={x["reference"]:x for x in read(B/"checks/fit.csv")}
    rows=[]
    holes=[]
    locations=[]
    for ref,n in REFS.items():
        mpn=f"043045{n:02}02"
        a,b,c=DRAWING[n]
        f=board["fp"][ref]
        x,y=f["xy"]
        rot=f["angle"]
        check(rot==(90 if ref in ("F1","J706") else 180) and f["l"]==0 and not f["dnp"],ref)
        check(bom[ref]["MPN"]==mpn and int(hdr[ref]["contacts"])==n and pos[ref]["Layer"]=="Top"
              and [float(pos[ref][k].removesuffix("mm")) for k in ("Mid X","Mid Y","Rotation")]==[x,-y,rot],ref)
        check(float(solid[ref]["L_mm"])>=a+.25 and solid[ref]["seated"]=="True",ref)
        length=(a+.25)/2+.1
        center=(0,y-b/2) if rot==90 else (x-b/2,89)
        # Left profile x runs 0.000002 to 0 mm in the plot. Allow three Gerber LSBs.
        wall,=[line for line in lines if all(line.distance(sh.Point(0,center[1]+v) if rot==90
                             else sh.Point(center[0]+v,89))<.000003 for v in (-length,length))]
        depth=round(wall.distance(sh.Point(x,y)),6)
        check(depth==float(hdr[ref]["row_edge_mm"]),ref)
        nominal=[2.15,b-2.15] if c else [b/2]
        if c:
            check(isclose(nominal[1]-nominal[0],c),ref)
        site=[p for p in board["p"] if p["ref"]==ref]
        check(len(site)==n+len(nominal) and {int(p["num"]) for p in site if p["num"]}==set(range(1,n+1)),ref)
        order=sorted([p for p in site if not p["num"]],key=lambda p:-p["xy"][1 if rot==90 else 0])
        for p in sorted(site,key=lambda p:int(p["num"] or 0)):
            X,Y=p["xy"]
            u,v=(round(y-Y,6),round(X-x,6)) if rot==90 else (round(x-X,6),round(y-Y,6))
            pin=p["num"]
            if pin:
                k=int(pin)-1
                expected=(3*(k%(n//2)),3*(k//(n//2)))
                kind,size,drill="PTH",1.55,1.02
                manual=plan[ref,pin]
                check(manual["MPN"]==mpn and manual["insert"]=="Top" and
                      [float(manual[k]) for k in ("native_X","native_Y","hole_X","hole_Y")]==[X,Y,drill,drill],ref)
                mark=pin
            else:
                j=order.index(p)
                expected=(round(nominal[j],6),-4.32)
                kind,size,drill="NPTH",3.,3.
                mark="latch"+str(j+1)
            check((u,v)==expected and p["size"]==[size,size] and p["drill"]==[drill,drill],(ref,pin))
            code=(drill,X,-Y,X,-Y)
            check(nc[kind][code]==1 and nc["NPTH" if pin else "PTH"][code]==0,(ref,mark))
            (slack,layer,near,limit,gap),land=closest(layers,p,kind)
            check(slack>=0 and (not land or land[0]>=.149-1e-5),(ref,pin,slack,land))
            # Through-hole range on NPTH is a stress only, never an offered latch process.
            holes.append(dict(ref=ref,mpn=mpn,feature=mark,process=kind,X_mm=X,Y_mm=Y,
                        u_mm=u,v_mm=v,finished_mm=drill,min_mm=round(drill-.05,3),max_mm=round(drill+.05,3),
                        general_d_min_slack_mm=-.030 if pin else "",general_d_max_slack_mm=-.080 if pin else "",
                        controlled_min_mm=.98 if pin else 2.975,controlled_max_mm=1 if pin else 3.025,
                        controlled_near_limit_mm=.01 if pin else .025,
                        unlike_layer=layer,unlike_feature=near,bore_gap_mm=gap,bore_guide_mm=limit,nominal_slack_mm=slack,
                        general_axis_stress_mm=round(slack-.065-.075*sqrt(2),6),
                        controlled_stress_mm=round(slack-(0 if pin else .0125)-.015-.005,6),
                        pad_gap_mm=land[0] if pin else "",pad_layer=land[1] if pin else "",pad_neighbor=land[2] if pin else "",
                        expanded_1p70_fixed_copper_mm=round(land[0]-.075,6) if pin else "",status="HOLD"))
        rows.append(dict(ref=ref,mpn=mpn,pins=n,latches=len(nominal),A_mm=a,B_mm=b,C_mm=c,
            edge_mm=depth,regular_CNC_slack_mm=round(10.16-depth-.2-.075,6),
            precision_CNC_slack_mm=round(10.16-depth-.1-.075,6),scored_slack_mm=round(10.16-depth-.4-.075,6),
            court_pair_150um_mm=fit[ref]["court_minus_2x150um_mm"],nearest_court=fit[ref]["nearest_court"],
            body_100um_2deg_mm=solid[ref]["lower_100um_2deg_mm"],nearest_body=solid[ref]["paired_100um_2deg"],
            body_source=solid[ref]["model"],alternative_SMT=f"043045{n:02}08",status="HOLD"))
        for dim,tol in [("pitch",.10),("row",.10),("B",.10),("latch_depth",.08),
                        ("latch_offset",.05 if n!=6 else .10), *(([("C",.08)]) if c else [])]:
            locations.append(dict(ref=ref,feature=dim,tolerance_mm=tol,
                                  independent_75um_axis_mm=round(tol-2*.075,6),
                                  proposed_15um_radial_mm=round(tol-2*.015,6),status="HOLD"))
    check(len(holes)==51 and sum(h["process"]=="PTH" for h in holes)==42,"pin inventory")
    for name,body in (("bores",holes),("headers",rows),("dimensions",locations)):
        save(body,E/"manufacturing"/(name+"-HOLD.csv"),write)
    print("PASS exact component-side XY, CPL, joints, drill type and outline. Seven headers, 42 PTH, nine NPTH. Fit HOLD.")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("board",type=Path)
    ap.add_argument("--write",action="store_true")
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.board,Path(tmp),args.write)
