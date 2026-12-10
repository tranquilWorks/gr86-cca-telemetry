"""Move conflicting legends while retaining artwork scale and local probe labels."""
import argparse,collections,json,math
from pathlib import Path
import pcbnew as p
from place_board import xy,point,bounds,intersects

def go(a):
    b=p.LoadBoard(str(a.board));dr=json.loads(a.report.read_text())
    bad={i['uuid'] for v in dr['violations'] if v['type'].startswith('silk') for i in v['items']}
    shapes=list(b.GetDrawings());fs=list(b.GetFootprints());changes=[];failed=[]
    shape=p.SHAPE_POLY_SET();assert b.GetBoardPolygonOutlines(shape)
    artwork=[x for x in shapes if x.GetLayer()==p.F_SilkS and x.GetClass()=='PCB_SHAPE' and x.GetShapeStr()=='Polygon']
    if a.freeze_art:artwork=[]
    texts=[x for x in shapes if x.GetClass()=='PCB_TEXT' and (x.m_Uuid.AsString() in bad or x.GetText()=='GR86 R2D PWR-E3')]
    refs=[f.Reference() for f in fs if f.Reference().m_Uuid.AsString() in bad and f.Reference().GetLayer() in (p.F_SilkS,p.B_SilkS)]
    relocate={x.m_Uuid.AsString() for x in [*artwork,*texts,*refs]};grid={p.F_SilkS:collections.defaultdict(list),p.B_SilkS:collections.defaultdict(list)}
    def cells(rect):
        a,b,c,d=rect
        for i in range(math.floor((a-.22)/3),math.floor((c+.22)/3)+1):
            for j in range(math.floor((b-.22)/3),math.floor((d+.22)/3)+1):yield i,j
    def obst(layer,rect):
        for k in cells(rect):grid[layer][k].append(rect)
    for f in fs:
        for lay,mask in ((p.F_SilkS,p.F_Mask),(p.B_SilkS,p.B_Mask)):
            for pd in f.Pads():
                if pd.IsOnLayer(mask):obst(lay,bounds(pd.GetBoundingBox()))
        for g in [*f.GraphicalItems(),*f.GetFields()]:
            l=g.GetLayer()
            if l in grid and g.m_Uuid.AsString() not in relocate and (not hasattr(g,'IsVisible') or g.IsVisible()):obst(l,bounds(g.GetBoundingBox()))
    for g in shapes:
        l=g.GetLayer()
        if l in grid and g.m_Uuid.AsString() not in relocate:obst(l,bounds(g.GetBoundingBox()))
    groups=[]
    def relocate_group(group,name,maxdist):
        if not group:return
        boxes=[bounds(x.GetBoundingBox()) for x in group];layer=group[0].GetLayer()
        rect=min(q[0] for q in boxes),min(q[1] for q in boxes),max(q[2] for q in boxes),max(q[3] for q in boxes)
        radii=math.ceil(maxdist/.4);off=sorted((x*x+y*y,x,y) for x in range(-radii,radii+1) for y in range(-radii,radii+1) if x*x+y*y<=radii*radii)
        for _,x,y in off:
            dx,dy=.4*x,.4*y;q=rect[0]+dx,rect[1]+dy,rect[2]+dx,rect[3]+dy
            if not all(shape.Contains(point(xx,yy)) for xx in (q[0]-.27,q[2]+.27) for yy in (q[1]-.27,q[3]+.27)):continue
            if any(intersects(q,other,.17) for k in cells(q) for other in grid[layer][k]):continue
            groups.append(([g.m_Uuid.AsString() for g in group],dx,dy))
            obst(layer,q);changes.append([name,dx,dy]);return
        failed.append(name)
        # Preserve the original legend if the local search has no suitable position.
        obst(layer,rect)
    for x in texts:
        if x.GetText()=='GR86 R2D PWR-E3':x.SetText('GR86 R2D E4.11 ENG')
    # Keep the 355 vector artwork elements together at their original scale, rotation and spacing.
    relocate_group(artwork,'front artwork',32)
    for x in sorted(texts,key=lambda g:-g.GetBoundingBox().GetWidth()):
        text=x.GetText();dist=24 if text in ('Grind2Grid LLC','Kian Bianco','GR86 R2D E4.11 ENG','Bxxx: PROBE BOTTOM','NUMBERS = TP','PASSIVE CAN') else 4
        relocate_group([x],text,dist)
    for x in refs:relocate_group([x],x.GetText(),a.ref_radius)
    a.stats.write_text(json.dumps({'legend_translations_mm':changes,'movement':groups,'unresolved_legends':failed},indent=2)+'\n')
    # Load a fresh owning board for field changes after the read-only drawing enumeration.
    # Silk offsets do not require a copper refill.
    target=p.LoadBoard(str(a.board))
    for ids,dx,dy in groups:
        for uid in ids:
            item=target.GetItem(p.KIID(uid))
            if item.GetClass()=='PCB_TEXT':item=p.Cast_to_PCB_TEXT(item)
            if item.GetClass()=='PCB_TEXT' and item.GetText()=='GR86 R2D PWR-E3':item.SetText('GR86 R2D E4.11 ENG')
            item.Move(point(dx,dy))
    p.SaveBoard(str(a.out),target)
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    for k in ('board','report','out','stats'):app.add_argument(k,type=Path)
    app.add_argument('--freeze-art',action='store_true');app.add_argument('--ref-radius',type=float,default=3)
    go(app.parse_args())
