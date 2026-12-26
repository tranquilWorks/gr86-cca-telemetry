"""Native lands, physical apertures, USB ground and the 2 oz process exceptions."""
from collections import Counter
import json


def capture(k,board,root):
    rows=[]
    for side,cu,mask,paste in (("F",k.F_Cu,k.F_Mask,k.F_Paste),("B",k.B_Cu,k.B_Mask,k.B_Paste)):
        for f in board.GetFootprints():
            ref=f.GetReference()
            for p in f.Pads():
                pin=p.GetNumber()
                if not pin or not p.IsOnLayer(cu) or not p.IsOnLayer(mask):
                    continue
                poly=k.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(poly,cu,0,100,k.ERROR_INSIDE)
                assert poly.OutlineCount()==1 and poly.HoleCount(0)==0,(ref,pin)
                ch=poly.COutline(0)
                points=[(ch.CPoint(i).x,-ch.CPoint(i).y)for i in range(ch.PointCount())]
                margin=p.GetSolderMaskExpansion(mask)
                if p.GetAttribute()==k.PAD_ATTRIB_SMD:
                    assert min(tuple(p.GetSize()))>=250000,(ref,pin)
                if ref=="U1301":
                    assert tuple(sorted(p.GetSize()))==(250000,475000) and margin==50000
                    assert tuple(sorted(p.GetSolderPasteMargin(paste)))==(-14250,-7500)
                if ref=="U1401":
                    assert margin==(-50000 if 7<=int(pin)<=13 else 25000)
                rows.append((side,ref+"."+pin,p.GetNetname(),margin,points))
    assert len(rows)==1447
    (root/'pad-copper.json').write_text(json.dumps(rows))


def copper(path,object_shape,gerber):
    # The Gerbonara version used here does not propagate X2 net attributes
    # to polygon pours. Bind each ordered G36 region to its active TO.N.
    def regions():
        name=None
        for line in path.read_text().splitlines():
            if line.startswith("%TO.N,"):
                name=line[6:-2]
            if line in ("%TD*%","%TD.N*%"):
                name=None
            if line=="G36*":
                yield name
    tags=iter(regions())
    result=[]
    for o in gerber.open(path).objects:
        assert o.polarity_dark
        net=next(tags) if type(o).__name__=="Region" else o.attrs.get('.N',[''])[0]
        g=object_shape(o)
        if not g.is_empty:
            result.append((net,g))
    assert not list(tags)
    return result


def bridges(sh,metal,mask):
    region=sh.box(14,1,25,5)
    plane=sh.union_all([g for n,g in metal if n=='GND' and g.intersects(region)])
    checks=[]
    for x,a,b in [(15.92,15.18,16.30),(23.08,23.82,22.70)]:
        # Positive y here corresponds to negative KiCad y. Check the full
        # 0.16 x 1.50 mm rectangle and both separate solder-mask openings.
        tab=sh.box(x-.08,2,x+.08,3.5)
        margin=plane.boundary.distance(tab)
        assert plane.covers(tab) and margin>.070,(x,margin)
        left,right=(next(g for g in mask if g.covers(sh.Point(u,2.645)))for u in (a,b))
        assert abs(left.distance(right)-.320)<.000001
        checks.append(round(margin,6))
    return checks


def dimensions(sh,mask,lands,side):
    """Measure materialized, merged openings at actual center coordinates."""
    centers={r:g.centroid.coords[0] for r,n,m,g in lands}
    def opening(pin):
        x,y=centers[pin]
        return next(g for g in mask if g.covers(sh.Point(x/1e6,y/1e6)))
    def size(g):
        a,b,c,d=g.bounds
        return sorted([round(c-a,5),round(d-b,5)])
    for r,n in ([("U808",5),("U809",5),("U1403",5)] if side=="F" else [("U807",6),("U805",6),("U406",6)]):
        phase=[opening(r+"."+str(i))for i in range(1,n+1)]
        assert all(size(g)==[.5,.85] for g in phase)
        assert abs(min(g.distance(h) for i,g in enumerate(phase) for h in phase[i+1:])-.15)<.000001
    if side=="F":
        chip=[opening("U806."+str(i))for i in range(1,11)]
        assert all(size(g)==([.35,.65] if i in (5,10) else [.30,.60]) for i,g in enumerate(chip,1))
        assert abs(min(g.distance(h) for i,g in enumerate(chip) for h in chip[i+1:])-.200)<.000001
        assert all(size(opening("U1301."+str(i)))==[.35,.575] for i in range(1,15))
        u={i:opening("U1401."+str(i)) for i in range(1,16)}
        assert len(set(u.values()))==13
        assert size(u[9])==size(u[11])==[.25,1.35] and size(u[10])==[.25,1.70]
        assert all(abs(u[i].distance(u[10])-.26)<.000001 for i in (9,11))
        assert u[7]==u[8] and u[12]==u[13] and size(u[7])==size(u[12])==[.60,.75]
        assert all(size(u[i])==[.30,.65] for i in (1,2,3,4,5,6,14,15))
    else:
        assert size(opening("U151.17"))==[1.7,1.7]
        assert all(size(opening("U151."+str(i)))==[.30,.65] for i in range(1,17))


def inspect(root,sh,gerber,object_shape,finished,shape_key):
    from registration import registration
    import spi0402
    spi0402.controls()
    stripes=[]
    per_ref={}
    data=json.loads((root/'pad-copper.json').read_bytes())
    report=[]
    for side,cu,msk in (("F","gtl","gts"),("B","gbl","gbs")):
        lands=[(r,n,m,sh.Polygon(xy))for s,r,n,m,xy in data if s==side]
        tree=sh.STRtree([row[-1]for row in lands])
        pairs=[]
        for i,(ref,net,m,p)in enumerate(lands):
            for j in tree.query(p,predicate="dwithin",distance=199999.9):
                if i>=j:
                    continue
                other,n,extra,q=lands[j]
                gap=p.distance(q)
                if gap==0 and net==n:
                    continue
                key=tuple(sorted((ref,other)))
                pairs.append((key,round(gap/1e6,6),round((gap-m-extra)/1e6,6),net==n))
        expected=[(("U1401."+a,"U1401."+b),.15 if common else .16,.25 if common else .26,common)for a,b,common in (
            ("7","8",True),("10","9",False),("10","11",False),("12","13",True))] if side=="F" else [
            (("J1201."+n,"J1201.S1"),.16,.32,True)for n in ("A1","A12","B1","B12")]+[
            (("U202."+a,"U202."+b),.165,.265,False)for a,b in (("1","2"),("2","3"))]
        assert sorted(pairs)==sorted(expected),pairs
        for (left,right),cu_gap,nominal,shared in sorted(pairs):
            report.append(dict(face=side,first=left,second=right,common_net=shared,
                native_copper_mm=cu_gap,nominal_mask_mm=nominal,
                disposition=("common GND pour" if side=="B" and shared else
                             "intentional joined opening" if shared else "verify SMD process"),status="HOLD"))
        repeat=[]
        for variant in ("K9","K10"):
            layer=root/variant/"mask"
            metal=copper(next(layer.glob("*."+cu)),object_shape,gerber)
            openings=gerber.open(next(layer.glob("*."+msk))).objects
            assert all(o.polarity_dark for o in openings)
            mask=list(sh.get_parts(sh.union_all([object_shape(o)for o in openings])))
            dimensions(sh,mask,lands,side)
            m_tree=sh.STRtree(mask)
            bridge=min(g.distance(mask[i])for g in mask for i in m_tree.query_nearest(g,exclusive=True))
            assert abs(bridge-.150)<.000001,(side,bridge)
            if side=="B":
                # Accept only the fourteen specified 150 um webs. No loss
                # elsewhere on the back of the two-ounce board.
                import dse
                dse.films(sh,lands,mask,finished["U202"])
                local={m_tree.nearest(sh.Point(g.centroid.x/1e6,g.centroid.y/1e6)):ref
                       for ref,n,m,g in lands if ref.startswith(("U807.","U805.","U406.")) or
                       ref in ("U202.4","U202.5","U202.6")}
                assert len(local)==21
                close={(i,int(j)) for i,g in enumerate(mask)
                       for j in m_tree.query(g,predicate="dwithin",distance=.199999) if i<j}
                assert len(close)==14 and {x for pair in close for x in pair}==local.keys(),close
                assert {tuple(sorted((local[a],local[b])))for a,b in close}=={
                    (r+"."+str(i),r+"."+str(i+1))for r in ("U805","U807","U406","U202")
                    for i in ((4,5)if r=="U202" else (1,2,4,5))}
                assert all(abs(mask[i].distance(mask[j])-.150)<.000001 for i,j in close)
            # Unrelated copper to the physical mask opening, including pours.
            trace_tree=sh.STRtree([g for _,g in metal])
            margins=[]
            for name,net,_,land in lands:
                u,v=land.centroid.coords[0]
                aperture=mask[m_tree.nearest(sh.Point(u/1e6,v/1e6))]
                assert aperture.covers(sh.Point(u/1e6,v/1e6)),name
                for i in trace_tree.query(aperture,predicate="dwithin",distance=.201):
                    name_on_plot,g=metal[i]
                    if name_on_plot!=net:
                        margins.append((round(aperture.distance(g),6),name,net,name_on_plot))
            closest=min(margins)
            print("Mask",variant,side,"min foreign Cu",closest,"min web",round(bridge,6))
            assert closest[0]>=.09,sorted(margins)[:6]
            guard=bridges(sh,metal,mask) if side=="B" else []
            cut_result=registration(root,side,mask,m_tree,metal,trace_tree,finished,shape_key)
            if side=="F":
                stripes.append(spi0402.inspect(sh,mask,m_tree,metal,trace_tree,finished))
            repeat.append((guard,round(bridge,6),closest[0],cut_result))
        assert repeat[0]==repeat[1],repeat
        assert not per_ref.keys() & cut_result.keys()
        per_ref.update(cut_result)
        for line in report:
            if line["face"]==side:
                guard,web,copper_gap,_=repeat[0]
                line.update(min_web_face_mm=web,min_other_net_face_mm=copper_gap,
                    joint_GND_spare_mm=min(guard) if guard else "")
    assert len(report)==10
    (root/"pad-report.json").write_text(json.dumps(report))
    assert len(stripes)==2 and stripes[0]==stripes[1]
    (root/"spi.json").write_text(json.dumps(stripes[0]))
    print("PASS eight 0402 terminal projections and six clipping or translation controls")
    print("PASS 1,408 land faces. Two 0.160 and two 0.165 mm different-net SMD gaps. J1201 common ground bridge, GND margins",guard)
    assert len(per_ref)==440 and per_ref.keys()==finished.keys()
    return per_ref
