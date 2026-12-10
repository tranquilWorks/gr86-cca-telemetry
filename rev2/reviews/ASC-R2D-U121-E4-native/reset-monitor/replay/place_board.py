"""Place the engineering power stage on a copy of the baseline PCB, retaining the other sheets."""
import argparse,csv,json,math,re
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET
import pcbnew as pcb

def xy(vec):return tuple(v/1e6 for v in vec)
def point(x,y):return pcb.VECTOR2I(round(x*1e6),round(y*1e6))
def bounds(box):return (*xy(box.GetOrigin()),*xy(box.GetEnd()))
def intersects(a,b,gap=.20):return a[0]<b[2]+gap and b[0]<a[2]+gap and a[1]<b[3]+gap and b[1]<a[3]+gap
def body(fp):
    fp.BuildCourtyardCaches()
    court=fp.GetCourtyard(pcb.B_CrtYd if fp.IsFlipped() else pcb.F_CrtYd)
    return bounds(court.BBox() if court.OutlineCount() else fp.GetBoundingBox(False))
def run(args):
    cad=args.cad
    net=ET.parse(args.xml)
    parts={c.get('ref'):c for c in net.findall('components/comp') if c.find('sheetpath').get('names')=='/Power_5V/'}
    old=ET.parse(args.old)
    old_refs={c.get('ref') for c in old.findall('components/comp') if c.find('sheetpath').get('names')=='/Power_5V/'}
    local={n.get('name') for n in old.findall('nets/net') if all(k.get('ref') in old_refs for k in n.findall('node'))}
    nodes={(p.get('ref'),p.get('pin')):(n.get('name'),p.get('pinfunction',''),p.get('pintype','')) for n in net.findall('nets/net') for p in n.findall('node')}
    b=pcb.LoadBoard(str(cad/'GR86_Rev1.kicad_pcb'));shape=pcb.SHAPE_POLY_SET()
    if not b.GetBoardPolygonOutlines(shape):raise ValueError('board outline')
    allowed=[pcb.F_Cu,pcb.B_Cu];occupied={layer:[] for layer in allowed};positions={};fpmap={}
    def occupy(fp):
        rect=body(fp);side=fp.GetLayer()
        for layer in allowed:
            if layer==side or any(p.GetAttribute() in (pcb.PAD_ATTRIB_PTH,pcb.PAD_ATTRIB_NPTH) for p in fp.Pads()):occupied[layer].append(rect)
    tracks=list(b.GetTracks());zones=list(b.Zones());original=list(b.GetFootprints())
    for z in zones:
        if z.GetIsRuleArea():
            for layer in allowed:
                if z.IsOnLayer(layer):occupied[layer].append(bounds(z.Outline().BBox()))
    for fp in original:
        ref=fp.GetReference()
        if ref in old_refs:
            positions[ref]=(*xy(fp.GetPosition()),fp.GetLayer(),fp.GetOrientationDegrees())
            b.Remove(fp)
        else:occupy(fp)
    copper={layer:defaultdict(list) for layer in allowed}
    def cells(rect):
        x0,y0,x1,y1=rect
        for i in range(math.floor(x0/3),math.floor(x1/3)+1):
            for j in range(math.floor(y0/3),math.floor(y1/3)+1):yield i,j
    rip=set(); survivor={}
    def conflicts(layer,rect,net):
        return {uid for cell in cells(rect) for other,via,box,uid in copper[layer].get(cell,[])
                if uid not in rip and (other!=net or via) and intersects(rect,box,.0)}
    removed=0
    for t in tracks:
        n=t.GetNetname()
        if n in local:b.Remove(t);removed+=1;continue
        uid=t.m_Uuid.AsString();survivor[uid]=t
        via=isinstance(t,pcb.PCB_VIA)
        # Through-vias retain their drill and solder-mask clearance on both faces.
        for layer in allowed:
            if not via and t.GetLayer()!=layer:continue
            x0,y0,x1,y1=bounds(t.GetBoundingBox())
            gap=.62 if any(x in n for x in ('RAW_12V','FUSED_12V','REV_BLOCKED','PROTECTED_12V')) else .32 if via else .18
            rect=(x0-gap,y0-gap,x1+gap,y1+gap)
            for cell in cells(rect):copper[layer][cell].append((n,via,rect,uid))

    for z in zones:
        if not z.GetIsRuleArea() and z.GetNetname() in local:b.Remove(z)
    libs={name:Path(path.replace('${KIPRJMOD}',str(cad))) for name,path in re.findall(r'\(name "([^"]+)"\) \(type "KiCad"\) \(uri "([^"]+)"\)',(cad/'fp-lib-table').read_text())}
    for ref,c in parts.items():
        lib,land=c.findtext('footprint').split(':');fp=pcb.FootprintLoad(str(libs[lib]),land)
        if not fp:raise ValueError((ref,lib,land))
        fp.SetFPIDAsString(c.findtext('footprint'));fp.SetReference(ref);fp.SetValue(c.findtext('value'))
        fp.SetPath(pcb.KIID_PATH(c.find('sheetpath').get('tstamps')+c.findtext('tstamps')))
        fp.SetSheetname('Power_5V');fp.SetSheetfile('Power_5V.kicad_sch')
        for field in c.findall('fields/field'):
            name=field.get('name');val=field.text or ''
            obj=fp.GetFieldByName(name)
            if not obj:
                obj=pcb.PCB_FIELD(fp,fp.GetNextFieldId(),name);obj.SetVisible(False);fp.AddField(obj)
                obj=fp.GetFieldByName(name)
            obj.SetText(val)
        if ref.startswith('TP'):fp.SetExcludedFromBOM(True);fp.SetExcludedFromPosFiles(True)
        b.Add(fp)
        for pd in fp.Pads():
            pin=pd.GetNumber()
            if not pin:continue
            n,fn,kind=nodes[ref,pin];item=b.FindNet(n)
            if not item:
                item=pcb.NETINFO_ITEM(b,n);b.Add(item)
            pd.SetNet(item);pd.SetPinFunction(fn);pd.SetPinType(kind)
        fpmap[ref]=fp
    # Start from the existing power section. Favor the switching and sense paths on the same face.
    centers={'gate':(48,27),'bank':(56,40),'sense':(59,35),'clock':(46,38),'guard':(42,36),'soft':(49,34)}
    groups={}
    for group,refs in {
      'gate':'U121 Q121 Q122 C121 C122 C123 C124 C129 C133 D124 R130 R131 L121',
      'sense':'R142 U126 R145 C142 U127 U128 D123 R143 R144 R146 C143 C144 C145 C146',
      'bank':'C131 C148 R174 R175 C127 C128 C149 C150 R128 U122 R129 C130 R122 R123 R132 R135 R136 R150 R171 R172 R173',
      'clock':'U123 Y121 U124 Q123 D122 R134 C134 C135 C136 C139 R121',
      'guard':'U130 U131 R125 R126 R176 R177 R178 R179 R182 R183 C132 C160 C181 C182 C183',
      'soft':'U125 U129 D125 R138 R139 R140 R141 R147 R148 R149 R137 R124 C125 C126 C137 C138 R133 C140 C141 C147'}.items():
        groups.update(dict.fromkeys(refs.split(),group))
    order=list(dict.fromkeys('TP121 TP122 TP123 TP124 L121 U121 Q121 Q122 C124 C133 D124 C121 C122 C129 R131 R130 R142 C131 C148 R174 R175 U126 U127 U128 U122 Y121 U123 U124 U125 U129 U130 U131'.split()))
    order+=[ref for ref in sorted(parts) if ref not in order]
    ps=[]
    for ref in order:
        fp=fpmap[ref];grp=groups.get(ref,'soft');cx,cy=centers[grp]
        if ref in positions:
            ox,oy,preferred,angle=positions[ref];cx,cy=ox,oy
        else:
            preferred=pcb.B_Cu if grp=='bank' and ref in ('C148','R175') else pcb.F_Cu;angle=0
        if ref in ('C148','R175'):cx,cy=positions['C131'][:2]
        if (ref.startswith('TP') or ref=='L121') and ref in positions:
            if fp.GetLayer()!=preferred:fp.Flip(fp.GetPosition(),pcb.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(angle);fp.SetPosition(point(cx,cy));occupy(fp)
            ps.append((ref,grp,fp.GetLayerName(),cx,cy,angle,*body(fp)));continue
        options=[]
        for side in [preferred,*[k for k in allowed if k!=preferred]]:
            if fp.GetLayer()!=side:fp.Flip(fp.GetPosition(),pcb.FLIP_DIRECTION_LEFT_RIGHT)
            for deg in [angle,(angle+90)%360]:
                fp.SetOrientationDegrees(deg);fp.SetPosition(point(0,0));rel=body(fp)
                pads=[(pd.GetNetname(),bounds(pd.GetBoundingBox())) for pd in fp.Pads() if pd.GetNumber()]
                candidates=[(cx,cy)]
                for ring in range(1,49):
                    ring_points=[(u,v) for u in range(-ring,ring+1) for v in (-ring,ring)]+[(u,v) for v in range(1-ring,ring) for u in (-ring,ring)]
                    candidates.extend((round(cx+.7*u,3),round(cy+.7*v,3)) for u,v in ring_points)
                best=None
                for x,y in candidates:
                    distance=math.hypot(x-cx,y-cy)
                    if best is not None and distance>best[0]:continue
                    rect=(x+rel[0],y+rel[1],x+rel[2],y+rel[3])
                    if any(intersects(rect,q) for q in occupied[side]):continue
                    if not all(shape.Contains(point(i,j)) for i in (rect[0]-.5,rect[2]+.5) for j in (rect[1]-.5,rect[3]+.5)):continue
                    blocked=set().union(*(conflicts(side,(x+p0,y+p1,x+p2,y+p3),n) for n,(p0,p1,p2,p3) in pads))
                    score=distance+12*len(blocked)
                    if best is None or score<best[0]:best=(score,x,y,blocked)
                    if score==0:break
                if best:options.append((best[0]+(7 if side!=preferred else 0)+(.05 if deg!=angle else 0),side,deg,best[1],best[2],best[3]))
        if not options:raise ValueError('no legal placement '+ref)
        _,side,deg,x,y,blocked=min(options,key=lambda opt:opt[0]);rip.update(blocked)
        if fp.GetLayer()!=side:fp.Flip(fp.GetPosition(),pcb.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(deg);fp.SetPosition(point(x,y));occupy(fp);ps.append((ref,grp,fp.GetLayerName(),x,y,deg,*body(fp)))
    args.out.mkdir(exist_ok=True,parents=True)
    with (args.out/'reroute.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['baseline_copper_uuid','net','x1_mm','y1_mm','x2_mm','y2_mm'])
        for uid in sorted(rip):
            t=survivor[uid];w.writerow([uid,t.GetNetname(),*xy(t.GetStart()),*xy(t.GetEnd())]);b.Remove(t)
    pcb.SaveBoard(str(args.out/'GR86_Rev1.kicad_pcb'),b)
    with (args.out/'power-placement.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('reference group face x_mm y_mm degrees min_x_mm min_y_mm max_x_mm max_y_mm'.split());w.writerows(ps)
    (args.out/'placement.json').write_text(json.dumps({'power_footprints':len(ps),'old_power_footprints':len(old_refs),'obsolete_private_tracks_removed':removed,'additional_copper_items_needing_reroute':len(rip),'retained_other_footprints':len(original)-len(old_refs)},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cad','old','xml','out'):p.add_argument(k,type=Path)
    run(p.parse_args())
