"""Production resistor land geometry and conservative wettable overlap on two film sets."""
import math

# Micrometres, measured along the body. library, MPN, half pitch, length, width
FITTED={"R810":("E920_TNPW_0603","TNPW06037K68BEEA",800,900,1000)}
# mm. Body half-length min/max, contact depth min, minimum body half-width.
# For each travel/angle test, use an inner rectangle guaranteed on all three
# plotted films and a smaller guaranteed termination stripe with adaptive X.
ERA=((.725,.875,.100,.350),
     ((.450,1.000,.425,.100,.325),(.475,.990,.365,.100,.220)))
TNPW=((.750,.800,.100,.375),
      ((.475,1.120,.420,.100,.325),(.50,1.09,.385,.100,.250)))
ONE=((.70,.90,.20,.35),
     ((.54,.96,.247,.095,.170),(.575,.925,.216,.095,.075)))
PLTU=((.9398,1.0922,.2032,.5715),
      ((.55,1.265,.615,.200,.510),(.605,1.220,.550,.200,.395)))
GCM=((.75,.85,.20,.35),
     ((.40,.95,.315,.150,.240),(.425,.925,.296,.120,.158)))
W="RN73H1JTTD3322A05"
FITTED.update(R133=("E920_RN73H_1J",W,750,500,600),
              R814=("E920_RN73H_1J",W,750,500,600),
              R816=("E920_RN73H_1J","RN73H1JTTD4072A05",750,500,600),
              R812=("E920_PLTU0805","PLTU0805U1003LST5",912.5,825,1400),
              C810=("E920_GCM18_C0G","GCM1885C2A471FA16D",675,650,750),
              C811=("E920_GCM18_C0G","GCM1885C2A160FA16D",675,650,750))
SPECS={"R810":TNPW,"R133":ONE,"R814":ONE,"R816":ONE,"R812":PLTU,"C810":GCM,"C811":GCM}


def era(gap,total,width):
    return 700<=gap<=900 and 2000<=total<=2200 and 800<=width<=1000


def native(k,b,parts,libroot):
    assert not any(era(*p) for p in ((750,2250,1000),(699,2100,950),(800,1999,900),(800,2100,1001)))
    for ref,(name,mpn,pitch,length,width) in FITTED.items():
        if ref=="R810":
            assert (2*pitch-length,2*pitch+length,width)==(700,2500,1000)
            assert not era(2*pitch-length,2*pitch+length,width)
            assert era(800,2100,950) and not (pitch,length,width)==(725,650,950)
            # Keep the retired ERA placement challenge independent of
            # the 1.50–1.60 mm long TNPW body and its larger lands.
            for rect,(travel,angle) in zip(ERA[1],((.050,1),(.100,2)),strict=True):
                assert bound(ERA[0],rect,travel,angle) and not bound(ERA[0],rect,.300,angle)
        assert parts[ref]["Footprint"]=="RevB:"+name and parts[ref]["MPN"]==mpn
        lib=k.FootprintLoad(str(libroot),name)
        assert lib and not lib.IsFlipped()
        for fp in (lib,b.FindFootprintByReference(ref)):
            layers=(k.B_Cu,k.B_Mask,k.B_Paste) if fp.IsFlipped() else (k.F_Cu,k.F_Mask,k.F_Paste)
            pins=[]
            for p in fp.Pads():
                assert set(p.GetLayerSet().Seq())==set(layers) and not any(tuple(p.GetSolderPasteMargin(layers[2])))
                assert p.GetShape()==k.PAD_SHAPE_ROUNDRECT
                assert p.GetOrientationDegrees()%90==0
                x,y=tuple(p.GetFPRelativePosition())
                pins.append((p.GetNumber(),abs(x),y,*tuple(p.GetSize())))
            assert sorted(pins)==[(str(i),pitch*1000,0,length*1000,width*1000) for i in (1,2)],pins
            assert sum(p.GetFPRelativePosition().x for p in fp.Pads())==0
    print("PASS dedicated lands and four Panasonic dimensions rejected, including prior shared pattern")


def bound(body,rect,travel,angle):
    # Let L be the half-length and dx the unknown translation along the pad.
    # In local coordinates the terminal extends from L-depth to L. To keep
    # |y|<=h, rotation can remove at most h sin(theta)+L(1-cos(theta))
    # from either end of the second interval [left-dx, right-dx].
    # The worst intersection is bounded by both widths and the two directed
    # end-to-end distances. The guaranteed strip may move along the contact.
    small,large,depth,width=body
    left,right,span,d,h=rect
    a=math.radians(angle)
    loss=h*math.sin(a)+large*(1-math.cos(a))+.001
    return (h<=width and h+large*math.sin(a)+travel+.001<=span and
            d<=min(depth, right-left-2*loss, small-travel-left-loss,
                   right-large+depth-travel-loss))


def witness(cut,opening,copper,ref,center):
    import shapely as sh
    dx=cut.centroid.x-center[0]
    dy=cut.centroid.y-center[1]
    axis=int(abs(dx)<abs(dy))
    length=FITTED[ref][2]/1000
    assert abs(max(abs(dx),abs(dy))-length)<.000002 and min(abs(dx),abs(dy))<.000002
    direction=math.copysign(1,(dx,dy)[axis])
    body,tests=SPECS[ref]
    for rect,(travel,angle,budgets) in zip(tests,(
        (.050,1,(.029,.025,.006)),(.100,2,(.056,.056,.051))),strict=True):
        lo,hi,span,d,h=rect
        if body==ONE[0] and travel==.100:
            # Preserve the failed 95 um wide challenge. At the shortest
            # allowed body, -100 um placement and +56 um stencil shift,
            # the term ends at x=.6, print starts at x=.556. Even with
            # zero rotation the upper bound is 44 um. 95 um remains the
            # required minimum under the qualified, narrower process.
            assert not bound(body,rect,travel,angle) and d==.095
            assert 0<body[0]-travel-(.50+budgets[0])<d
            # Separate positive lower bound for the adverse witness.
            assert bound(body,(lo,hi,span,.020,h),travel,angle)
        else:
            assert bound(body,rect,travel,angle), (ref,rect)
        assert not bound(body,rect,.300,angle)
        u,v=center[axis],center[1-axis]
        lo,hi=sorted((u+direction*lo,u+direction*hi))
        available=sh.box(v-span,lo,v+span,hi) if axis else sh.box(lo,v-span,hi,v+span)
        for film,cost in zip((cut,opening,copper),budgets,strict=True):
            assert film.buffer(-cost,quad_segs=24).contains(available),(ref,film.bounds,available.bounds,cost)
