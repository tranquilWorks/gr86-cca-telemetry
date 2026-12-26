"""Native land, SPI topology, print overlap and observed local copper for CRCW0402."""
import math

NAME="E920_CRCW0402"
CHANNELS={
    # Pad 1, pad 2, driving end. MISO is driven by U1001.
    "R1007":("/ESP32/MOSI_OUT","CAN2_MOSI","1"),
    "R1008":("/ESP32/SCK_OUT","CAN2_SCK","1"),
    "R1009":("CAN2_MISO","/Expansion_CAN/SDO_OUT","2"),
    "R1010":("/ESP32/CS_OUT_N","CAN2_CS_N","1"),
}


def native(k,board,parts,libroot):
    lib=k.FootprintLoad(str(libroot),NAME)
    fitted={r:board.FindFootprintByReference(r)for r in CHANNELS}
    for ref,fp in [("library",lib),*fitted.items()]:
        assert not fp.IsFlipped() and fp.GetOrientationDegrees()%180==0
        pins=[]
        for p in fp.Pads():
            assert set(p.GetLayerSet().Seq())=={k.F_Cu,k.F_Mask,k.F_Paste}
            assert not any(tuple(p.GetSolderPasteMargin(k.F_Paste)))
            assert p.GetShape()==k.PAD_SHAPE_ROUNDRECT and p.GetRoundRectCornerRadius()==75000
            assert tuple(p.GetSize())==(600000,600000)
            pins.append((p.GetNumber(),*tuple(p.GetFPRelativePosition())))
        assert sorted(pins)==[("1",-525000,0),("2",525000,0)]
        if fp is not lib:
            a=parts[ref]
            assert (a["MPN"],a["LCSC"],a["Footprint"])==("CRCW040256R0FKED","C482209","RevB:"+NAME)
            assert tuple(fp.FindPadByNumber(str(i)).GetNetname()for i in (1,2))==CHANNELS[ref][:2]


def stripe(cut,mask,copper,origin,sign):
    """Cover a fixed strip inside every possible lower terminal projection."""
    import shapely as sh
    x,y=origin
    assert sign in (-1,1)
    assert abs(cut.centroid.x-x-sign*.525)<.000002 and abs(cut.centroid.y-y)<.000002
    reserve=[]
    for travel,angle,depth,half,budgets,area in (
        (.050,1,.100,.200,(.029,.025,.006),.04),
        (.100,2,.060,.110,(.056,.056,.051),.0132)):
        a=math.radians(angle)
        assert math.isclose(2*depth*half,area) and depth<=.100 and half<=.225
        # L 0.95–1.05 mm, W 0.45–0.55 mm, smaller termination at least
        # 0.10 mm. Pay an additional 1 um for rectangular projection.
        lo=(.475-depth)*math.cos(a)-half*math.sin(a)-travel-.001
        hi=.525+half*math.sin(a)+travel+.001
        dy=half+.525*math.sin(a)+travel+.001
        xx=sorted((x+lo*sign,x+hi*sign))
        box=sh.box(xx[0],y-dy,xx[1],y+dy)
        safety=[g.buffer(-cost,quad_segs=24)for g,cost in
                zip((cut,mask,copper),budgets,strict=True)]
        assert all(g.contains(box)for g in safety),"0402 overlap"
        reserve.append(min(g.boundary.distance(box)for g in safety))
    return reserve


def controls():
    import shapely as sh
    from shapely.affinity import translate
    g=sh.box(.225,-.30,.825,.30)
    assert min(stripe(g,g,g,(0,0),1))>.010
    for test in ([translate(g,xoff=.001),g,g],[g,g.buffer(-.020),g],
                 [g.buffer(-.020),g,g],[g,g,g.buffer(-.030)],
                 [g,translate(g,yoff=.035),g],[g,g,translate(g,yoff=.035)]):
        try:
            stripe(*test,(0,0),1)
        except AssertionError:
            continue
        raise AssertionError("accepted misregistration or loss of wettable stripe")


def inspect(sh,mask,m_tree,metal,trace_tree,cuts):
    rows=[]
    for ref,(net1,net2,source) in CHANNELS.items():
        pair=[g for s,g in cuts[ref] if s=="F"]
        assert len(pair)==2 and len(cuts[ref])==2
        origin=tuple(sum(p)/2 for p in zip(*(g.centroid.coords[0]for g in pair),strict=True))
        by_net={}
        for cut in pair:
            c=cut.centroid
            opening,=[mask[i]for i in m_tree.query(c,predicate="covered_by")]
            net,={metal[i][0]for i in trace_tree.query(c,predicate="covered_by")}
            assert net in (net1,net2) and net not in by_net
            disk=c.buffer(1,quad_segs=64)
            trace=sh.union_all([metal[i][1].intersection(disk)
                for i in trace_tree.query(disk,predicate="intersects")if metal[i][0]==net])
            reserve=stripe(cut,opening,trace,origin,1 if c.x>origin[0] else -1)
            inset=cut.buffer(-.003,quad_segs=24)
            ratio=inset.area/inset.length/.115
            assert ratio>1.34 and min(reserve)>.010
            by_net[net]=(cut.area,trace.area,ratio,*reserve)
        first,second=by_net[net1],by_net[net2]
        assert abs(first[0]-second[0])<1e-9
        rows.append(dict(ref=ref,pad1=net1,pad2=net2,source_pad=source,
             cut_mm2=round(first[0],7),ar115=round(min(first[2],second[2]),6),
             initial_stripe_spare_mm=round(min(first[3],second[3]),6),
             adverse_stripe_spare_mm=round(min(first[4],second[4]),6),
             copper1_in_r1_mm2=round(first[1],6),copper2_in_r1_mm2=round(second[1],6),
             copper_ratio=round(max(first[1],second[1])/min(first[1],second[1]),6),
             status="HOLD"))
    return rows
