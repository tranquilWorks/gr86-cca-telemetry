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
    'R521':(74.87,39.30,0,'B'),
    'C534':(73.32,80.435,0,'B'),
    'C535':(61.15,79.25,0,'B'),
    'C536':(48.45,78.9,0,'B'),
    'C537':(35.75,79.45,0,'B'),
    'R1007':(64.26,21.66,180,'F'),
    'R1008':(66.67,21.70,180,'F'),
    'R1009':(43.34,54.25,180,'F'),
    'R1010':(77.875,34.9601,180,'F'),
    'C134':(62.81,40.155,180,'B'),
    'R133':(56.,44.485,0,'B'),
    'R185':(58.06,43.66,90,'B'),
    'R134':(59.635,40.155,0,'B'),
    'D105':(23.69,40.45,-90,'F'),
    'R111':(30.25,38.90,-90,'F'),
    'R184':(34.6,49.92,0,'F'),
    'R1201':(18.25,0.325,-90,'B'),
    'R1202':(22.075,-0.45,0,'B'),
    'U1402':(77.8,11.2,180,'B'),
    'U202':(85.42,10.83,-90,'B'),
    'R204':(75.6,6.925,90,'B'),
    'C210':(85.8,15.62,0,'B'),
    'C211':(85.8,18.02,0,'B'),
    'C212':(85.8,20.42,0,'B'),
    'R826':(86.735,44.265,0,'F'),
    'R827':(34.34,2.74,180,'F'),
    'C1410':(87.27,10.83,90,'B'),
    'R302':(26.0,12.10,180,'B'),
    'R1406':(42.80,65.19,180,'F'),
    'R1405':(46.02,61.715,-90,'F'),
    'Q1401':(46.82,56.91,180,'F'),
    'Q1402':(40.565,61.62,-90,'F'),
    'R1407':(45.875,59.43,0,'F'),
    'R1408':(49.96,56.35,90,'F'),
    'R1409':(40.12,65.92,90,'F'),
    'C1411':(43.035,61.29,-90,'F'),
    'C1412':(44.545,61.495,-90,'F'),
    'C1409':(40.435,70.60,0,'B'),
    'U1403':(40.74,56.555,0,'F'),
    'C1413':(43.225,56.555,-90,'F'),
    'U1404':(73.075,2.095,180,'B'),
    'R531':(14.3,21.875,0,'B'),
    'R505':(22.0,31.525,180,'B'),
    'R532':(17.6,21.875,0,'B'),
    'C501':(21.93,33.55,180,'B'),
    'C533':(25.425,32.67,0,'B'),
    'C1415':(66.15,4.41,180,'B'),
    'C1414':(76.025,1.795,-90,'B'),
    'R829':(66.825,2.095,-90,'B'),
    'R830':(68.415,2.095,90,'B'),
    'R831':(70.005,2.095,-90,'B'),
    'R828':(86.08,44.285,0,'B'),
    'C816':(83.33,44.73,180,'B'),
    'D605':(27.83,5.50,0,'F'),
    'U151':(34.10,11.50,180,'B'),
    'C154':(31.21,10.40,-90,'B'),
    'C179':(26.30,17.14,0,'F'),
    'C151':(39.44,11.30,-90,'B'),
    'C152':(36.87,11.5,-90,'B'),
    'C153':(30.635,12.75,180,'B'),
    'R175':(30.94,14.60,180,'B'),
    'C178':(33.89,15.01,-90,'B'),
    'R183':(35.42,15.01,-90,'B'),
    'C177':(36.98,15.01,-90,'B'),
    'C170':(40.19,15.53,90,'B'),
    'R155':(42.035,14.43,90,'B'),
    'R157':(43.95,14.43,90,'B'),
    'R156':(41.86,11.03,90,'B'),
    'R174':(43.95,10.97,-90,'B'),
    'R159':(36.505,8.245,180,'B'),
    'D1001':(15.59,58.50,0,'B'),
    'TP304':(28.95,9.30,0,'B'),
    'R605':(28.58,7.095,180,'F'),
    'R1218':(24.60,75.1,90,'B'),
    'R151':(39.21,1.60,0,'B'),
    'R1215':(15.815,63.66,0,'F'),
    'R1214':(12.495,67.26,90,'F'),
    'C121':(38.96,21.31,90,'F'),
    'C1408':(46.175,64.3,180,'F'),
    'C132':(42.60,21.765,180,'F'),
    'R126':(40.355,13.54,180,'F'),
    'D122':(54.22,35.35,0,'B'),
    'C133':(57.26,37.105,-90,'B'),
    'R132':(57.52,30.72,90,'B'),
    'R140':(39.52,17.70,0,'F'),
    'C140':(66.91,28.48,0,'B'),
    'C1401':(63.82,24.15,180,'B'),
    'C159':(44.94,1.6,0,'B'),
    'R807':(74.5, 33.845, 180, 'F'),
    'U807':(82.925, 41.725, 0, 'B'),
    'U808':(84.95, 55.72, 0, 'F'),
    'C813':(85.34, 41.94, -90, 'B'),
    'C814':(87.335, 55.67, -90, 'F'),
    'U809':(85.99,36.39,0,'F'),
    'C815':(86.14,33.6,180,'F'),
    'R818':(77.765, 51.8, 90, 'F'),
    'R822':(75.65, 45.29, 90, 'F'),
    'C812':(78.306, 45.687, 0, 'F'),
    'U806':(76.96, 48.365, 0, 'F'),
    'R109':(34.2, 23.20, 90, 'F'),
    'R110':(31.43, 16.97, 90, 'F'),
    'C175':(35.6, 17.6, -90, 'F'),
    'C806':(84.2, 49.4, 180, 'F'),
    'D802':(82.7, 47.35, 0, 'B'),
    'C811':(96.67,63.10,-90,'B'),
    'C810':(88.25,61.48,-90,'B'),
    'C809':(86.9, 46.45, 90, 'B'),
    'U805':(85.42, 50.97, 0, 'B'),
    'C807':(88.05, 51.05, 90, 'F'),
    'C808':(89.05, 69.55, -90, 'B'),
    'R153':(39.825,20.59,-90,'B'),
    'R177':(41.415,20.61,90,'B'),
    'R176':(36.2, 21.6, -90, 'F'),
    'C521':(71.23,35.485,180,'B'),
    'R414':(52.80,-1.24,180,'B'),
    'C411':(38.55,-4.77,-90,'F'),
    'U406':(78.815,24.16,180,'B'),
    'C410':(75.86,24.024,180,'B'),
    'R416':(50.32,-8.63,180,'F'),
    'R415':(46.405,-5.86,90,'B'),
    'U405':(52.82,-7.60,0,'B'),
    'C408':(49.085,-6.62,90,'B'),
    'C409':(52.67,-4.78,180,'B'),
    'R808':(86.2, 46.6, 90, 'F'),
    'R810':(83.165, 36.6, 90, 'F'),
    'R811':(83.965, 39.00, 0, 'F'),
    'R812':(93.735, 59.88, -90, 'B'),
    'R821':(97.1,56.74,90,'B'),
    'R813':(96.375,59.055,180,'B'),
    'R819':(96.375,60.70,0,'B'),
    'R814':(87.75,59.22,0,'B'),
    'R820':(89.95,59.88,-90,'B'),
    'R815':(91.65, 59.88, 90, 'B'),
    'R816':(94.2, 70.93, 90, 'B'),
    'R817':(96.0, 70.93, -90, 'B'),
    'U802':(82.4, 44.6, -90, 'F'),
    'U803':(85.2, 52.2, 0, 'F'),
    'U804':(92.9, 65.3, -90, 'B'),
}
remove_nets={'3V3_VSEL_ADJ','3V3_VCC_INTERNAL','unconnected-(U151-NC-Pad14)'}
cull=Counter()
assert set(before)-set(parts)=={'C505','C506'} and set(parts)-set(before)==set(pos)-set(before)
for zi in range(b.GetAreaCount()):b.GetArea(zi).UnFill()
for r in sorted(set(before)-set(parts)):
    b.Delete(b.FindFootprintByReference(r))
for n in sorted(set(conn.values())):
    if not b.FindNet(n):b.Add(k.NETINFO_ITEM(b,n))
for g in b.GetDrawings():
    if hasattr(g,'GetText'):
        for ident,side,x,y,a in [('501',k.B_SilkS,87.24,41.78,90),('502 MID',k.B_SilkS,78.68,43.4,0),('Kian Bianco',k.F_SilkS,46.05,51.78,0),
                                ('506',k.B_SilkS,84.64,23.48,90),('SD',k.F_SilkS,81.76,54.20,0),('B502',k.F_SilkS,87.14,41.0,90)]:
            if g.GetText()==ident and g.GetLayer()==side:
                g.SetPosition(mm(x,y))
                g.SetTextAngle(k.EDA_ANGLE(a,k.DEGREES_T))
    if hasattr(g,'GetText') and g.GetText() in ('401','405','404') and g.GetLayer()==k.F_SilkS:
        g.SetPosition(mm(*{'404':(37.43,1.51),'401':(40.42,15.25),'405':(37.98,11.97)}[g.GetText()]))
    if hasattr(g,'GetText') and g.GetText()=='Grind2Grid LLC':g.SetPosition(mm(50.5,54.0))
    if hasattr(g,'GetText') and g.GetText()=='103' and g.GetLayer()==k.F_SilkS:g.SetPosition(mm(18.42,36.981346))
    if hasattr(g,'GetText') and g.GetText() in ('304','SD'):
        g.SetPosition(mm(*{'SD':(81.76,54.20),'304':(26.59,9.77)}[g.GetText()]))
        if g.GetText()=='304':
            g.SetTextSize(mm(.885,1))
            g.SetTextThickness(150000)
    if hasattr(g,'GetText') and g.GetText()=='SYS':
        g.SetPosition(mm(26.71,-.25))
        g.SetTextSize(mm(.86,1));g.SetTextThickness(150000)
    if hasattr(g,'GetText') and g.GetText()=='GR86 R2D E9.19' :g.SetText('GR86 R2D E9.20')
b.GetTitleBlock().SetRevision('B3-E9.20 / ENGINEERING HOLD')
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
                if name=='Datasheet' and p[name]=='~':continue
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
    if via and a==(88.75,52.25):
        assert netname=="GND"
        t.SetPosition(mm(89.,52.9))
        t.SetNet(b.FindNet("+3V3"))
    remove=False
    if netname=='+5V' and a==(51.5587,18.1503) and c==(66.7175,33.3091):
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
# Center pick coordinates and the existing box model at J401's axis
# without changing the world coordinates of any pad, opening or drawing.
jack=b.FindFootprintByReference('J401')
assert xy(jack.GetPosition())==(65.30,8.80) and jack.IsFlipped()
landings=[xy(pin.GetPosition()) for pin in jack.Pads()]
assert len(jack.Models())==1 and abs(jack.Models()[0].m_Offset.x)<1e-7
jack.MoveAnchorPosition(mm(-.475,0))
jack.SetPosition(mm(65.775,8.8))
jack.Models()[0].m_Offset.x=0.
assert landings==[xy(pin.GetPosition()) for pin in jack.Pads()]
assert abs(jack.Models()[0].m_Offset.x)<1e-7
pos['J401']=(65.775,8.8,0,'B')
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
b.FindFootprintByReference('J801').Reference().SetPosition(mm(81.1,56.18))
silk=[x for x in b.GetDrawings() if isinstance(x,k.PCB_TEXT) and x.GetText()=='GPS ANT' and x.GetLayer()==k.B_SilkS]
assert len(silk)==1
silk[0].SetPosition(mm(60.715,5.575))
b.FindFootprintByReference('TP154').Reference().SetPosition(mm(34.65,-1.78))
for r in ['C162','U154','R155','C161','R1107','Y1001','D902','C1303','Q1101','R510']:fab(b.FindFootprintByReference(r))
# Explicit, reversible operations on the generated copper. Refuse an old
# baseline that does not contain every declared withdrawal exactly once.
ops=json.loads(Path(__file__).with_name('copper.json').read_text())
def tag(n,layer,aa,bb,width):
    return n,layer,tuple(sorted((tuple(round(v,6) for v in aa),tuple(round(v,6) for v in bb)))),round(width,6)
wanted=Counter(tag(t['n'],t.get('l',-1),t.get('a',t.get('xy')),t.get('b',t.get('xy')),t['w']) for t in ops['withdraw'])
for t in list(b.GetTracks()):
    v=isinstance(t,k.PCB_VIA)
    key=tag(t.GetNetname(),-1 if v else layers.index(t.GetLayer()),(t.GetStart().x/1e6,t.GetStart().y/1e6),(t.GetEnd().x/1e6,t.GetEnd().y/1e6),(t.GetWidth(k.F_Cu) if v else t.GetWidth())/1e6)
    if wanted.get(key,0):
        wanted[key]-=1
        cull[t.GetNetname()]+=1
        b.Delete(t)
assert not +wanted,+wanted
for z in ops['planes']:
    assert z['layer'] in [0,2,3,5]
    fill=k.ZONE(b)
    fill.SetLayer(layers[z['layer']]);fill.SetNet(b.FindNet(z['net']))
    fill.SetZoneName(z['name']);fill.SetAssignedPriority(z['priority'])
    fill.SetLocalClearance(round(z['clearance']*1e6))
    fill.SetMinThickness(round(z['minimum']*1e6))
    fill.SetPadConnection(k.ZONE_CONNECTION_FULL)
    shape=k.VECTOR_VECTOR2I()
    for point in z['polygon']:shape.push_back(mm(*point))
    fill.AddPolygon(shape)
    b.Add(fill)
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
# A dedicated sense return on B.Cu has a single take-off at AGND.
# Keep all pours away from its entire run and both divider feet.
guard=k.ZONE(b)
guard.SetLayer(k.B_Cu)
guard.SetZoneName("E920_KELVIN_RETURN")
guard.SetIsRuleArea(True)
guard.SetDoNotAllowCopperPour(True)
guard.SetDoNotAllowVias(False)
guard.SetDoNotAllowPads(False)
guard.SetDoNotAllowTracks(False)
guard.SetDoNotAllowFootprints(False)
shape=k.VECTOR_VECTOR2I()
for point in [(34.7,12.68),(37.70,12.68),(38.6,13.55),(40.39,13.55),
              (40.74,13.20),(40.74,9.39),(44.98,9.39),(44.98,11.1),
              (41.46,11.1),(41.46,13.57),(40.78,14.25),(38.32,14.25),
              (37.36,13.42),(34.7,13.42)]:shape.push_back(mm(*point))
guard.AddPolygon(shape)
b.Add(guard)
# No footprint-local copper fills are taken as evidence. Zone outlines are preserved.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"factory"))
from model_patch import add_models
import lands
lands.placed(b,k)
# Same approved population candidate, package and orientation.
a,bp=(b.FindFootprintByReference(r) for r in ('R165','R184'))
assert a.GetFPIDAsString()==bp.GetFPIDAsString()=='Rev1:Bourns_CRM2512'
assert len(a.Models())==1 and len(bp.Models())==0
bp.Models().push_back(a.Models()[0])
add_models(b, cad)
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
# pcbnew allocates random IDs and orders peer objects by those IDs.
# Re-key only newly constructed objects by their local native records.
# In particular one pour must never win copper because its UUID is random.
remap={}
occurrences=Counter()
pattern=r'\(uuid "([0-9a-f-]{36})"\)'
def stable(match):
    raw=match[0]
    ref=re.search(r'\(property "Reference" "([^"]+)"',raw)
    root='footprint-'+ref[1] if ref else re.sub(pattern,'',raw)
    def key(m):
        source=m[1]
        if source in old_uu:return m[0]
        if source not in remap:
            rec=root
            if ref:
                start=raw.rfind('\n\t\t(',0,m.start())
                end=raw.find('\n\t\t)',m.end())
                if start>=0 and end>=0 and raw[start+4:start+8]!='uuid':
                    rec+=re.sub(pattern,'',raw[start:end])
            occurrences[rec]+=1
            remap[source]=iid(rec+'-'+str(occurrences[rec]))
        return '(uuid "'+remap[source]+'")'
    return re.sub(pattern,key,raw)
doc=re.sub(r'^\t\([^\n]*\n.*?^\t\)$',stable,doc,flags=re.M|re.S)
assert not set(re.findall(pattern,doc))-old_uu-set(remap.values())
assert len(set(remap.values()))==len(remap)
if remap:doc=re.sub(r'[0-9a-f-]{36}',lambda m:remap.get(m[0],m[0]),doc)
dst.write_text(doc)
(work/'placement.json').write_text(json.dumps({'positions_mm_deg_side':pos,'withdrawn_copper_items':dict(cull)},sort_keys=True,indent=1)+'\n')
print(len(b.GetFootprints()),'footprints',len(b.GetTracks()),'remaining tracks and vias',len(remap),'new IDs',sum(cull.values()),'withdrawn')
# Supply the review board with its native KiCad 9 copper fill. Preserve
# project settings and challenge the result with a new fill under K9 and K10.
b=k.LoadBoard(str(dst))
k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(str(dst),b)
project.write_bytes(settings)
dst.with_suffix('.kicad_prl').unlink(missing_ok=True)
