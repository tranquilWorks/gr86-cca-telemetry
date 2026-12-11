"""Place the four clock-injection passives around U121 on a copy of the compact board."""
import argparse,json,re
from pathlib import Path
import xml.etree.ElementTree as ET
import pcbnew as p
from place_board import xy,point

def run(a):
    a.cad=a.cad.resolve()
    b=p.LoadBoard(str(a.cad/'GR86_Rev1.kicad_pcb'));x=ET.parse(a.xml)
    fs={f.GetReference():f for f in b.GetFootprints()};existing={k:(xy(f.GetPosition()),f.GetLayer(),f.GetOrientationDegrees()) for k,f in fs.items()}
    selection=json.loads(a.selection.read_text())
    nodes={(m.get('ref'),m.get('pin')):(v.get('name'),m.get('pinfunction',''),m.get('pintype','')) for v in x.findall('nets/net') for m in v.findall('node')}
    def pin(f,pad):
        n,fn,tp=nodes[f.GetReference(),pad.GetNumber()]
        net=b.FindNet(n)
        if not net:net=p.NETINFO_ITEM(b,n);b.Add(net)
        pad.SetNet(net);pad.SetPinFunction(fn);pad.SetPinType(tp)
    if getattr(a,'gate',False):
        changed,number='Q122','4'
        old_drive=[tr for tr in b.GetTracks() if tr.GetNetname()=='5V_LO']
        assert len(old_drive)==3 and nodes[changed,number][0]=='5V_LO_GATE'
        for tr in old_drive:b.Remove(tr)
        newparts=('C185','R186','D127')
    else:
        changed,number='U121','7'
        newparts=('R184','R185','C184','C183')
    u=fs[changed];pin(u,next(pd for pd in u.Pads() if pd.GetNumber()==number))
    libs={name:Path(path.replace('${KIPRJMOD}',str(a.cad))) for name,path in re.findall(r'\(name "([^"]+)"\) \(type "KiCad"\) \(uri "([^"]+)"\)',(a.cad/'fp-lib-table').read_text())}
    parts={c.get('ref'):c for c in x.findall('components/comp')};positions={}
    for ref in newparts:
        c=parts[ref];lib,land=c.findtext('footprint').split(':');f=p.FootprintLoad(str(libs[lib]),land)
        if not f:raise ValueError(f'Cannot load {ref} from {libs[lib]}/{land}')
        f.SetFPIDAsString(c.findtext('footprint'));f.SetReference(ref);f.SetValue(c.findtext('value'))
        f.SetPath(p.KIID_PATH(c.find('sheetpath').get('tstamps')+c.findtext('tstamps')))
        f.SetSheetname('Power_5V');f.SetSheetfile('Power_5V.kicad_sch')
        for field in c.findall('fields/field'):
            name=field.get('name');obj=f.GetFieldByName(name)
            if not obj:
                obj=p.PCB_FIELD(f,f.GetNextFieldId(),name);obj.SetVisible(False);f.AddField(obj);obj=f.GetFieldByName(name)
            obj.SetText(field.text or '')
        item=selection[ref];xx=item['x'];yy=item['y'];angle=item['angle'];b.Add(f)
        if item['layer']==3:f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(angle);f.SetPosition(point(xx,yy))
        f.Reference().SetLayer(p.B_Fab if f.IsFlipped() else p.F_Fab)
        f.Reference().SetTextSize(p.VECTOR2I(700000,700000));f.Reference().SetTextThickness(100000);f.Reference().SetPosition(f.GetPosition())
        for pd in f.Pads():pin(f,pd)
        pdmap={pd.GetNetname():xy(pd.GetPosition()) for pd in f.Pads()}
        positions[ref]={'center_mm':[xx,yy],'degrees':angle,'pads':pdmap}
    assert all(existing[k]==(xy(f.GetPosition()),f.GetLayer(),f.GetOrientationDegrees()) for k,f in fs.items())
    p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(a.cad/'GR86_Rev1.kicad_pcb'),b)
    a.stats.write_text(json.dumps({'preserved_existing_placements':len(existing),'placed':positions},indent=2)+'\n')
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    for name in ('cad','xml','selection','stats'):app.add_argument(name,type=Path)
    app.add_argument('--gate',action='store_true');run(app.parse_args())
