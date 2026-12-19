"""USB reference screen on the actual flattened Gerbers. Geometric witness, not a field solver."""
import shapely.affinity
import tempfile
from hashlib import sha256
from pathlib import Path
from math import dist
import sys
import json
from zipfile import ZipFile

import shapely as sh
from assembly import B,DIAG,flatten,table

D=B.with_name("E912")


def main(board):
    assert __debug__
    x=json.loads((board/"evidence/board.json").read_text())
    layers={0:1,3:4,5:4}
    tracks=[t for t in x["t"] if t["n"].startswith("USB_D")]
    signals=[v for v in x["v"] if v["n"].startswith("USB_D")]
    returns=[v for v in x["v"] if v["n"]=="GND"]
    assert len(tracks)==103 and len(signals)==13
    # Actual plane pours plus flashed via rings. Locate connected ground using
    # independent net tags from KiCad. Via drills are applied below.
    photos=json.loads((B/"checks/ipc.json").read_text())["film_sha256"]
    drill=sh.union_all([sh.Point(*v["xy"]).buffer(v["d"]/2) for v in x["v"]]+
        [sh.Point(*p["xy"]).buffer(max(p["drill"])/2) for p in x["p"] if max(p["drill"])>0])
    copper={}
    for i in (1,2,4):
        film,=(board/"readback/films").glob("*.g"+str(i))
        blob=film.read_bytes()
        assert sha256(blob).hexdigest()==photos[film.name]
        with ZipFile(D/"checks/plots-HOLD.zip") as z:
            entry,=[q for q in z.namelist() if Path(q).name==film.name]
            with tempfile.TemporaryDirectory() as d:
                old=Path(d)/film.name
                old.write_bytes(z.read(entry))
                plotted=flatten(film)
                delta=plotted.symmetric_difference(flatten(old)).area
                print(i,"unpierced XOR mm²",delta)
                assert delta<1e-8
        plane=max(sh.get_parts(sh.affinity.scale(plotted,xfact=1,yfact=-1,origin=(0,0))),key=lambda g:g.area)
        assert sum(plane.covers(sh.Point(v["xy"])) for v in returns)>100
        assert not any(plane.covers(sh.Point(v["xy"])) for v in signals)
        copper[i]=plane.difference(drill)
    spans=[]
    pairs=[]
    verified={}
    for v in signals:
        xy=v["xy"]
        # Check copper around the via on both L2 and L5. A tagged via
        # alone does not guarantee an available reference-transfer path.
        for q in sorted(returns,key=lambda r:dist(xy,r["xy"])):
            key=tuple(q["xy"])
            if key not in verified:
                verified[key]=all(copper[i].intersection(sh.Point(key).buffer(q["w"]/2)).area>.10
                                  for i in (1,4))
            if verified[key]:
                near=key
                break
        else:
            raise RuntimeError("no shared stitch")
        pairs.append(dict(net=v["n"],x=xy[0],y=xy[1],stitch_x=near[0],stitch_y=near[1],
                          centers_mm=round(dist(xy,near),6)))
    for t in tracks:
        line=sh.LineString([t["a"],t["b"]])
        for layer in ([4,2] if t["l"]==3 else [layers[t["l"]]]):
            absent=line.difference(copper[layer])
            launches=sh.union_all([sh.Point(v["xy"]).buffer(.6) for v in signals if v["n"]==t["n"]])
            spans.append(dict(net=t["n"],signal_layer=t["l"]+1,reference_layer=layer+1,
                    a=t["a"],b=t["b"],width_mm=t["w"],length_mm=round(line.length,6),
                    off_ground_mm=round(absent.length,6),
                    outside_own_0p60mm_via_radius_mm=round(absent.difference(launches).length,6)))
    table(DIAG/"usb-return-HOLD.csv",spans)
    table(DIAG/"usb-stitch-HOLD.csv",pairs)
    print("nearest shared via range",min(r["centers_mm"] for r in pairs),max(r["centers_mm"] for r in pairs))
    for i in (2,3,5):
        a=[r for r in spans if r["reference_layer"]==i]
        print("L",i,*(round(sum(r[k] for r in a),4) for k in ("length_mm","off_ground_mm","outside_own_0p60mm_via_radius_mm")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
