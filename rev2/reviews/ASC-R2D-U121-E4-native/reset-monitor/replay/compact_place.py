"""Install the selected cluster and relocate only its conflicting power-sheet footprints."""
import argparse,csv,json,math
from pathlib import Path
import pcbnew as p
from place_board import body, bounds, xy, point, intersects

def run(a):
    b=p.LoadBoard(str(a.source)); sel=json.loads(a.selection.read_text())['best']
    if sel is None:raise ValueError('compact layout unavailable')
    fs={f.GetReference():f for f in b.GetFootprints()};traces=list(b.GetTracks())
    shape=p.SHAPE_POLY_SET();assert b.GetBoardPolygonOutlines(shape)
    def side(f):return p.B_Cu if f.IsFlipped() else p.F_Cu
    def setpos(f,face,x,y,angle):
        if side(f)!=face:f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(angle);f.SetPosition(point(x,y));f.Reference().SetLayer(p.F_Fab if face==p.F_Cu else p.B_Fab)
    def electrical(ref):
        return {pd.GetNumber():(*xy(pd.GetPosition()),side(fs[ref])) for pd in fs[ref].Pads() if pd.GetNumber()}
    def distances():
        tests=[('HO','U121','18','Q121','4'),('LO','U121','13','Q122','4'),('BST','U121','17','C124','1'),('SW return','U121','19','C124','2'),('VIN HF','Q121','5','C123','1'),('LS source','Q122','2','R131','1'),('ILIM','U121','11','R130','1'),('SW to coil','Q122','5','L121','1')]
        result={}
        for name,a,pa,z,pz in tests:
            start=electrical(a)[pa];end=electrical(z)[pz]
            result[name]=[round(math.dist(start[:2],end[:2]),3),start[2]==end[2]]
        return result
    prior=distances();orig={r:(side(f),*xy(f.GetPosition()),f.GetOrientationDegrees()) for r,f in fs.items()}
    faces=(p.F_Cu,p.B_Cu);face=p.F_Cu if sel['side']=='front' else p.B_Cu
    ox,oy=sel['origin'];cluster=set(sel['locations'])
    for ref,(x,y,angle) in sel['locations'].items():setpos(fs[ref],face,ox+x,oy+y,angle)
    area=[body(fs[r]) for r in cluster];shifted={ref for ref,f in fs.items() if ref not in cluster and side(f)==face and any(intersects(body(f),q,.20) for q in area)}
    if any(fs[r].GetSheetfile()!='Power_5V.kicad_sch' or r.startswith('TP') or r=='L121' for r in shifted):raise ValueError('would displace retained footprint')
    keepouts=list(b.Zones())+[z for f in fs.values() for z in f.Zones()]
    occupied={k:[bounds(z.Outline().BBox()) for z in keepouts if z.GetIsRuleArea() and z.GetDoNotAllowFootprints() and z.IsOnLayer(k)] for k in faces}
    def occupy(f):
        for k in faces:
            if side(f)==k or any(pd.GetAttribute() in (p.PAD_ATTRIB_PTH,p.PAD_ATTRIB_NPTH) for pd in f.Pads()):occupied[k].append(body(f))
    for ref,f in fs.items():
        if ref not in shifted:occupy(f)
    moved=cluster|shifted;metal={k:[] for k in faces};rip=set()
    for t in traces:
        for k in faces:
            if t.GetLayer()==k or isinstance(t,p.PCB_VIA):metal[k].append((t.GetNetname(),bounds(t.GetBoundingBox()),t.m_Uuid.AsString()))
    def crossed(f):
        obs=metal[side(f)];return {uid for pd in f.Pads() for n,rect,uid in obs if n!=pd.GetNetname() and intersects(bounds(pd.GetBoundingBox()),rect,.27)}
    for ref in cluster:rip.update(crossed(fs[ref]))
    for ref in sorted(shifted,key=lambda r:-math.prod([body(fs[r])[i+2]-body(fs[r])[i] for i in (0,1)])):
        f=fs[ref];first,x0,y0,angle=orig[ref];choices=[]
        sites=sorted((math.hypot(dx,dy),x0+.6*dx,y0+.6*dy) for dx in range(-56,57) for dy in range(-56,57))
        for k in faces:
            for deg in (angle,angle+90):
                setpos(f,k,0,0,deg);x,y,X,Y=body(f)
                for dist,cx,cy in sites:
                    rect=(cx+x,cy+y,cx+X,cy+Y)
                    if not all(shape.Contains(point(xx,yy)) for xx in (rect[0]-.5,rect[2]+.5) for yy in (rect[1]-.5,rect[3]+.5)):continue
                    if any(intersects(rect,q,.21) for q in occupied[k]):continue
                    f.SetPosition(point(cx,cy));chips=crossed(f)-rip
                    score=dist*.6+(k!=first)*4+.05*(deg!=angle)+len(chips)*4
                    choices.append((score,k,cx,cy,deg,chips))
                    if not chips:break
        if not choices:raise ValueError('no legal relocation for '+ref)
        score,k,x,y,deg,chips=min(choices,key=lambda r:r[0]);rip.update(chips);setpos(f,k,x,y,deg);occupy(f)
    for t in traces:
        if t.m_Uuid.AsString() in rip:b.Remove(t)
    p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.output),b)
    a.stats.write_text(json.dumps({'moved_references':{r:{'before':orig[r],'after':(side(fs[r]),*xy(fs[r].GetPosition()),fs[r].GetOrientationDegrees())} for r in sorted(moved)},'remaining_original_footprints_verified':sum((side(f),*xy(f.GetPosition()),f.GetOrientationDegrees())==orig[r] for r,f in fs.items() if r not in moved),'removed_copper_uuids':sorted(rip),'distance_mm_and_same_face_before':prior,'distance_mm_and_same_face_after':distances()},indent=2)+'\n')
if __name__=='__main__':
    ac=argparse.ArgumentParser(description=__doc__)
    for name in ('source','selection','output','stats'):ac.add_argument(name,type=Path)
    run(ac.parse_args())
