"""Check E3 design invariants and preserve negative data. Run with tools/verify.py."""
from pathlib import Path
from collections import Counter
import csv,json,hashlib,sys,xml.etree.ElementTree as et
from recertify import pinned
if not __debug__:raise SystemExit("Requires assertions enabled")
def rows(n):return list(csv.DictReader(open(n+'.csv')))
def r(n):return rows('review/'+n)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pins(f):return Counter((k.get('name'),x.get('ref'),x.get('pin')) for k in et.parse(f+'/native.xml').findall('nets/net') for x in k.findall('node'))
assert pins('prior')==pins('evidence') and sha('prior/BOM.csv')==sha('evidence/BOM.csv')
assert sha('cad/GR86_Rev1.kicad_pcb')=='a03900c3af98bb78c42d6b57965d536d482a74017d57b7961dcff08ccd96d640'
assert sha('results/fullFinal.csv')=='63cf7267944d6aeb3b13444aac237d18105ae160109c58762d3371b1b16365c4'
assert json.load(open('review/rebuild.json'))==pinned()
assert {i['ref'] for i in rows('evidence/assembly-changes')}=={'R931','R1215','D501'}
assert sum(i['review']=='inspect' for i in rows('prior/bends'))==81
assert len(r('bends'))==41 and all(i['review'] in ('short leg','overlap/tee') and not i['connector_near'] for i in r('bends'))
assert len(r('probes'))==55 and len(r('connector-pins'))==93
assert len(r('foil'))==933 and len(r('purchasing'))==137
assert len(r('mask-vias'))==0 and len(r('tight-courtyards'))<=99
assert sum(i['graph_mm']=='unresolved' for i in r('paths'))<=55
assert any(i['start']=='C803.1' and i['end']=='J801.4' and float(i['graph_mm'])<=7.72 and int(i['via_changes'])<=2 for i in r('paths'))
for a,b in [("D501.1","J701.3"),("D501.2","J701.1")]:
 assert any(i["start"]==a and i["end"]==b and float(i["graph_mm"])<=3.22 and i["via_changes"]=="0" for i in r("paths"))
for n,m in [('CAN2_SCK',1.151),('CAN2_MISO',1.45),('SD_CLK',.84)]:
 assert max(float(i['nearest_ground_barrel_mm']) for i in r('transitions') if i['net']==n)<=m
for a,b,mm,g in [('CAN2_INT_MCU','CAN2_SCK',15,.26),('ADC_DRDY_N','SD_CLK',6.22,.43),('CAN2_INT_MCU','CAN2_MOSI',16.42,.28)]:
 t=[i for i in r('coupling') if i['net1']==a and i['net2']==b]
 assert t and max(float(i['overlap_mm']) for i in t)<=mm and min(float(i['gap_mm']) for i in t)>=g
assert len(r('input'))==120 and all(q['solved']==q['pass_case']=='True' for q in r('input'))
assert len(r('port'))==384 and all(4.9<=float(q['lo_V'])<=float(q['hi_V'])<=5.1 for q in r('port'))
for n,k,f in [('edge80',72,0),('edge120',288,1),('tight80',36,0),('tight120',144,0),('resolve',45,9)]:
 a=r(n);bad=[i for i in a if i['pass']!='True']
 assert len(a)==k and len(bad)==f
 assert all((i['suite'],i['line'],i['corner'],i['reason'])==('main','3534','hot','ripple') and float(i['step_ns'])==.625 for i in bad)
assert len(r('findings'))==len({i['id'] for i in r('findings')})==59
assert all((Path('review')/i['evidence']).is_file() for i in r('findings'))
print('E3 review regression passed. All 59 findings accounted for. Extended ripple misses retained. HOLD.')

