"""U202, TI DSE0006A (4220552/B). Inspect the split SM/NSM construction."""

from math import pi


def native(k,board,parts,lib):
    name="E920_DSE0006A"
    assert parts["U202"]["Footprint"]=="RevB:"+name
    assert parts["U202"]["MPN"]=="TPS389025QDSERQ1"
    package=k.FootprintLoad(str(lib),name)
    placed=board.FindFootprintByReference("U202")
    assert not package.IsFlipped() and placed.IsFlipped()
    # nm, relative to package center in the front view. Pads 1 and 3
    # move 15 um outward, preserving the maker's copper underlap and
    # leaving at least 0.160 mm between unrelated 2 oz pads.
    expected={1:(-550000,-515000),2:(-600000,0),3:(-600000,515000),
              4:(600000,500000),5:(600000,0),6:(600000,-500000)}
    for fp in (package,placed):
        rear=fp.IsFlipped()
        cu,mask,paste=(k.B_Cu,k.B_Mask,k.B_Paste) if rear else (k.F_Cu,k.F_Mask,k.F_Paste)
        pins={}
        extra=[]
        for p in fp.Pads():
            n=p.GetNumber()
            pair=p.GetFPRelativePosition()
            xy=pair.x,-pair.y if rear else pair.y
            s,t=tuple(p.GetSize())
            r=p.GetRoundRectCornerRadius()
            assert p.GetShape()==k.PAD_SHAPE_ROUNDRECT
            assert abs((p.GetOrientationDegrees()-fp.GetOrientationDegrees()+90)%180-90)<1e-6
            assert not any(tuple(p.GetSolderPasteMargin(paste)))
            layers=set(p.GetLayerSet().Seq())
            if not n:
                assert layers=={paste} and abs(r-50000)<1
                extra.append((xy,s,t))
                continue
            i=int(n)
            assert i not in pins
            length=800000 if i==1 else 700000
            pins[i]=xy
            if i<4:
                assert layers=={cu,mask} and p.GetLocalSolderMaskMargin()==-50000
                assert (s,t)==(length+100000,350000) and abs(r-100000)<1
            else:
                assert layers=={cu,mask,paste} and p.GetLocalSolderMaskMargin()==50000
                assert (s,t)==(length,250000) and abs(r-50000)<1
        assert pins==expected,(pins,expected)
        assert sorted(extra)==sorted((expected[i],800000 if i==1 else 700000,250000)for i in (1,2,3))


def films(sh,lands,mask,prints):
    """Measure actual merged film boundaries. Do not infer them from nominal pads."""
    from shapely import affinity
    centers={int(r.split(".")[1]):(affinity.scale(g,1e-6,1e-6,origin=(0,0)),m)
             for r,n,m,g in lands if r.startswith("U202.")}
    assert len(centers)==6 and len(prints)==6
    ink=[]
    windows=[]
    copper=[]
    ratios=[]
    slack=[]
    for i in range(1,7):
        pad,m=centers[i]
        padref=pad.centroid
        length=.8 if i==1 else .7
        assert m==(-50000 if i<=3 else 50000)
        opening,=[g for g in mask if g.covers(padref)]
        print_,=[g for side,g in prints if side=="B" and g.covers(padref)]
        for g,width,height in ((opening,.25 if i<=3 else .35,length if i<=3 else length+.1),
                               (print_,.25,length)):
            a,b,c,d=g.bounds
            ext=sorted([c-a,d-b])
            assert max(abs(ext[0]-width),abs(ext[1]-height))<.000002
            assert g.centroid.distance(padref)<.000002
        assert abs(print_.area-(length*.25-(4-pi)*.05**2))<.000002
        inner,outer=(opening,pad) if i<=3 else (pad,opening)
        assert outer.contains(inner)
        # Gerber mask arcs are polygonized separately from Cu/paste
        # aperture macros. Keep the observed error visible in results.
        assert .0479<=inner.distance(outer.boundary)<=.050001
        low=inner.distance(outer.boundary)
        high=inner.hausdorff_distance(outer)
        assert ((.0499<=low<=high<=.0525) if i<=3 else (.0479<=low<=high<=.0501)),(i,low,high)
        overflow=print_.difference(opening).area/print_.area
        assert overflow<.004
        slack.append(overflow)
        ratios.append(print_.area/print_.length/.125)
        ink.append(print_)
        windows.append(opening)
        copper.append(pad)
    gaps=[min(a.distance(b)for j,a in enumerate(geos) for b in geos[j+1:])for geos in (copper,windows,ink)]
    assert [round(g,6) for g in gaps]==[.165,.150,.250],gaps
    assert min(ratios)>.762
    print("U202 Cu/mask/print gaps",*[round(g,6)for g in gaps],
          "125 um min aperture ratio",round(min(ratios),6),"maximum nominal paste over mask %",round(max(slack)*100,5))
