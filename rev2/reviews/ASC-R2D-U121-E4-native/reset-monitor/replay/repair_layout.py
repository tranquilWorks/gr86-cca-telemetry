"""Move the reference divider away from GPS and clear the intersecting retained ground stub."""
import argparse, json, math
from pathlib import Path
import pcbnew as p
from place_board import body, bounds, intersects, point

def repair(source,report,target):
    board=p.LoadBoard(str(source)); parts={f.GetReference():f for f in board.GetFootprints()}
    ref=parts['R143']; ref.Reference().SetLayer(p.F_Fab)
    outline=p.SHAPE_POLY_SET(); assert board.GetBoardPolygonOutlines(outline)
    # The divider belongs next to the current comparator. Account for embedded GPS rule areas on both faces.
    dest=parts['U127'].GetPosition();cx,cy=dest.x/1e6,dest.y/1e6
    keepouts=list(board.Zones())+[z for f in parts.values() for z in f.Zones()]
    for row in json.loads(report.read_text())['violations']:
        if row['type']=='clearance' and any('of D124' in x['description'] for x in row['items']):
            ids={x['uuid'] for x in row['items'] if x['description'].startswith('Track [GND]')}
            for t in list(board.GetTracks()):
                if t.m_Uuid.AsString() in ids:board.Remove(t)
    choices=[]
    for side in [p.F_Cu,p.B_Cu]:
        if ref.GetLayer()!=side:ref.Flip(ref.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
        obstacles=[body(f) for f in parts.values() if f!=ref and (f.GetLayer()==side or any(pd.GetAttribute() in (p.PAD_ATTRIB_PTH,p.PAD_ATTRIB_NPTH) for pd in f.Pads()))]
        obstacles.extend(bounds(z.Outline().BBox()) for z in keepouts if z.GetIsRuleArea() and z.IsOnLayer(side))
        metal=[bounds(t.GetBoundingBox()) for t in board.GetTracks() if t.GetLayer()==side or isinstance(t,p.PCB_VIA)]
        for angle in (0,90):
            ref.SetOrientationDegrees(angle);ref.SetPosition(point(0,0));x0,y0,x1,y1=body(ref)
            sites=sorted(((math.hypot(i,j),i,j) for i in range(-45,46) for j in range(-45,46)))
            for dist,i,j in sites:
                x,y=cx+.55*i,cy+.55*j;box=x+x0,y+y0,x+x1,y+y1
                if abs(x)>120 or not all(outline.Contains(point(xx,yy)) for xx in (box[0]-.4,box[2]+.4) for yy in (box[1]-.4,box[3]+.4)):continue
                if any(intersects(box,other,.28) for other in obstacles) or any(intersects(box,other,.36) for other in metal):continue
                choices.append((dist+.5*(side!=parts['U127'].GetLayer()),side,angle,x,y));break
    if not choices:raise ValueError('no divider placement')
    _,side,angle,x,y=min(choices)
    if ref.GetLayer()!=side:ref.Flip(ref.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
    ref.SetOrientationDegrees(angle);ref.SetPosition(point(x,y));ref.Reference().SetLayer(p.B_Fab if ref.IsFlipped() else p.F_Fab)
    # Both symbol and assembly footprint carry the same factory part identifier.
    field=parts['U130'].GetFieldByName('LCSC')
    if field:field.SetText('C2066939')
    fill=p.ZONE_FILLER(board);fill.Fill(board.Zones());p.SaveBoard(str(target),board)
    print('R143',x,y,ref.GetLayerName(),angle)
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for name in ('source','drc','target'):a.add_argument(name,type=Path)
    o=a.parse_args();repair(o.source,o.drc,o.target)
