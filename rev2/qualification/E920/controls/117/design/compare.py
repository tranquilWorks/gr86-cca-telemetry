"""Native pin, procurement, placed component and routing delta with regression controls."""
import json,csv,io,re,sys,math
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

E=Path(__file__).resolve().parents[1]
B=E.with_name('E919')
C=E/'checks'
if not __debug__:raise SystemExit('Run with assertions')
def table(name,rows,columns=None):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=columns if columns is not None else list(rows[0]),lineterminator='\n')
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
assert len(b)==449 and len(y)==1266 and len(set(y.values()))==297
assert len(x)==1163 and len(a)==415
assert not set(y.values())&{'5V_RON','5V_RIPPLE','5V_SHUNT_ANODE','SD_QOD'}
assert not any(n.startswith('3V3_BULK_')for n in y.values())
assert not set(a)-set(b)
assert set(b)-set(a)==set('C1410 C176 R1405 R1406 R178 R179 R180 R181 R182 U1402 U156 C175 C806 C807 C808 C809 D802 R175 R176 R177 R414 R810 R811 R812 R813 R814 R815 R816 R817 R818 U802 U803 U804 U805'.split())
assert {r for r in a.keys()&b.keys() if a[r].get('MPN')!=b[r].get('MPN')}==set(
    'C139 L121 R126 R128 R131 R136 R808 R809'.split())
assert all(a[r].get('Footprint')==b[r].get('Footprint') for r in a)
assert x.keys()<=y.keys() and len(y.keys()-x.keys())==103
assert {'.'.join(k):y[k] for k in x if x[k]!=y[k]}=={
    'U1401.14':'SENSOR_ENABLE','U151.7':'3V3_SYNC',
    'R153.2':'3V3_SERIES','U151.5':'3V3_RT','R807.2':'SD_CLK_LINK','U801.3':'SD_SWITCH_ON',
    **dict.fromkeys(('D801.2','J801.3','R801.2'),'SD_CMD_CARD'),
    **dict.fromkeys(('D801.5','J801.7','R802.2'),'SD_DAT0_CARD')}
for r,nets in {
    'U1402':['SENSOR_ENABLE','GND','CORE_RAILS_GOOD','unconnected-(U1402-CT-Pad4)','+3V3','+3V3'],
    'C1410':['+3V3','GND'],'R1405':['CORE_RAILS_GOOD','SENSOR_ENABLE'],'R1406':['SENSOR_ENABLE','GND'],
    'U156':['CLOCK_VIN','GND','CLOCK_SET','GND','CLOCK_VIN','CLOCK_OUT'],
    'R178':['CLOCK_SET','GND'],'R179':['CLOCK_OUT','3V3_SYNC'],'R180':['3V3_SYNC','GND'],
    'R181':['3V3_VIN','CLOCK_VIN'],'R182':['CLOCK_VIN','3V3_SYNC'],'C176':['CLOCK_VIN','GND'],
    'U802':'SD_BUS_ON SD_CLK_LINK SD_CLK SD_BUS_ON SD_CMD SD_CMD_CARD GND SD_DAT0_CARD SD_DAT0 SD_BUS_ON SD_SWITCH_ON SD_ARM SD_POWER_EN SD_MUX_VDD'.split(),
    'U803':'SD_CLOCK_REQ GND +3V3 SD_ARM +3V3 SD_CLEAR_N'.split(),
    'U804':'CORE_RAILS_GOOD SD_REF INPUT_MON GND CARD_MON SD_REF SD_BUS_ON +3V3'.split(),
    'U805':'CORE_RAILS_GOOD GND SD_POWER_EN SD_CLOCK_REQ +3V3 SD_CLEAR_N'.split(),
    'D802':['+3V3','SD_3V3','SD_MUX_VDD'],'C806':['SD_MUX_VDD','GND'],
    **dict.fromkeys(('C807','C808','C809'),['+3V3','GND']),
    'R808':['SD_POWER_EN','GND'],'R810':['SD_SWITCH_ON','GND'],'R811':['SD_SWITCH_ON','SD_BUS_ON'],
    'R812':['5V_VIN','INPUT_MON'],'R813':['INPUT_MON','GND'],'R814':['+3V3','SD_REF'],
    'R815':['SD_REF','GND'],'R816':['SD_3V3','CARD_MON'],'R817':['CARD_MON','GND'],
    'C175':['3V3_VIN','C175_RETURN'],'R176':['C175_RETURN','GND'],
    'R153':['3V3_SOURCE','3V3_SERIES'],'R177':['3V3_SERIES','+3V3'],'R818':['SD_CLK','GND'],
    'R175':['3V3_RT','GND'],'R414':['GPS_CHARGE_3V6','GND'],
    'C141':['5V_UV_RELEASE','GND'],'R140':['5V_VIN','5V_EN'],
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
assert len(erc['sheets'])==22 and not any(page['violations'] for page in erc['sheets'])
assert load(E/'cad/GR86_Rev1.kicad_pro')['erc']['erc_exclusions']==[]
d9=load(C/'drc9.json');d10=load(C/'drc10.json')
pending=opens(d10)
assert opens(d9)==pending and not pending, pending
assert all(n in y.values() for n in pending)
table('unrouted-HOLD.csv',[dict(net=n,open_connections=v,status='HOLD')for n,v in sorted(pending.items())],['net','open_connections','status'])
baseline=opens(load(B/'checks/drc10.json'))
assert sum(baseline.values())==87 and len(baseline)==34
assert all(n in x.values() for n in baseline)
table('open-delta-HOLD.csv',[dict(net=n,E919=baseline[n],E920=pending[n],delta=pending[n]-baseline[n],
    status='net retired' if n not in y.values() else 'HOLD' if pending[n] else 'no open reported')for n in sorted(baseline.keys()|pending.keys())])
pdf=(C/'E920-HOLD.pdf').read_bytes()
assert pdf.startswith(b'%PDF-') and pdf.rstrip().endswith(b'%%EOF') and len(re.findall(rb'/Type\s*/Page\b',pdf))==22
assert len(list((E/'cad').glob('*.kicad_sch')))==22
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
print(len(b),'parts and bare sites,',len(y),'pins,',len(delta),'delta rows, 22 sheets, no ERC exclusions')
print('Dual PCB report agreement.',sum(pending.values()),'open connections on',len(pending),'nets. Manufacturing HOLD.')
