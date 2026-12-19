"""Differential placement checks. All geometry uses mm. No ESD immunity claim."""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import sys

import shapely as sh
from shapely.affinity import scale

from artwork import OLD, WINDOWS, for_pad, object_shape, plot
from results import HOME, output, read, require, sha, table

DEST = "checks/placement/"
BOARD = "cad/GR86_Rev1.kicad_pcb"
POSE = {"C532": ([18.8,25.44],[18.8,25.35],0), "D501": ([71.05,77.75],[71.85,77.75],5)}


def diff(a,b):
    def count(seq):
        return Counter(json.dumps(o,sort_keys=True) for o in seq)
    return [json.loads(k) for k in (count(a)-count(b)).elements()]


def except_keys(d,*keys):
    return {k:v for k,v in d.items() if k not in keys}


def scope(a,b):
    require(set(a["fp"])==set(b["fp"]) and len(a["fp"])==420, "footprints")
    require({r for r,f in b["fp"].items() if f!=a["fp"][r]}==set(POSE), "other placement")
    for ref,(start,end,layer) in POSE.items():
        m,n = (q["fp"][ref] for q in (a,b))
        require(m["xy"]==start and n["xy"]==end and m["l"]==layer and m["angle"]==180 and
                except_keys(m,"xy","court")==except_keys(n,"xy","court"),ref)
    p,q = diff(a["p"],b["p"]),diff(b["p"],a["p"])
    require(len(p)==len(q)==5 and {k["ref"] for k in p}==set(POSE) and
            not diff(*[[except_keys(k,"xy","poly")for k in t]for t in (p,q)]),"moved pads")
    require(not diff(a["v"],b["v"]) and diff(b["v"],a["v"])==
            [dict(xy=[69.69,77.75],n="GND",w=.6,d=.3)],"other via")
    require(len(a["z"])==len(b["z"])==79 and
            all(except_keys(x,"fill")==except_keys(y,"fill") for x,y in zip(a["z"],b["z"])), "zone edits")
    silks = diff(a["texts"],b["texts"]),diff(b["texts"],a["texts"])
    for r,s in zip(("12","13"),silks):
        require(s==[["GR86 R2D E9."+r,"B.Silkscreen",[54.8,15.6],[1,1]]],"silkscreen")
    before,after = diff(a["t"],b["t"]),diff(b["t"],a["t"])
    require((len(before),len(after))==(11,12),"track delta")
    for t in before+after:
        ref = {0:"C532",5:"D501"}[t["l"]]
        require(t["n"] in (("GND","OIL_EFUSE_OUT") if ref=="C532" else ("GND","OIL_SIG","OIL_5V")) and
                WINDOWS[ref].covers(sh.LineString([(x,-y) for x,y in (t["a"],t["b"])]).buffer(t["w"]/2)),
                "unrelated track")
    for t in after:
        x,y = (abs(round((u-v)*1.e6)) for u,v in zip(t["a"],t["b"]))
        require(x==0 or y==0 or x==y,t)
    for pad in q:
        require(any(pad["n"]==t["n"] and pad["xy"] in (t["a"],t["b"]) for t in after), pad["ref"])
    return before,after


def path(tracks,net,start,stop):
    remain = [t for t in tracks if t["n"]==net and t["l"]==5]
    seq,widths = [start],[]
    while seq[-1]!=stop:
        edge, = [t for t in remain if seq[-1] in (t["a"],t["b"])]
        remain.remove(edge)
        seq.append(edge["b"] if seq[-1]==edge["a"] else edge["a"])
        widths.append(edge["w"])
    require(len(set(widths))==1,net)
    return seq,widths[0]


def pin(board,ref,num):
    p, = [q for q in board["p"] if q["ref"]==ref and q["num"]==str(num)]
    return p["xy"]


def protection(board,tracks,version):
    """Close the projected polygon to the nearest stitch, then via J701.2.
    Compare also with a simple extension of the issued traces by 0.8 mm.
    """
    via = [69.69,77.75] if version=="E913" else [69.09,77.835]
    ground = pin(board,"D501",3)
    nearest = min((t for t in board["v"] if t["n"]=="GND"),key=lambda t:math.dist(t["xy"],ground))
    require(nearest["xy"]==via and nearest["d"]==.30 and nearest["w"]==.60, "return")
    ret,rw = path(tracks,"GND",ground,via)
    if version=="extension-only":
        ret[0] = [ground[0]+.8,ground[1]]
    for net,i,j in (("OIL_SIG",3,1),("OIL_5V",1,2)):
        branch,width = path(tracks,net,pin(board,"J701",i),pin(board,"D501",j))
        if version=="extension-only":
            branch[-1] = [branch[-1][0]+.8,branch[-1][1]]
        local = sh.Polygon(branch+ret)
        full = sh.Polygon(branch+ret+[pin(board,"J701",2)])
        require(local.is_valid and full.is_valid,"crossing")
        leg = sh.LineString(branch).length
        length = sh.LineString(ret).length
        yield dict(version=version,net=net,via_x=via[0],via_y=via[1],
                   signal_mm=leg,signal_width_mm=width,signal_squares=leg/width,
                   return_mm=length,return_width_mm=rw,return_squares=length/rw,
                   local_area_mm2=local.area,to_J701_2_mm2=full.area)


@lru_cache(None)
def surface(folder,extension):
    return [object_shape(o) for o in plot(folder,extension)]


def mask(folder,side,pad):
    opening, = [p for p in surface(folder,"g"+side+"s") if p.covers(pad.centroid)]
    return opening


def copper_metrics(folder,board):
    top,back = (plot(folder,ext) for ext in ("gtl","gbl"))
    court = scale(sh.Polygon(board["fp"]["D501"]["court"][0]),1,-1,origin=(0,0))
    tvs = [for_pad(back,"D501",i)for i in (1,2,3)]
    oil = [object_shape(t) for t in top if isinstance(t.attrs,dict) and t.attrs.get(".N")==("OIL_5V",)]
    gap = min(for_pad(top,"C532",2).distance(t) for t in oil)
    require(abs(gap-(.2998 if folder==HOME else .2098))<1.e-6,"C532.2 plot")
    for f in ("ipc.json","diagnostic-10-HOLD.json"):
        report = json.loads((folder/"checks"/f).read_text())
        require(abs(report["C532_2_to_OIL_5V_mm"]-gap)<1.e-6 and report["nets"]==279 and
                not any(report[k]for k in ("opens","shorts","unmatched","unprobed_conductive_groups","unprobed_islands")),f)
    for i in (1,3):
        barrel = for_pad(back,"J701",i)
        opening = mask(folder,"b",barrel)
        # Courtyard uses the inner line contour. Allow 5 um back to its graphic.
        offset = court.bounds[0]-barrel.bounds[2]-.005
        require((offset>0)==(folder==HOME) and barrel.intersects(court)==(folder==OLD),"courtyard")
        yield dict(version=folder.name,connector_pad=i,court_signed_X_mm=offset,
                   hole_edge_to_court_X_mm=court.bounds[0]-.005-69.-.510,
                   copper_to_D501_mm=min(t.distance(barrel) for t in tvs),
                   opening_to_D501_opening_mm=min(mask(folder,"b",t).distance(opening) for t in tvs),
                   nearest_GND_hole_to_D501_3_mm=min(tvs[2].distance(sh.Point(x,-y))-t["d"]/2
                       for t in board["v"] if t["n"]=="GND" for x,y in [t["xy"]]),
                   C532_2_to_OIL_5V_mm=gap)


def fillets(folder):
    for ref,side,n in (("C532","t",2),("D501","b",3)):
        copper = plot(folder,"g"+side+"l")
        for i in range(1,n+1):
            p = for_pad(copper,ref,i)
            opening = mask(folder,side,p)
            stencil, = [t for t in surface(folder,"g"+side+"p") if t.covers(p.centroid)]
            row, = [q for q in read(folder/"checks/pad-audit.csv") if q["reference"]==ref and q["pad"]==str(i)]
            require(abs(stencil.area-p.area)<1.e-6 and abs(float(row["exposed_paste_mm2"])-
                    p.intersection(opening).intersection(stencil).area)<1.e-6, (ref,i))
            yield {"version":folder.name,**row}


def main(pre,work):
    require(sha(pre/BOARD)==sha(OLD/BOARD) and sha(work/BOARD)==sha(HOME/BOARD),"native identity")
    before = re.sub(r"(?m)^.*Created on .*?\n","",(pre/"before.txt").read_text())
    require(before.count("[pth_inside_courtyard]")==before.count("of J701")==2 and
            "Found 2 DRC violations" in before and before.count("Footprint D501")==2,"intrusion control")
    project = "cad/GR86_Rev1.kicad_pro"
    require((OLD/project).read_text().replace('"pth_inside_courtyard": "ignore"',
            '"pth_inside_courtyard": "error"')==(HOME/project).read_text() and
            '"pth_inside_courtyard": "error"' in (HOME/project).read_text(),"rule change")
    require(all("Found 0 DRC violations" in (HOME/"checks"/n).read_text()
                for n in ("drc.txt","drc10.txt")),"DRC")
    (HOME/DEST).mkdir(exist_ok=True)
    (HOME/DEST/"E912-courtyard-control.txt").write_text(before)
    a,b = (json.loads((folder/"evidence/board.json").read_text())for folder in (pre,work))
    lost,added = scope(a,b)
    paths = [*protection(a,lost,"E912"),*protection(a,lost,"extension-only"),*protection(b,added,"E913")]
    for first,trial,last in zip(paths[:2],paths[2:4],paths[4:],strict=True):
        for k in ("signal_squares","return_squares","local_area_mm2","to_J701_2_mm2"):
            require(last[k]<first[k]<trial[k],(k,first,trial,last))
    table(DEST+"paths.csv",paths)
    rows = [*copper_metrics(OLD,a),*copper_metrics(HOME,b)]
    for old,new in zip(rows[:2],rows[2:]):
        for key in ("copper_to_D501_mm","opening_to_D501_opening_mm","nearest_GND_hole_to_D501_3_mm"):
            require(new[key]>old[key],key)
    table(DEST+"access.csv",rows)
    pads = [*fillets(OLD),*fillets(HOME)]
    for old,new in zip(pads[:5],pads[5:],strict=True):
        for key in ("reference","net","land_mm2","mask_mm2","paste_mm2","exposed_paste_mm2"):
            require(new[key]==old[key],key)
        require(float(new["unlike_feature_mm"])>.2 and float(new["via_drill_mm"])>.3,new)
    table(DEST+"apertures.csv",pads)
    margins = {s:min(p.distance(sh.Point(69.69,-77.75)) for p in surface(HOME,"g"+s+"s"))-.15 for s in "tb"}
    require(min(margins.values())>.33,"new via in exposed land")
    parallel = [[except_keys(q,"first","second")for q in read(d/"checks/dfm/parallel.csv")]for d in (OLD,HOME)]
    require(parallel[0]==parallel[1],"new DFM advisory")
    output(DEST+"scope.json",dict(footprints=len(b["fp"]),moved=POSE,moved_pads=5,zones=len(b["z"]),
           retained_vias=len(a["v"]),new_via=diff(b["v"],a["v"]),hole_to_mask_mm=margins,
           retained_segments=len(b["t"])-len(added),removed=lost,added=added,
           unchanged_parallel_advisories=parallel[1],silk=diff(b["texts"],a["texts"]),
           control_sha256=sha(pre/BOARD),board_sha256=sha(work/BOARD),
           limitations="Nominal planar fillet access, trace squares and projected loop area only. Verify assembly process and actual transients."))
    print("PASS two moves, five pads, 11 segments out and 12 in, one GND stitch. No change in other footprints or zone definitions.")


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
