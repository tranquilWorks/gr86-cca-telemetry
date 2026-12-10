"""Export the mechanical bounds used to locate a compact switching loop on the issued outline."""
import argparse,json
from pathlib import Path
import pcbnew as p
from place_board import body, xy, bounds, point
def polys(o):
    def points(c):return [xy(c.CPoint(i)) for i in range(c.PointCount())]
    return [[points(o.COutline(i)),[points(o.CHole(i,j)) for j in range(o.HoleCount(i))]] for i in range(o.OutlineCount())]
def emit(a):
    b=p.LoadBoard(str(a.board));fs={f.GetReference():f for f in b.GetFootprints()}
    compact={'U121':(0,0,0),'Q121':(5.4,-3.5,0),'Q122':(5.4,1.1,0),'R131':(6.4,6.8,0),'C123':(9.4,-2.3,270),'C121':(10.2,2.1,270),'C124':(.2,-3.8,0),'R130':(.7,4.0,0)}
    layer=lambda k:'front' if k==p.F_Cu else 'back'
    out={};shape=p.SHAPE_POLY_SET();assert b.GetBoardPolygonOutlines(shape);out['outline']=polys(shape)
    out['original']={ref:{'body':body(f),'center':xy(f.GetPosition()),'side':layer(f.GetLayer()),'pth':any(pd.GetAttribute() in (p.PAD_ATTRIB_PTH,p.PAD_ATTRIB_NPTH) for pd in f.Pads()),'power':f.GetSheetfile()=='Power_5V.kicad_sch'} for ref,f in fs.items()}
    out['winding_switch']=next(xy(pd.GetPosition()) for pd in fs['L121'].Pads() if pd.GetNumber()=='1')
    out['obstacles']=[]
    for z in list(b.Zones())+[z for f in fs.values() for z in f.Zones()]:
        if z.GetIsRuleArea() and z.GetDoNotAllowFootprints():
            for side,idx in [('front',p.F_Cu),('back',p.B_Cu)]:
                if z.IsOnLayer(idx):out['obstacles'].append([side,polys(z.Outline())])
    out['tiles']=[]
    for side in [p.F_Cu,p.B_Cu]:
        for turn in [0,90,180,270]:
            pos={};rects={}
            for ref,(x,y,orientation) in compact.items():
                f=fs[ref]
                if f.IsFlipped():f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
                f.SetOrientationDegrees(orientation);f.SetPosition(point(x,y))
                if side==p.B_Cu:f.Flip(point(0,0),p.FLIP_DIRECTION_LEFT_RIGHT)
                f.Rotate(point(0,0),p.EDA_ANGLE(turn,p.DEGREES_T))
                rects[ref]=body(f);pos[ref]=[ *xy(f.GetPosition()),f.GetOrientationDegrees()]
            out['tiles'].append({'side':layer(side),'turn':turn,'locations':pos,'bodies':rects})
    a.out.write_text(json.dumps(out))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('board',type=Path);ap.add_argument('out',type=Path);emit(ap.parse_args())
