"""Stage E9.20 component placement on the original six-layer mechanical platform.

Run with KiCad 9.0.9 pcbnew Python only on an output of sheets.py in
scratch. Retain the fixed connectors, mounting geometry, stack and rules.
Do not reuse routed shapes that short or implement a superseded network.
"""
from pathlib import Path
from collections import Counter
import sys,json,re,uuid
import xml.etree.ElementTree as ET
import pcbnew as k

src=Path(__file__).resolve().parents[2]/'E919'
work=Path(sys.argv[1]).resolve()
cad=work/'cad'
dst=cad/'GR86_Rev1.kicad_pcb'
oldfile=src/'cad'/dst.name
parts=json.loads((work/'parts.json').read_text())
before=json.loads((src/'parts.json').read_text())
net=ET.parse(work/'native.xml')
conn={(node.get('ref'),node.get('pin')):n.get('name') for n in net.findall('nets/net') for node in n}
assert set(parts)=={c.get('ref')for c in net.findall('components/comp')}
# KiCad's SaveBoard also exports the *loaded* project settings. Work on
# the generated local project so it cannot resurrect prior project settings.
assert dst.read_bytes()==oldfile.read_bytes(), 'Run sheets.py in fresh scratch first'
project=dst.with_suffix('.kicad_pro')
settings=project.read_bytes()
b=k.LoadBoard(str(dst))
def mm(x,y):return k.VECTOR2I(round(x*1E6),round(y*1E6))
def xy(v):return round(v.x/1e6,5),round(v.y/1e6,5)
def iid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'e920-layout/'+s))
# Placement is explicit, including moved parts. All positions are in mm.
pos={
    'R109':(34.2, 23.20, 90, 'F'),
    'R110':(31.43, 16.97, 90, 'F'),
    'C175':(35.6, 17.6, -90, 'F'),
    'C806':(84.2, 49.4, 180, 'F'),
    'D802':(82.7, 47.35, 0, 'B'),
    'C809':(86.9, 46.45, 90, 'B'),
    'U805':(85.65, 50.97, 0, 'B'),
    'C807':(88.05, 51.05, 90, 'F'),
    'C808':(54.2, 27.4, 270, 'B'),
    'R175':(32.1, 9.2, 0, 'B'),
    'R176':(36.2, 21.6, -90, 'F'),
    'R414':(53.65, -6.0, 90, 'B'),
    'R808':(86.2, 46.6, 90, 'F'),
    'R810':(78.6, 47.4, 90, 'F'),
    'R811':(84.0, 39.6, 0, 'F'),
    'R812':(52.4, 26.3, 270, 'B'),
    'R813':(51.4, 29.0, 180, 'B'),
    'R814':(54.8, 31.05, 180, 'B'),
    'R815':(65.2, 27.25, 0, 'B'),
    'R816':(68.2, 21.9, 270, 'B'),
    'R817':(67.8, 25.3, 0, 'B'),
    'U802':(82.4, 44.6, -90, 'F'),
    'U803':(85.2, 52.2, 0, 'F'),
    'U804':(57.0, 22.0, -90, 'B'),
}
remove_nets=set()
cull=Counter()
assert set(before)<=set(parts) and set(parts)-set(before)==set(pos)-set(before)
for zi in range(b.GetAreaCount()):b.GetArea(zi).UnFill()
for r in sorted(set(before)-set(parts)):
    b.Delete(b.FindFootprintByReference(r))
for n in sorted(set(conn.values())):
    if not b.FindNet(n):b.Add(k.NETINFO_ITEM(b,n))
for g in b.GetDrawings():
    if hasattr(g,'GetText') and g.GetText() in ('304','SD'):
        g.SetPosition(mm(*{'SD':(82.4,55.5),'304':(26.68,9.77)}[g.GetText()]))
        if g.GetText()=='304':
            g.SetTextSize(mm(.885,1))
            g.SetTextThickness(150000)
    if hasattr(g,'GetText') and g.GetText()=='GR86 R2D E9.19' :g.SetText('GR86 R2D E9.20')
b.GetTitleBlock().SetRevision('B3-E9.20 / HOLD / PLACEMENT')
b.GetTitleBlock().SetDate('2026-12-21')
field_keys='Drawing Height Datasheet Description MPN Manufacturer SupplierMPN LCSC Assembly ProcurementRoute ProcurementURL Qualification Capacitance_Condition'.split()
def fab(f):
    r=f.Reference();r.SetLayer(k.B_Fab if f.IsFlipped() else k.F_Fab)
    r.SetPosition(f.GetPosition());r.SetTextSize(mm(.55,.55));r.SetTextThickness(85000);r.SetVisible(True)
    r.SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
    f.Value().SetVisible(False)
def place(r,p):
    orig=b.FindFootprintByReference(r)
    new=not orig or p['Footprint']!=orig.GetFPIDAsString()
    if not new and r not in pos and before.get(r)==p and all(conn.get((r,d.GetNumber()),'')==d.GetNetname() for d in orig.Pads() if d.GetNumber()):
        return
    if r in pos:x,y,ang,side=pos[r]
    else:x,y=xy(orig.GetPosition());ang=orig.GetOrientationDegrees();side='B' if orig.IsFlipped() else 'F'
    if not new:f=orig
    else:
        lib,name=p['Footprint'].split(':')
        f=k.FootprintLoad(str(cad/'libraries'/(lib+'.pretty')),name)
        assert f, (r,lib,name)
        f.SetFPIDAsString(p['Footprint']);f.SetReference(r)
        if orig:b.Delete(orig)
        node=net.find('components/comp[@ref="'+r+'"]')
        path=k.KIID_PATH()
        path.clear()
        for ident in (node.find('sheetpath').get('tstamps')+p['id']).strip('/').split('/'):
            path.push_back(k.KIID(ident))
        f.SetPath(path)
        b.Add(f)
    if f.IsFlipped()!=(side=="B"):f.Flip(f.GetPosition(),k.FLIP_DIRECTION_TOP_BOTTOM)
    if new or r in pos:
        f.SetPosition(mm(x,y));f.SetOrientationDegrees(ang);fab(f)
    assert f.IsFlipped()==(side=='B')
    f.SetValue(p['Value'])
    if new or r in pos or p.get('Description')!=before[r].get('Description'):
        for name in field_keys:
            if name in p:
                f.SetField(name,p[name]);fld=f.GetFieldByName(name)
                if fld:fld.SetVisible(False)
    elif f.HasFieldByName('Qualification') and 'Qualification' in p:
        f.GetFieldByName('Qualification').SetText(p['Qualification'])
    for pad in f.Pads():
        pin=pad.GetNumber()
        if not pin:continue
        target=conn.get((r,pin))
        if target and target!=pad.GetNetname():
            pad.SetNet(b.FindNet(target))
        if new:
            pad.SetPinFunction('');pad.SetPinType('')
# Leave socket-side ESD and the short card stubs intact. Reassign them
# to the downstream nodes. Preserve all unrelated track endpoints.
for t in list(b.GetTracks()):
    netname=t.GetNetname()
    a,c=xy(t.GetStart()),xy(t.GetEnd())
    via=isinstance(t,k.PCB_VIA)
    if netname=='CORE_RAILS_GOOD' and (29.2774,15.1254) in (a,c):
        if via:t.SetPosition(mm(28.865,14.595))
        elif a==(29.2774,15.1254):t.SetStart(mm(28.865,14.595))
        else:t.SetEnd(mm(28.865,14.595))
    remove=False
    if via and netname=='GND' and a==(56.3106,24.1715):
        remove=True
    elif netname=='+5V' and a==(51.5587,18.1503) and c==(66.7175,33.3091):
        remove=True
    elif netname=='SD_POWER_EN':
        remove=True
    elif netname in ('SD_DAT0','SD_CMD','SD_CLK'):
        if (min(a[1],c[1])>={'SD_DAT0':66.12,'SD_CMD':63.49,'SD_CLK':62.2}[netname]):
            if max(a[0],c[0])>(82.04 if netname=='SD_CMD' else 80.975):remove=True
            elif netname!='SD_CLK':t.SetNet(b.FindNet(netname+'_CARD'))
        else:remove=True
    elif netname=='3V3_VCC_INTERNAL' and (32.1375,12.675) in (a,c):
        remove=True
    elif netname=='3V3_VCC_INTERNAL' and (30.755,12.675) in (a,c):
        remove=True
    elif netname=='GND' and ((79.09,71.595) in (a,c) or via and a==(33.8473,16.5199)):
        remove=True
    if remove:
        cull[netname]+=1
        b.Delete(t)
for ref in sorted(parts):place(ref,parts[ref])
# The raw archive excluded fitted R301 and exported three unpopulated sites.
# Make both the default and DNP-aware KiCad position exports agree.
for name in ('R301','R1006','D1203','R1217','C203','R306'):
    f=b.FindFootprintByReference(name)
    assert f.IsDNP()==(name!='R301')
    mark=k.FP_EXCLUDE_FROM_POS_FILES
    f.SetAttributes(f.GetAttributes() | mark if f.IsDNP() else f.GetAttributes() & ~mark)
# Route coordinates are explicit. Through vias are plated, tented unless
# covered by a separate face decision, and never presumed filled or capped.
layers=[k.F_Cu,k.In1_Cu,k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu]
routes=json.loads(Path(__file__).with_name('routes.json').read_text())
for item in routes:
    obj=b.FindNet(item['n'])
    assert obj and obj.GetNetname()==item['n']
    if 'd' in item:
        t=k.PCB_VIA(b)
        t.SetPosition(mm(*item['xy']))
        t.SetLayerPair(k.F_Cu,k.B_Cu)
        t.SetDrill(round(item['d']*1e6))
    else:
        t=k.PCB_TRACK(b)
        assert item['l'] in [0,2,3,5] and item['a']!=item['b']
        t.SetLayer(layers[item['l']])
        t.SetStart(mm(*item['a']));t.SetEnd(mm(*item['b']))
    t.SetWidth(round(item['w']*1e6))
    t.SetNet(obj)
    b.Add(t)
for r in ['R155','C161']:fab(b.FindFootprintByReference(r))
for r,p in parts.items():
    f=b.FindFootprintByReference(r)
    assert f.GetPath().AsString().endswith(p['id']),(r,f.GetPath().AsString(),p['id'])
    for pad in f.Pads():
        if not pad.GetNumber():continue
        n=conn.get((r,pad.GetNumber()),'')
        assert pad.GetNetname()==n,(r,pad.GetNumber(),n,pad.GetNetname())
for zi in range(b.GetAreaCount()):
    z=b.GetArea(zi)
    assert z.GetNetname() not in remove_nets,z.GetNetname()
# No footprint-local copper fills are taken as evidence. Zone outlines are preserved.
b.BuildConnectivity()
k.SaveBoard(str(dst),b)
project.write_bytes(settings)
dst.with_suffix('.kicad_prl').unlink(missing_ok=True)
doc=dst.read_text()
# Remove unused names only after confirming no shape, zone or pad still uses the code.
for name in sorted(remove_nets):
    entry=re.search(r'^\s*\(net (\d+) "'+re.escape(name)+r'"\)$',doc,re.M)
    if entry:
        assert doc.count('"'+name+'"')==1 and '(net '+entry[1]+')' not in doc,name
        doc=doc[:entry.start()]+doc[entry.end():]
old_uu=set(re.findall(r'\(uuid "([0-9a-f-]{36})"\)',oldfile.read_text()))
remap={}
def stable(m):
    key=m[1]
    if key in old_uu:return m[0]
    return '(uuid "'+remap.setdefault(key,iid('uuid-'+str(len(remap))))+'")'
doc=re.sub(r'\(uuid "([0-9a-f-]{36})"\)',stable,doc)
for j,k0 in remap.items():
    if j in doc:doc=doc.replace(j,k0)
dst.write_text(doc)
(work/'placement.json').write_text(json.dumps({'positions_mm_deg_side':pos,'withdrawn_copper_items':dict(cull)},sort_keys=True,indent=1)+'\n')
print(len(b.GetFootprints()),'footprints',len(b.GetTracks()),'remaining tracks and vias',len(remap),'new IDs',sum(cull.values()),'withdrawn')
