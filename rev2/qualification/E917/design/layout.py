"""Stage E9.17 component placement on the original six-layer mechanical platform.

Run with KiCad 9.0.9 pcbnew Python only on an output of sheets.py in
scratch. Retain the fixed connectors, mounting geometry, stack and rules.
Do not reuse routed shapes that short or implement a superseded network.
"""
from pathlib import Path
from collections import Counter
import sys,json,re,uuid
import xml.etree.ElementTree as ET
import pcbnew as k

src=Path(__file__).resolve().parents[2]/'E913'
work=Path(sys.argv[1]).resolve()
cad=work/'cad'
dst=cad/'GR86_Rev1.kicad_pcb'
oldfile=src/'cad'/dst.name
parts=json.loads((work/'parts.json').read_text())
before=json.loads((src/'parts.json').read_text())
net=ET.parse(work/'native.xml')
conn={(node.get('ref'),node.get('pin')):n.get('name') for n in net.findall('nets/net') for node in n}
assert set(parts)=={c.get('ref')for c in net.findall('components/comp')}
b=k.LoadBoard(str(oldfile))
def mm(x,y):return k.VECTOR2I(round(x*1E6),round(y*1E6))
def xy(v):return round(v.x/1e6,5),round(v.y/1e6,5)
def iid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'e917-layout/'+s))
pos={
'U121':(47.1,25.625,180,'F'),'C123':(43.35,26.75,-90,'F'),
'C124':(50.9,26.5,-90,'F'),'C137':(50.9,23.28,90,'F'),
'R123':(49.48,20.92,180,'F'),'C139':(49.48,19.10,180,'F'),
'R122':(45.9,20.9,180,'F'),'R138':(45.9,18.95,180,'F'),
'C138':(52.75,22.85,-90,'B'),'C132':(46.55,33.3,90,'F'),
'R139':(50.60,34.25,-90,'B'),'D122':(54.52,35.35,0,'B'),
'C407':(36.01,-4.95,0,'B'),'R162':(26.8,-4,0,'F'),'R163':(34.975,-6.125,0,'F'),'C159':(45.24,1.60,0,'B'),
'U405':(47.6,-6.4,0,'B'),'C408':(47.6,-9,180,'B'),
'C409':(51.4,-6.0,90,'B'),'R413':(48.125,-1.48,180,'B'),
'Q154':(72.4,2,90,'F'),'Q155':(80.25,1.3,0,'F'),
'R171':(83.9,0.15,180,'F'),'R172':(76.0,2,180,'F'),
'Q156':(79.54,5.36,-90,'F'),'R173':(85.1,12.5,-90,'B'),'R158':(82.77,-3.78,90,'B'),'C166':(86.32,-3.0,90,'B'),
'U155':(70.825,2.125,0,'B'),'C169':(74.7,2.4,0,'B')
}
anchor={'U405':'U403','C408':'U403','C409':'U403','R413':'U403','Q154':'Q153','Q155':'Q153','R171':'Q153','R172':'Q153'}
remove_nets=set('5V_BST 5V_SW 5V_RIPPLE 5V_FB 5V_RON 5V_SHUNT_ANODE /GPS/GPS_STORE 3V3_BULK_DAMPED 3V3_BULK_SWITCHED 3V3_BULK_ENABLE 3V3_ISO_CT 5V_UV_RELEASE 5V_UV_SENSE 5V_EN 5V_VIN 3V3_ISO_ENABLE'.split())
def region(v):
    x,y=xy(v)
    return 43.5<=x<=51 and 23<=y<=30
def recess(t):
    n=t.GetNetname()
    if n in remove_nets or t.m_Uuid.AsString() in withdrawals:return True
    X,Y=xy(t.GetStart());xx,yy=xy(t.GetEnd())
    # Remove legacy LM4030A path and isolated branches from the old feedback sense.
    if n=='5V_SOURCE' and ((t.GetLayer()==k.B_Cu and X<55.15 and 29<Y<38) or
            (t.GetLayer()==k.F_Cu and X<=51.5 and 29<Y<36)):return True
    if n=='CORE_RAILS_GOOD' and t.GetLayer()==k.B_Cu and 43<X<51 and 28<Y<35:return True
    if n in ('CORE_RAILS_GOOD','GND') and (region(t.GetStart()) or region(t.GetEnd())):return True
    return False
withdrawals=json.loads(Path(__file__).with_name('withdraw.json').read_text())
cull=Counter()
def drop(t):
    cull[t.GetNetname()]+=1
    b.Delete(t)
for t in list(b.GetTracks()):
    if recess(t):drop(t)
for zi in range(b.GetAreaCount()):b.GetArea(zi).UnFill()
# EP via array is a placement study only. Require filled/capped confirmation.
for vx in (-.5,.5):
    for vy in (-1.71,-.57,.57,1.71):
        v=k.PCB_VIA(b);v.SetPosition(mm(pos['U121'][0]+vx,pos['U121'][1]+vy))
        v.SetWidth(600000);v.SetDrill(200000);v.SetLayerPair(k.F_Cu,k.B_Cu)
        v.SetNet(b.FindNet('GND'));b.Add(v)
for r in sorted(set(before)-set(parts)):
    b.Delete(b.FindFootprintByReference(r))
for n in sorted(set(conn.values())):
    if not b.FindNet(n):b.Add(k.NETINFO_ITEM(b,n))
for g in b.GetDrawings():
    if hasattr(g,'GetText') and g.GetText() in ['202','213']:
        g.SetPosition(mm(86.5,4.1 if g.GetText()=='202' else 7.0))
        g.SetTextSize(mm(.85,1));g.SetTextThickness(150000)
    if hasattr(g,'GetText') and g.GetText()=='PROG':g.SetPosition(mm(68.1,2.3))
    if hasattr(g,'GetText') and g.GetText()=='GR86 R2D E9.13':g.SetText('GR86 R2D E9.17')
b.GetTitleBlock().SetRevision('B3-E9.17 / HOLD / PLACEMENT')
b.GetTitleBlock().SetDate('2026-12-20')
field_keys='Drawing Height Datasheet Description MPN Manufacturer SupplierMPN LCSC Assembly ProcurementRoute ProcurementURL Qualification Capacitance_Condition'.split()
def fab(f):
    r=f.Reference();r.SetLayer(k.B_Fab if f.IsFlipped() else k.F_Fab)
    r.SetPosition(f.GetPosition());r.SetTextSize(mm(.55,.55));r.SetTextThickness(85000);r.SetVisible(True)
    r.SetTextAngle(k.EDA_ANGLE(0,k.DEGREES_T))
    f.Value().SetVisible(False)
def place(r,p):
    orig=b.FindFootprintByReference(r)
    new=r=="C159" or not orig or p['Footprint']!=orig.GetFPIDAsString()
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
        if side=='B':f.Flip(f.GetPosition(),k.FLIP_DIRECTION_TOP_BOTTOM)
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
for r in ['R151','C166','C167','U153','R161','U152','R168','R169']:
    fab(b.FindFootprintByReference(r))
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
doc=dst.read_text()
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
