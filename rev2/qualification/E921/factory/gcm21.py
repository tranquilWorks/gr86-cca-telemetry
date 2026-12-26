"""Check Murata GCx21 land dimensions and wettable stripe coverage at C134."""
import math

NAME="E920_MURATA_GCM21"


def land(pitch,width,height):
    # Murata table 2 reflow, common to ±0.15 and ±0.20 size rows.
    return pitch-width==1200000 and 600000<=width<=800000 and 1200000<=height<=1400000


def native(k,b,parts,libroot):
    assert parts["C134"]["Footprint"]=="RevB:"+NAME
    lib=k.FootprintLoad(str(libroot),NAME)
    fitted=b.FindFootprintByReference('C134')
    assert fitted.IsFlipped() and not lib.IsFlipped()
    for fp in (lib,fitted):
        layers=(k.B_Cu,k.B_Mask,k.B_Paste) if fp.IsFlipped() else (k.F_Cu,k.F_Mask,k.F_Paste)
        pins=[]
        for p in fp.Pads():
            assert set(p.GetLayerSet().Seq())==set(layers) and not any(tuple(p.GetSolderPasteMargin(layers[2])))
            assert p.GetShape()==k.PAD_SHAPE_ROUNDRECT and p.GetRoundRectCornerRadius()==175000
            assert p.GetOrientationDegrees()%180==0
            a,b=tuple(p.GetSize())
            x,y=tuple(p.GetFPRelativePosition())
            pins.append((p.GetNumber(),x,y,a,b))
            assert land(abs(2*x),a,b)
        assert sorted(pins)==[('1',-950000,0,700000,1300000),('2',950000,0,700000,1300000)]
    assert fitted.FindPadByNumber('1').GetNetname()=='5V_UV_SENSE'
    assert fitted.FindPadByNumber('2').GetNetname()=='GND'
    assert all(not land(*x) for x in (
        (1900000,1000000,1450000),(1550000,900000,950000),
        (1900000,700000,1450000),(2000000,800001,1300000)))
    print("PASS C134 library and fitted GCx21 common reflow land. Four land controls refused.")


def witness(cut,opening,copper,center,sign):
    """Necessary space for a conditional centred wettable stripe on each end.

    Intersect three independent eroded films. The potential stripe positions
    under rigid rotation and translation fit inside a conservative rectangle.
    No credit for solder flow, self alignment or contact beyond the stripe.
    """
    import shapely as sh
    x,y=center
    assert sign in (-1,1) and abs(cut.centroid.x-x-sign*.95)<.000002 and abs(cut.centroid.y-y)<.000002
    for travel,angle,depth,half,budgets,area in (
        (.050,1,.20,.370,(.029,.025,.006),.148),
        (.100,2,.125,.275,(.056,.056,.051),.06875)):
        a=math.radians(angle)
        # L ranges 1.8–2.2 mm. Include plot quantization on each axis.
        lo=(.90-depth)*math.cos(a)-half*math.sin(a)-travel-.001
        hi=1.10+half*math.sin(a)+travel+.001
        dy=half+1.10*math.sin(a)+travel+.001
        xx=sorted((x+lo*sign,x+hi*sign))
        box=sh.box(xx[0],y-dy,xx[1],y+dy)
        assert math.isclose(2*depth*half,area)
        assert all(shape.buffer(-cost,quad_segs=24).contains(box)
                   for shape,cost in zip((cut,opening,copper),budgets,strict=True)), 'C134 stripe clearance'
