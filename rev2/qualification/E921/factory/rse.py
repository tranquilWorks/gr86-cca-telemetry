"""TI SCDS300E, RSE0010A 4220307/A. Independent pin, mask and aperture controls."""
from collections import Counter
from math import pi


def native(k,board,parts,lib):
    assert parts["U806"]["Footprint"]=="RevB:E920_RSE0010A"
    assert parts["U806"]["MPN"]=="TS3USB221AQRSERQ1"
    # Vishay CRCW-HP e3 20043 p.9. Always use the reflow column.
    assert parts["R822"]["Footprint"]=="RevB:E920_CRCW0603HP"
    assert parts["R822"]["MPN"]=="CRCW0603150RFKEAHP"
    for item in (k.FootprintLoad(str(lib),"E920_CRCW0603HP"),board.FindFootprintByReference("R822")):
        assert item and not item.IsFlipped()
        pins={}
        for pad in item.Pads():
            assert set(pad.GetLayerSet().Seq())=={k.F_Cu,k.F_Mask,k.F_Paste}
            assert pad.GetShape()==k.PAD_SHAPE_ROUNDRECT and pad.GetRoundRectCornerRadius()==187500
            assert tuple(pad.GetSize())==(750000,1000000)
            assert not any(tuple(pad.GetSolderPasteMargin(k.F_Paste)))
            assert (pad.GetOrientationDegrees()-item.GetOrientationDegrees())%180==0
            assert pad.GetNumber() not in pins
            pins[pad.GetNumber()]=tuple(pad.GetFPRelativePosition())
        assert pins=={"1":(-750000,0),"2":(750000,0)}
    native=k.FootprintLoad(str(lib),"E920_RSE0010A")
    fitted=board.FindFootprintByReference("U806")
    networks={1:"SD_CLK_SINK",2:"unconnected-(U806-1D--Pad2)",3:"SD_CLK_LINK",
        4:"unconnected-(U806-2D--Pad4)",5:"GND",6:"GND",7:"unconnected-(U806-D--Pad7)",
        8:"SD_CLK",9:"SD_BUS_ON",10:"SD_3V3"}
    coords={5:(0,900000),10:(0,-900000)}
    for i,dy in enumerate((-750000,-250000,250000,750000)):
        coords[1+i]=(-675000,dy)
        coords[9-i]=(675000,dy)
    for item in (native,fitted):
        assert item and not item.IsFlipped()
        parsed={}
        apertures={}
        for p in item.Pads():
            xy=tuple(p.GetFPRelativePosition())
            assert p.GetShape()==k.PAD_SHAPE_ROUNDRECT and p.GetRoundRectCornerRadius()==50000
            assert (p.GetOrientationDegrees()-item.GetOrientationDegrees())%180==0
            pin=p.GetNumber()
            if pin:
                n=int(pin)
                assert n not in parsed and xy==coords[n]
                parsed[n]=xy
                assert set(p.GetLayerSet().Seq())=={k.F_Cu,k.F_Mask}
                assert p.GetLocalSolderMaskMargin()==25000
                assert tuple(p.GetSize())==((300000,600000)if n in (5,10) else (550000,250000))
                if item is fitted: assert p.GetNetname()==networks[n]
            else:
                assert xy not in apertures
                assert list(p.GetLayerSet().Seq())==[k.F_Paste]
                assert not any(tuple(p.GetSolderPasteMargin(k.F_Paste)))
                apertures[xy]=tuple(p.GetSize())
        assert parsed==coords and apertures=={xy:(300000,600000) if n in (5,10) else
            (550000,250000) if n in (1,4,6,9) else (550000,200000) for n,xy in coords.items()}


def ratio(width,length,radius,foil):
    area=width*length-(4-pi)*radius**2
    perimeter=2*(width+length)-2*(4-pi)*radius
    return area/(perimeter*foil)


def apertures(group):
    counts=Counter()
    for face,g in group:
        assert face=="F"
        x,y,X,Y=g.bounds
        w,h=sorted((round(X-x,5),round(Y-y,5)))
        assert abs(g.area-(w*h-(4-pi)*.05**2))<1e-5
        counts[w,h]+=1
        assert g.area/g.length/.100>.76
        for loss in (.006,.0125):
            inset=g.buffer(-loss)
            assert inset.area/inset.length/.100>.675
    assert counts=={(.20,.55):4,(.25,.55):4,(.30,.60):2}
    # 120 um is a genuine failure even without radial cut loss.
    assert ratio(.200,.550,.050,.120)<.66
    assert ratio(.188,.538,.044,.110)<.66
    assert ratio(.175,.525,.0375,.100)>.675
