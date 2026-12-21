"""Native pin, procurement, placed component and routing delta with regression controls."""
import json,csv,io,re,sys,math
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

E=Path(__file__).resolve().parents[1]
B=E.with_name('E913')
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
assert len(b)==424 and len(y)==1196
assert not set(y.values())&{'5V_RON','5V_RIPPLE','5V_SHUNT_ANODE'}
assert set(a)-set(b)==set('R121 R124 C125 C126 U122 R129 R137 C130'.split())
assert set(b)-set(a)==set('C137 C138 C139 C169 C408 C409 D122 Q154 Q155 Q156 R138 R139 R171 R172 R173 R413 U155 U405'.split())
assert {(r,n) for (r,n)in x.keys()&y.keys() if x[r,n]!=y[r,n] and r!='U121'}=={
    ('C206','1'),('U123','5'),('R132','1'),('C133','1'),('R169','2'),
    ('R123','1'),('R123','2'),('R122','1'),('R122','2')}
for r in a.keys() & b.keys():assert a[r]['id']==b[r]['id'],r
moved=load(E/'placement.json')['positions_mm_deg_side']
delta=[]
for r in sorted(a.keys()|b.keys()):
    p=a.get(r,{});q=b.get(r,{})
    changes=[k for k in ['MPN','Footprint','Value','Assembly','Description']if p.get(k)!=q.get(k)]
    if r in moved:changes.append('placement')
    if not changes:continue
    delta.append(dict(ref=r,change='added' if r not in a else 'deleted' if r not in b else ' '.join(changes),
        prior=p.get('MPN',''),candidate=q.get('MPN',''),old_land=p.get('Footprint',''),candidate_land=q.get('Footprint',''),
        x_y_angle_side=' '.join(map(str,moved.get(r,()))),function=q.get('Description',''),source=q.get('Datasheet',''),status='HOLD'))
table('component-delta.csv',delta)
table('pin-delta.csv',[dict(ref=r,pin=n,before=x.get((r,n),''),candidate=y.get((r,n),''))for r,n in sorted(x.keys()|y.keys()) if x.get((r,n))!=y.get((r,n))])
erc=load(C/'erc.json')
v,=[v for page in erc['sheets'] for v in page['violations']]
assert len(erc['sheets'])==21 and v['excluded']and v['type']=='pin_to_pin' and 'TPS22953 SLVSCT5D'in v['comment']
assert [i['uuid']for i in v['items']]==['ea7d0c87-3049-5e53-b44b-93ad2bfb03f0','b3db4342-5bbe-5368-8699-9d5eae024576']
d9=load(C/'drc9.json');d10=load(C/'drc10.json')
pending=opens(d10)
assert opens(d9)==pending and sum(pending.values())==96 and len(pending)==41
assert all(n in y.values() for n in pending)
table('unrouted-HOLD.csv',[dict(net=n,open_connections=v,status='HOLD')for n,v in sorted(pending.items())])
pdf=(C/'E917-HOLD.pdf').read_bytes()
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
print(len(b),'parts and bare sites,',len(y),'pins,',len(delta),'delta rows, 21 sheets, one inherited ERC exclusion')
print('Dual PCB report agreement.',sum(pending.values()),'open connections on',len(pending),'nets. Routing HOLD.')
