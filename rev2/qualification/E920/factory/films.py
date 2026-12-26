"""Inspect scratch Gerbers as physical shapes. A placement filter alone cannot guarantee dry lands."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from gerbonara import GerberFile
import shapely as sh

E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
from cam_geometry import object_shape


def get(root):
    flashes=defaultdict(list)
    for side,ext in (('F','gtp'),('B','gbp')):
        (path,)=root.glob('*.'+ext)
        for item in GerberFile.open(path).objects:
            assert item.polarity_dark
            (ref,)=item.attrs[".C"]
            shape=object_shape(item)
            assert not shape.is_empty and shape.is_valid and shape.area>0
            flashes[ref].append((side,shape))
    return flashes


def key(side,g):
    return (side,sha256(sh.normalize(g).wkb).hexdigest())


def multiset(data):
    return Counter((ref,*key(side,g)) for ref,group in data.items() for side,g in group)


USB_SHARED={("A1","B12"):"GND",("A12","B1"):"GND",
            ("A4","B9"):"USB_HOST_VBUS",("A9","B4"):"USB_HOST_VBUS"}


def native_geometry(ref,group,contact):
    """One exact native aperture per plot object, including coincident pad numbers."""
    remaining=list(group)
    pairs=defaultdict(list)
    worst=0.
    for side,pin,net,points in contact["stencil"]:
        native=sh.Polygon([(x/1e6,y/1e6)for x,y in points])
        assert native.is_valid and native.area>0
        # 1 nm plot grid. Numerical tessellation has a separate tolerance.
        possible=[(i,g)for i,(face,g) in enumerate(remaining)
                  if face==side and g.centroid.distance(native.centroid)<=.000002]
        assert possible,(ref,pin,"no matching native center")
        index,shape=min(possible,key=lambda t:sh.hausdorff_distance(t[1],native))
        worst=max(worst,float(sh.hausdorff_distance(shape,native)))
        assert worst<=.00015,(ref,pin,"native outline",worst)
        assert abs(shape.area-native.area)<=native.length*.00015
        pairs[key(side,shape)].append((pin,net))
        del remaining[index]
    assert not remaining
    shared={}
    for values in pairs.values():
        if len(values)>1:
            assert ref=="J1201" and len(values)==2 and values[0][1]==values[1][1]
            shared[tuple(sorted(v[0]for v in values))]=values[0][1]
    assert shared==(USB_SHARED if ref=="J1201" else {}),(ref,shared)
    return round(worst*1000,6)


def thermal(finished,contacts):
    """Validate TI examples directly against plotted cuts, independently of native pads."""
    from math import pi
    from shapely.affinity import translate,scale
    for ref,face,land,width,height,dx,dy in (
            ("U151","B",1.65**2,1.51,1.51,(0,),(0,)),
            ("U152","B",.84*2.4,.8,1.08,(0,),(-.64,.64)),
            ("U121","F",1.8*4.5,.8,.94,(-.5,.5),(-1.71,-.57,.57,1.71))):
        cx,cy=contacts[ref]["xy"]
        assert contacts[ref]["rot"]%180==0,ref
        windows=[g for s,g in finished[ref] if s==face and g.area>.60]
        centers=sorted((x,y) for x in dx for y in dy)
        expected=width*height-(4-pi)*.05**2
        def validate(cuts):
            assert len(cuts)==len(centers)
            for x,y in centers:
                matches=[g for g in cuts if abs(g.centroid.x-cx-x)<.000002 and abs(g.centroid.y-cy-y)<.000002]
                assert len(matches)==1,(ref,x,y,len(matches))
                g=matches[0]
                a,b,c,d=g.bounds
                assert abs(c-a-width)<.000002 and abs(d-b-height)<.000002
                assert abs(g.area-expected)<.000025 and abs(g.length-(2*(height+width)-.1*(4-pi)))<.0001
        validate(windows)
        print("PASS",ref,len(windows),"thermal windows mm2",round(sum(g.area for g in windows),6),
              "nominal percent vs rectangular copper",round(len(centers)*expected*100/land,3))
        for wrong in (windows[:-1],windows+[windows[0]],
                      [translate(g,yoff=.001)for g in windows],
                      [scale(g,yfact=1./1.08)for g in windows]):
            try:validate(wrong)
            except AssertionError:continue
            raise AssertionError("accepted wrong thermal aperture "+ref)


def independent_challenges(raw,contacts):
    """A shifted source and its derivative can agree while both are wrong."""
    from shapely.affinity import translate
    from copy import deepcopy
    ref="R301"
    (face,g),*others=raw[ref]
    samples=[(ref,[(face,translate(g,xoff=.001)),*others],contacts[ref]),
             (ref,[(face,g.buffer(-.001)),*others],contacts[ref]),
             (ref,[(face,g), (face,g)],contacts[ref])]
    usb=deepcopy(contacts["J1201"])
    row=next(row for row in usb["stencil"]if row[1]=="A4")
    row[2]="GND"
    samples.append(("J1201",raw["J1201"],usb))
    for ref,group,contact in samples:
        try:native_geometry(ref,group,contact)
        except AssertionError:continue
        raise AssertionError("accepted raw geometry or shared pin corruption")
    print("PASS four common-source center, outline, duplication and USB net challenges")


def inspect(raw,finished,parts,contacts,*,challenge=False):
    """Reconcile object polarity, exact per-side shapes, counts and visible areas."""
    expected={r for r,p in parts.items() if p.get('Assembly')=='FACTORY_SMT' and not p["dnp"]}
    dry={"U401":20,"C203":2,"R306":2,"R1006":2,"D1203":3,"R1217":2}
    assert set(raw)==expected|dry.keys() and set(finished)==expected
    assert len(expected)==440 and sum(dry.values())==31
    retained=Counter()
    omissions=defaultdict(list)
    results={}
    for r,group in sorted(raw.items()):
        before=Counter(key(s,g)for s,g in group)
        after=Counter(key(s,g)for s,g in finished.get(r,[]))
        assert after<=before,(r,"unexpected replacement, side, size, coordinate or count")
        removed=before-after
        n=4 if r=="J1201" else dry.get(r,0)
        assert sum(removed.values())==n,(r,n,removed)
        assert all(s==contacts[r]["face"] for s,g in group)
        retained.update((r,s,k) for (s,k) in after.elements())
        if n:
            lands=contacts[r]["off"]
            assert len(lands)==n
            for s,g in group:
                if removed[key(s,g)]:
                    removed[key(s,g)]-=1
                    hits=[(i,site) for i,site in enumerate(lands) if g.covers(sh.Point(*site))]
                    assert len(hits)==1,(r,hits)
                    omissions[s].append((r,hits[0][0],g))
        if not challenge:
            worst=native_geometry(r,group,contacts[r])
        unique={key(s,g):g for s,g in finished.get(r,[])}
        areas=[g.area for g in unique.values()]
        lowest=min((g.area/(g.length*0.120) for s,g in finished.get(r,[])),default=None)
        # Conditional sensitivity. Inset all walls by 3 um at once to
        # stress the released size without interpreting it as a tolerance
        # on foil thickness. No volume or process acceptance inferred.
        screened={}
        if not challenge:
            cores=[g.buffer(-.003) for g in unique.values()]
            # A certified inscribed diameter at each inset centroid
            # avoids credit for the longest axis of slender oblong cuts.
            assert all(c.contains(c.centroid) for c in cores)
            dia=min((2*c.boundary.distance(c.centroid) for c in cores),default=None)
            assert dia is None or dia>.080,(r,dia)
            volume=sum(c.area for c in cores)
            assert all(not c.is_empty and c.area>0 and c.length>0 for c in cores)
            ratio=min((c.area/c.length for c in cores),default=None)
            screened=dict(inset3_centroid_disk_mm=round(dia,6) if dia else "",
                inset3_area_mm2=round(volume,6) if volume else "",
                min_area_ratio_100um=round(lowest*1.2,6) if lowest else "",
                inset3_ratio_120um=round(ratio/.120,6) if ratio else "",
                inset3_ratio_100um=round(ratio/.100,6) if ratio else "",
                inset3_foil_at_ratio066_um=round(1000*ratio/.66,4) if ratio else "")
        results[r]={"face":contacts[r]["face"],"raw":len(group),"excluded":n,
            "raw_cuts":len(before),"physical_cuts":len(unique),"native_max_delta_um":worst if not challenge else "",
            "web_mm":"","dry_gap_mm":"",
            "finished":sum(after.values()),"paste_mm2":round(sum(areas),6),
            "cut_perimeter_mm":round(sum(g.length for g in unique.values()),6),
            "min_area_ratio_120um":round(lowest,6) if lowest else "",**screened,
            "shape_sha256":sha256(json.dumps(sorted(after.elements())).encode()).hexdigest() if after else ""}
    assert retained==multiset(finished)
    assert results["J1201"]["finished"]==16
    # ST TN1383 section 3.1. Same rounded-rectangle ratio for land and aperture.
    from math import pi
    pad_area=.475*.25-(4-pi)*.0625**2
    assert results["U1301"]["physical_cuts"]==14
    assert all(s=="F" and abs(g.area/pad_area-.94**2)<.0002 for s,g in finished["U1301"])
    assert results["U151"]["finished"]==results["U151"]["physical_cuts"]==17
    assert results["U121"]["finished"]==38
    assert results["U806"]["finished"]==results["U806"]["physical_cuts"]==10
    import rse
    rse.apertures(finished["U806"])
    assert sum(r["excluded"] for r in results.values())==35
    assert sum(r["raw"] for r in results.values())==1350
    assert sum(r["finished"] for r in results.values())==1315
    assert sum(r["raw_cuts"]for r in results.values())==1346
    assert sum(r["physical_cuts"]for r in results.values())==1311
    assert results["J1201"]["physical_cuts"]==12
    # Check a spatial loss of paste, even if another reference is mislabeled
    # or overlaps an intentionally dry region.
    for side in ("F","B"):
        # Merge only the four exact USB aliases proved above. Distinct
        # openings must not overlap, even across separate components.
        cuts=[(ref,g) for ref,row in finished.items()
              for g in {key(s,g):g for s,g in row if s==side}.values()]
        labels,final=zip(*cuts)
        tree=sh.STRtree(final)
        if not challenge:
            for i,g in enumerate(final):
                other=tree.query_nearest(g,exclusive=True)
                assert len(other)>0
                web=min(g.distance(final[j]) for j in other)
                assert web>0 and len(tree.query(g,predicate="intersects"))==1
                row=results[labels[i]]
                row["web_mm"]=round(min(row["web_mm"] or web,web),6)
        reject=omissions[side]
        assert len({(r,i)for r,i,_ in reject})==len(reject)
        for r,i,land in reject:
            assert not any(final[j].intersection(land).area>0 for j in tree.query(land)),(r,i)
            if not challenge:
                nearest=land.distance(final[tree.nearest(land)])
                row=results[r]
                row["dry_gap_mm"]=round(min(row["dry_gap_mm"] or nearest,nearest),6)
    if not challenge:
        print("PASS 1346 raw cuts, 1311 retained. J1201 has 16 logical pads, 12 cuts and four separate shell stakes.")
    return results


def negative(raw,finished,parts,contacts):
    def moved(r,g):
        return {**finished,r:[g]+finished.get(r,[])[1:]}
    from shapely.affinity import translate
    face,shape=finished["R301"][0]
    for bad in (
        {**finished,"U806":finished["U806"][:-1]},
        {**finished,"U806":[(s,g.buffer(.006))for s,g in finished["U806"]]},
        raw,{**finished,"U401":raw["U401"]},{**finished,"C203":raw["C203"]},
        {**finished,"J1201":raw["J1201"]},
        {k:v for k,v in finished.items() if k!="R301"},
        moved("R301",("B" if face=="F" else "F",shape)),
        moved("R301",(face,translate(shape,xoff=.001))),
        {**finished,"R301":finished["R301"]*2},
        {**finished,"U121":finished["U121"][:-1]},
        {**finished,"J1201":finished["J1201"][:-1]+[raw["J1201"][-1]]},
    ):
        try: inspect(raw,bad,parts,contacts,challenge=True)
        except AssertionError: continue
        raise AssertionError("accepted altered film")
    print("PASS twelve dry, stake, reference, side, shape, count and location film challenges")


def via_gap(distance,d,outer):
    """Nominal mm on the plot grid. Hold the stronger process at equality."""
    bore=round(max(0.,distance-d/2e6),6)
    if bore>.251:
        return None
    gap=round(bore-(outer-d)/2e6,6)
    return ("fill and cap" if gap<=.050 else "confirm tent or cap"),gap


def gap_edges():
    for nm,expected in ((349999,"fill and cap"),(350000,"fill and cap"),
                        (350001,"confirm tent or cap"),(401000,"confirm tent or cap"),(401001,"")):
        for offset in (-1e-12,0.,1e-12):
            item=via_gap(nm/1e6+offset,300000,600000)
            assert (item[0] if item else "")==expected
    for nm,expected in ((0,-.2),(330000,.03),(350000,.05)):
        assert via_gap(nm/1e6,200000,600000)==("fill and cap",expected)
    print("PASS 18 via-mask threshold, roundoff and barrel cases")


def vias(root):
    # Reduce per-face mask decisions to unique physical drills. Distinct
    # faces may require a different mask process on one plated barrel.
    bores=json.loads((root/"vias.json").read_bytes())
    from gauges import maskcheck,mask_controls
    profiles=json.loads((root/"profiles.json").read_bytes())
    req={}
    for layer,ext in (("top","gts"),("bottom","gbs")):
        (path,)=(root/"K9"/"mask").glob("*."+ext)
        mask=GerberFile.open(path).objects
        (other,)=(root/"K10"/"mask").glob("*."+ext)
        second=GerberFile.open(other).objects
        assert all(o.polarity_dark for o in [*mask,*second])
        assert Counter(key(layer,object_shape(o))for o in mask)==Counter(
            key(layer,object_shape(o))for o in second),"cross-version mask differences"
        openings=list(sh.get_parts(sh.union_all([object_shape(o) for o in mask])))
        maskcheck(openings,profiles,"mask_"+layer)
        mask_controls(openings,profiles,"mask_"+layer)
        tree=sh.STRtree(openings)
        for px,py,d,outer,net in bores:
            x=px/1e6
            y=py/1e6
            center=sh.Point(x,-y)
            shape=openings[tree.nearest(center)]
            distance=shape.distance(center)
            item=via_gap(distance,d,outer)
            if item is None:
                # All barrels on each mask film, including larger rings
                # which can fall outside the historical bore-based list.
                assert round(distance-outer/2e6,6)>=.090, (layer,x,y,net)
                continue
            process,clearance=item
            r=req.setdefault((x,y),dict(x_mm=x,y_mm=y,net=net,drill_mm=d/1e6,land_mm=outer/1e6,
                top="",top_gap_mm="",bottom="",bottom_gap_mm="",process="",status="HOLD"))
            assert r[layer]==""
            r[layer]=process
            r[layer+"_gap_mm"]=round(clearance,6)
    for _,r in req.items():
        r["process"]="fill and cap" if "fill and cap" in (r["top"],r["bottom"]) else "confirm tent or cap"
    (root/"profiles-masked.json").write_text(json.dumps(profiles))
    print("PASS 126 connector apertures on actual mask films, 16 adverse cases refused.")
    both=req[45.625,19.0]
    assert both["top"]=="fill and cap" and both["bottom"]=="confirm tent or cap"
    (root/"vias-report.json").write_text(json.dumps([v for k,v in sorted(req.items())]))
    print("PASS physical drill rows",len(req),"face requests",
          sum(bool(v[s]) for v in req.values() for s in ("top","bottom")))


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("Use readback.py with pinned CAM Python and enabled assertions.")
    root=Path(sys.argv[1])
    parts=json.loads((E/"parts.json").read_bytes())
    contacts=json.loads((root/"native.json").read_bytes())
    from body_screen import screen
    screen(root,parts)
    from land_process import inspect as check_pads
    gap_edges()
    vias(root)
    raw=get(root/"K9"/"raw")
    finished=get(root/"K9"/"finished")
    for data,name in ((raw,"raw"),(finished,"finished")):
        assert multiset(data)==multiset(get(root/"K10"/name)),("cross-version Gerber differences",name)
    results=inspect(raw,finished,parts,contacts)
    from registration import COLUMNS,controls as print_controls
    print_controls()
    margins=check_pads(root,sh,GerberFile,object_shape,finished,key)
    for ref,row in results.items():
        row.update(margins.get(ref,dict.fromkeys(COLUMNS,"")))
    thermal(finished,contacts)
    negative(raw,finished,parts,contacts)
    independent_challenges(raw,contacts)
    (root/"films.json").write_text(json.dumps(results))
