"""Stage E9.18 component placement on the original six-layer mechanical platform.

Run with KiCad 9.0.9 pcbnew Python only on an output of sheets.py in
scratch. Retain the fixed connectors, mounting geometry, stack and rules.
Do not reuse routed shapes that short or implement a superseded network.
"""
from pathlib import Path
from collections import Counter
import sys,json,re,uuid
import xml.etree.ElementTree as ET
import pcbnew as k

src=Path(__file__).resolve().parents[2]/'E917'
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
# the generated local project so it cannot resurrect the old U153 waiver.
assert dst.read_bytes()==oldfile.read_bytes(), 'Run sheets.py in fresh scratch first'
project=dst.with_suffix('.kicad_pro')
settings=project.read_bytes()
b=k.LoadBoard(str(dst))
def mm(x,y):return k.VECTOR2I(round(x*1E6),round(y*1E6))
def xy(v):return round(v.x/1e6,5),round(v.y/1e6,5)
def iid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'e918-layout/'+s))
pos={
    'Q121':(45.9,22.65,0,'B'),
    'R125':(44.3,33.8,-90,'F'),
    'R126':(41.5,26.5,-90,'F'),
    'C132':(42.58,21.7,180,'F'),
    'C170':(46.40,10.95,90,'B'),
    'R174':(43.96,10.92,-90,'F'),
    'C140':(57.45,28.47,180,'B'),
    'C805':(77.20,72.93,180,'B'),
    'C407':(36.18,-4.57,0,'B'),
}
remove_nets=set(n for n in (net.GetNetname() for net in b.GetNetsByNetcode().values())
                if n=="SD_QOD" or n.startswith("3V3_BULK_") or n.startswith("unconnected-(U155-"))
assert not set(conn.values()) & remove_nets
def recess(t):
    return t.GetNetname() in remove_nets or t.m_Uuid.AsString() in withdrawals
withdrawals=json.loads(Path(__file__).with_name('withdraw.json').read_text())
cull=Counter()
def drop(t):
    cull[t.GetNetname()]+=1
    b.Delete(t)
for t in list(b.GetTracks()):
    if recess(t):drop(t)
for zi in range(b.GetAreaCount()):b.GetArea(zi).UnFill()
for r in sorted(set(before)-set(parts)):
    b.Delete(b.FindFootprintByReference(r))
for n in sorted(set(conn.values())):
    if not b.FindNet(n):b.Add(k.NETINFO_ITEM(b,n))
for g in b.GetDrawings():
    if hasattr(g,"GetText") and g.GetText()=="401":g.SetPosition(mm(40.42,14.7))
    if hasattr(g,'GetText') and g.GetText()=='GR86 R2D E9.17':g.SetText('GR86 R2D E9.18')
b.GetTitleBlock().SetRevision('B3-E9.18 / HOLD / PLACEMENT')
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
    if not new and r not in pos and before.get(r)==p:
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
for ref in sorted(parts):place(ref,parts[ref])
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
