"""Run the historical K10 failure through the same polygon engine as both new plots."""
import json
import math
import sys
from pathlib import Path
import shapely as sh
from results import HOME,BASE,require,output
sys.path[:0]=[str(HOME.parent),str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools")]
from copper6 import film_islands,read_excellon


def features(films):
    holes=[]
    for kind in ("PTH","NPTH"):
        path,=films.glob("*-"+kind+".drl")
        for h in read_excellon(path,kind,6):
            axis=sh.Point(h.start) if h.start==h.end else sh.LineString((h.start,h.end))
            holes.append(axis.buffer(h.diameter/2,quad_segs=64))
    file,=films.glob("*.g2")
    return film_islands(file,sh.union_all(holes))


root=Path(sys.argv[1]).resolve()
base=json.loads((BASE/"checks/routing/original-10.json").read_text())
control=features(root/"control/films")
expected=json.loads((HOME/"tools/control-10.json").read_text())
negative=[]
for row,ref in zip(base["unprobed_islands"],expected,strict=True):
    require(row["layer"]==3 and row["bounds_mm"]==ref["bounds"],row)
    poly,=[z for z in control if list(z.bounds)==row["bounds_mm"]]
    require(sh.normalize(poly).wkt==ref["polygon"] and 0<poly.area<.000001,"control boundary")
    negative.append(dict(bounds=poly.bounds,area_mm2=poly.area,edge_mm=poly.length,polygon=sh.normalize(poly).wkt))
require(len(negative)==3 and sum(z.area<.000001 for z in control)==3,"control count")
result={}
for version,path in (("9",root.parent/"readback/films"),("10",root/"films")):
    shapes=features(path)
    r=json.loads((HOME/"checks/ipc.json" if version=="9" else root/"report.json").read_text())
    require(not any(r[k] for k in ("unprobed_conductive_groups","unprobed_islands","opens","shorts","unmatched")),version)
    require(len(shapes)==r["layers"]["3"] and min(z.area for z in shapes)>.001,"L3 pieces")
    result[version]=dict(groups=len(shapes),min_mm2=min(z.area for z in shapes),
                         extra=r["unprobed_conductive_groups"],shorts=len(r["shorts"]),opens=len(r["opens"]))
def path_measure(route):
    return sum(math.dist(a,b) for a,b in zip(route,route[1:]))
original=[(51.24,49.56),(55.32,44.44),(55.48,39.16)]
current=[(51.24,49.56),(51.24,49.),(55.2875,44.9525),(55.2875,39.3525),(55.48,39.16)]
native=json.loads((root.parent/"evidence/board.json").read_text())
routes=[r for r in native["t"] if r["n"]=="5V_SOURCE" and r["l"]==2]
require(len(routes)==4 and {(tuple(t["a"]),tuple(t["b"]),t["w"])for t in routes}==
        {(a,b,.9)for a,b in zip(current,current[1:])},"L3 routing")
def geometry(line,width):
    nearest=min((sh.LineString(line).distance(sh.Point(v["xy"]))-(width+v["w"])*.5,v["n"])
                for v in native["v"]if v["n"]!="5V_SOURCE")
    length=path_measure(line)
    return dict(route=line,length_mm=length,width_mm=width,squares=length/width,
                nearest_unlike_barrel_pad_mm=nearest[0],closest_net=nearest[1])
a,b=geometry(original,.85),geometry(current,.9)
require(b["squares"]<a["squares"]and b["nearest_unlike_barrel_pad_mm"]>.237>a["nearest_unlike_barrel_pad_mm"],"L3 relief")
output("checks/diagnostic-10-polygons.json",dict(control=negative,replay=result,old_L3=a,new_L3=b))
print("L3 negative control",len(negative),"unclassified. New projects",result)
