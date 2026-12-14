"""Check an unpacked B3-E6 engineering review. No release authority."""
from pathlib import Path
import xml.etree.ElementTree as et
import csv,json,hashlib,collections,sys,zipfile,re,os
from gate import check
if not __debug__:raise SystemExit("Requires assertions enabled")
sys.path.insert(0,'power')
from model import bind
from limits import checks
def rows(p):return list(csv.DictReader(open(p+'.csv')))
def read(p):return json.load(open(p+'.json'))
def pins(p):
 return {(x.get('ref'),x.get('pin')):k.get('name') for k in et.parse(p+'.xml').findall('nets/net') for x in k.findall('node')}
a,b=pins('reference/base'),pins('evidence/native')
assert {k:b.get(k) for k in set(a)|set(b) if a.get(k)!=b.get(k)}=={
 ('R103','2'):'GND', ('R114','1'):'REV_BLOCKED_12V',('R114','2'):'INPUT_OV',('R115','1'):'INPUT_GATE_DRIVE',('R115','2'):'Net-(R115-Pad2)',('R116','1'):'Net-(R115-Pad2)',('R116','2'):'INPUT_UV',
 ('C136','1'):'5V_SOURCE',('C136','2'):'C136_RETURN',('R136','1'):'C136_RETURN',('R136','2'):'GND', ('R123','2'):'5V_SOURCE', ('R137','1'):'5V_SHUNT_ANODE',('R137','2'):'GND'}
a=pins('start/native')
assert {k:b.get(k) for k in set(a)|set(b) if a.get(k)!=b.get(k)}=={('R123','2'):'5V_SOURCE',('R137','1'):'5V_SHUNT_ANODE',('R137','2'):'GND'}
v=bind('evidence/native.xml','evidence/BOM.csv')
for ref,qty in dict(C102=4.7e-9,R102=3.3e6,R103=169000,R104=14700,R114=576000,R115=20e6,R116=20e6,R121=34800,R122=1330,R123=15800,R124=43200,R137=120,C125=2.2e-9,C126=560e-12,C127=33e-6,C128=33e-6,C131=220e-6,C136=220e-6,R131=.033,R136=.033).items():
 assert abs(v[ref]/qty-1)<1e-10,ref
assert all(not s['violations'] for s in read('evidence/erc')['sheets'])
assert not any(read('evidence/drc')[k] for k in ['schematic_parity','violations','unconnected_items'])
assert not any(read('evidence/ipc')[k] for k in ['unmatched','shorts','opens','unprobed_conductive_groups'])
assert read('evidence/drills')['counts']==dict(NPTH_hits=21,PTH_hits=835,PTH_slots=4)
w=rows('evidence/webs');assert len(w)==1578 and min(float(r[k]) for r in w for k in ['gap_mask_mm','gap_paste_mm'])>=.1
print('CAD, net delta, fitted model inputs, drill geometry and CAM continuity checked')
r=rows('evidence/labels')
assert len(r)==len({a['reference'] for a in r})==369
assert collections.Counter(q['process'] for q in r)==dict(SMT=312,MIXED=1,OWNER=1,DNP=47,TH=8)
for s in ['top','bottom']:
 for i in [1,2]:assert Path('evidence/'+s+'-'+str(i)+'.png').stat().st_size>10000
 l=[tuple(float(q[k+'_pt']) for k in ['left','bottom','right','top']) for q in r if q['side']==s]
 for i,(x,y,u,v) in enumerate(l):
  assert 0<x<u<2384 and 0<y<v<1684
  assert all(x>=c or y>=d or u<=a or v<=b for a,b,c,d in l[:i])
p=rows('evidence/CPL');sm=rows('forms/SMT-with-J1201');hand=rows('forms/manual')
assert len(p)==321 and len(sm)==313 and len(hand)==8 and sorted(p,key=str)==sorted(sm+hand,key=str)
assert len({(r['side'],r['aperture']) for r in rows('evidence/paste-links')})==935
m={r:i['MPN'] for i in rows('evidence/BOM') for r in i['Designator'].split(',')}
assert len(m)==321 and m=={r:i['mpn'] for i in rows('forms/material') for r in i['refs'].split()}
assert all(r['candidate_mark']=='GR86 R2D B3-E6' and r['disposition']=='UNTESTED' for r in rows('forms/article'))
print('321 positions, 935 apertures, 138 exact MPN requests, both assembly sheets checked')
for tag,n in [('restart47',24),('cross47',84),('fall47',25),('band47',146),('startup',138)]:
 r=[x for x in rows('results/'+tag) if x.get('C102_nF','4.7')=='4.7']
 assert len(r)==n and all(x.get('pass_case',x.get('single_stop_and_start'))=='True' and x.get('initial_regulation','True')=='True' for x in r)
 print(tag,n,'passed')
assert sum(r['pass_case']=='False' for r in rows('results/startup') if r['C102_nF']=='10')==12
from power_check import score
power=score()
assert power['status']=='PASS' and power==read('evidence/power')
print('Corrected switching model',power['status'],power['failed'],'of',power['required'],'required cases failed,',power['rejected_controls'],'deliberate faults rejected')
assert [i['result'] for i in rows('evidence/mutations')]==['accepted']+9*['rejected']
host=Path('evidence/host.log').read_text()
assert sum(map(int,re.findall(r'Ran (\d+) tests',host)))==54 and 'FAILED' not in host
with zipfile.ZipFile('H2-station-review.zip') as z:
 assert z.testzip() is None and all(z.read(n)==(Path('service')/n).read_bytes() for n in z.namelist())
assert check(Path('forms'))==read('evidence/hold') and read('evidence/hold')['status']=='HOLD'
print('54 station tests and nine rejected mutations checked')
print('HOLD. No bench evidence or supplier or release approval.')

