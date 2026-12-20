"""All six layers and all neighbours for the proposed Micro-Fit OD change. No refill or edits."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import shapely as sh

E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E.with_name("E915")/"tools"))
from headers import copper, read, save, check, REFS


def main():
    path=Path(sys.argv[1])/"evidence/board.json"
    check(sha256(path.read_bytes()).hexdigest()=="18d74221de90e191eee006df5ab17aa1f1202fcdc19fe14e985a3919ccb96ebd","issued CAM")
    board=json.loads(path.read_bytes())
    layers=copper(board)
    pin={(p["ref"],p["num"]):p for p in board["p"] if p["ref"] in REFS and p["num"]}
    check(len(pin)==42,"unexpected pattern")
    table=[];actions=[]
    for row in read(E.with_name("E915")/"manufacturing/bores-HOLD.csv"):
        if row["process"]!="PTH":
            continue
        p=pin[row["ref"],row["feature"]]
        where=sh.Point(p["xy"])
        square=p["num"]=="1"
        shape=sh.Polygon(p["poly"][0]) if square else where
        neighbors=[]
        for layer,(features,tree) in enumerate(layers,1):
            for token in tree.query(where,predicate="dwithin",distance=5.):
                key,net,r,g=features[token]
                if net==p["n"] or key==p["ref"]+"."+p["num"]:
                    continue
                old=shape.distance(g)-r-(0 if square else .775)
                neighbors.append((round(old,6),layer,key,net,r,g))
        gap,layer,nearest,*_=min(neighbors,key=lambda x:x[:3])
        check((gap,layer,nearest)==(float(row["pad_gap_mm"]),int(row["pad_layer"]),row["pad_neighbor"]),row["ref"])
        fixed=0;zones=0
        for old,ly,key,net,r,g in sorted(neighbors,key=lambda x:x[:3]):
            new=round(old-.075,6)
            check(old>=.15,(p["ref"],p["num"],key,old))
            if new>=.15:
                continue
            zone=key.startswith("zone")
            fixed+=int(not zone);zones+=int(zone)
            line=sh.shortest_line(shape,g)
            dx,dy=[x-y for x,y in zip(line.coords[-1],line.coords[0])]
            length=(dx*dx+dy*dy)**.5
            # Direction away from pin. A shared endpoint, arc, zone or via cannot be
            # fixed by translating an isolated vertex. Validate the entire net after ECO.
            amount=.15-new
            actions.append(dict(pin=p["ref"]+"."+p["num"],pin_net=p["n"],layer=ly,feature=key,net=net,
                old_mm=old,trial_mm=new,need_mm=round(amount,6),width_mm=round(2*r,6) if not zone else "",
                nearest_X=round(line.coords[-1][0],5),nearest_Y=round(line.coords[-1][1],5),
                away_X=round(dx/length,5),away_Y=round(dy/length,5),
                action="refill and verify throat and return" if zone else "reroute with endpoints and neighbors",
                status="HOLD"))
        table.append(dict(pin=p["ref"]+"."+p["num"],net=p["n"],x=p["xy"][0],y=p["xy"][1],
             nearest=nearest,layer=layer,old_mm=gap,trial_mm=round(gap-.075,6),
             nearest_category=("zone" if nearest.startswith("zone") else "trace") if gap<.225 else "clear",
             zone_pairs=zones,fixed_pairs=fixed,status="HOLD"))
    write=sys.argv[2:]==["--write"]
    for name,results in (("pin-screen",table),("all-conflicts",actions)):
        save(results,E/"manufacturing"/(name+"-HOLD.csv"),write)
    print("HOLD",len(table),"pins",len(actions),"distinct feature-layer interactions",
          sum(bool(x["fixed_pairs"]) for x in table),"pins touch fixed features")
    for r in actions:
        if not r["feature"].startswith("zone"):
            print(r["pin"],r["net"],r["layer"],r["feature"],r["need_mm"])


if __name__=="__main__":
    main()
