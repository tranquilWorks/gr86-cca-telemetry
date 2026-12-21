"""Native pin, procurement, placed component and routing delta with regression controls."""
import json,csv,io,re,sys,math
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

E=Path(__file__).resolve().parents[1]
B=E.with_name('E917')
C=E/'checks'
if not __debug__:raise SystemExit('Run with assertions')
def table(name,rows):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=rows[0],lineterminator='\n')
    w.writeheader();w.writerows(rows)
    if sys.argv[1:]==['--write']:(C/name).write_text(s.getvalue())
    else:assert (C/name).read_text()==s.getvalue(),name
def load(p):return json.loads(p.read_bytes())
def read(root):
    xml=ET.parse(root/'checks/native.xml')
    parts=load(root/'parts.json')
    comps={f.get('ref'):f for f in xml.findall('components/comp')}
    assert set(comps)==set(parts)
    for r,c in comps.items():
        x=parts[r];a={f.get('name'):f.text or ''for f in c.findall('fields/field')}
        assert x['Footprint']==c.findtext('footprint') and x['Value']==c.findtext('value'),r
        assert all(a.get(k,'')==x.get(k,'')for k in ('Assembly','MPN','LCSC','SupplierMPN','Manufacturer')),r
    nets={(n.get('ref'),n.get('pin')):net.get('name') for net in xml.findall('nets/net')for n in net}
    assert len(nets)==len(xml.findall('nets/net/node'))
    return parts,nets
def opens(d):
    assert d['schematic_parity']==[]and d['violations']==[],d['violations'][:2]
    result=Counter()
    for r in d['unconnected_items']:
        assert r['severity']=='error'and r['type']=='unconnected_items'
        names={re.search(r'\[([^\]]+)\]',i['description'])[1]for i in r['items']}
        assert len(names)==1
        result[names.pop()]+=1
    return result
a,x=read(B);b,y=read(E)
assert len(b)==413 and len(y)==1159 and len(set(y.values()))==276
assert len(x)==1196 and len(a)==424
assert not set(y.values())&{'5V_RON','5V_RIPPLE','5V_SHUNT_ANODE','SD_QOD'}
assert not any(n.startswith('3V3_BULK_')for n in y.values())
assert set(a)-set(b)==set('U153 U155 Q154 Q155 Q156 C166 C167 C169 C206 R158 R168 R169 R170 R171 R172 R173'.split())
assert set(b)-set(a)=={'Q121','R174','C140','C170','C805'}
assert {r for r in a.keys()&b.keys() if a[r].get('MPN')!=b[r].get('MPN')}==set(
    'C802 C139 C204 C156 R155 C134 R125 R126 C132 R122 R123 R138 U801'.split())
assert {r for r in a.keys()&b.keys() if a[r].get('Footprint')!=b[r].get('Footprint')}=={'C407','C156','C204'}
assert { (r,n):y[r,n] for r,n in x.keys()&y.keys() if x[r,n]!=y[r,n]}=={
    ('R125','2'):'GND', ('C802','2'):'+3V3', ('R809','1'):'GND',
    ('U405','3'):'CORE_RAILS_GOOD', ('U801','5'):'unconnected-(U801-QOD-Pad5)'}
assert len(x.keys()-y.keys())==48 and len(y.keys()-x.keys())==11
for r,nets in {
    'Q121':['5V_UV_RELEASE','5V_EN','5V_VIN'],'C140':['5V_SOURCE','GND'],
    'R174':['GND','3V3_FB_ADJ'],'C170':['3V3_SOURCE','3V3_FB_ADJ'] ,'R155':['3V3_SOURCE','3V3_FB_ADJ'],
    'C407':['/GPS/GPS_STORE','GND'],'C805':['SD_SLEW','+3V3'],'C802':['SD_SLEW','+3V3'],'R809':['GND','SD_3V3'],
    'U405':['3V3_VIN','GND','CORE_RAILS_GOOD','unconnected-(U405-NC-Pad4)','GPS_CHARGE_3V6']
}.items():
    assert [y[r,str(pin+1)]for pin in range(len(nets))]==nets,(r,nets,[y[r,str(pin+1)]for pin in range(len(nets))])
for r in a.keys() & b.keys():assert a[r]['id']==b[r]['id'],r
moved=load(E/'placement.json')['positions_mm_deg_side']
delta=[]
for r in sorted(a.keys()|b.keys()):
    p=a.get(r,{});q=b.get(r,{})
    changes=[k for k in ['MPN','Footprint','Value','Assembly','Description']if p.get(k)!=q.get(k)]
    if r in moved:changes.append('placement')
    if r in a and r in b and any(x.get(k)!=y.get(k) for k in x if k[0]==r):changes.append('connection')
    if not changes:continue
    delta.append(dict(ref=r,change='added' if r not in a else 'deleted' if r not in b else ' '.join(changes),
        prior=p.get('MPN',''),candidate=q.get('MPN',''),old_land=p.get('Footprint',''),candidate_land=q.get('Footprint',''),
        x_y_angle_side=' '.join(map(str,moved.get(r,()))),function=q.get('Description',''),source=q.get('Datasheet',''),status='HOLD'))
table('component-delta.csv',delta)
table('pin-delta.csv',[dict(ref=r,pin=n,before=x.get((r,n),''),candidate=y.get((r,n),''))for r,n in sorted(x.keys()|y.keys()) if x.get((r,n))!=y.get((r,n))])
erc=load(C/'erc.json')
assert len(erc['sheets'])==21 and not any(page['violations'] for page in erc['sheets'])
assert load(E/'cad/GR86_Rev1.kicad_pro')['erc']['erc_exclusions']==[]
d9=load(C/'drc9.json');d10=load(C/'drc10.json')
pending=opens(d10)
assert opens(d9)==pending and sum(pending.values())==84 and len(pending)==34
assert all(n in y.values() for n in pending)
table('unrouted-HOLD.csv',[dict(net=n,open_connections=v,status='HOLD')for n,v in sorted(pending.items())])
baseline=opens(load(B/'checks/drc10.json'))
assert sum(baseline.values())==96 and len(baseline)==41
table('open-delta-HOLD.csv',[dict(net=n,E917=baseline[n],E918=pending[n],delta=pending[n]-baseline[n],
    status='net retired' if n not in y.values() else 'HOLD' if pending[n] else 'no open reported')for n in sorted(baseline.keys()|pending.keys())])
pdf=(C/'E918-HOLD.pdf').read_bytes()
assert pdf.startswith(b'%PDF-') and pdf.rstrip().endswith(b'%%EOF') and len(re.findall(rb'/Type\s*/Page\b',pdf))==21
assert len(list((E/'cad').glob('*.kicad_sch')))==21
if len(sys.argv)>1 and sys.argv[1]!='--write':
    work=Path(sys.argv[1])
    assert opens(load(work/'drc10.json'))==opens(load(work/'drc9.json'))==pending
    new=load(work/'erc.json')
    for k in (new,erc):k.pop('date')
    assert new==erc
    def normalized(path):
        xml=ET.parse(path)
        for key in ['source','date']:xml.find('design/'+key).text=''
        for t in xml.findall('libraries/library/uri'):t.text=Path(t.text).name
        return ET.tostring(xml.getroot())
    assert normalized(work/'native.xml')==normalized(C/'native.xml')
print(len(b),'parts and bare sites,',len(y),'pins,',len(delta),'delta rows, 21 sheets, no ERC exclusions')
print('Dual PCB report agreement.',sum(pending.values()),'open connections on',len(pending),'nets. Routing HOLD.')
