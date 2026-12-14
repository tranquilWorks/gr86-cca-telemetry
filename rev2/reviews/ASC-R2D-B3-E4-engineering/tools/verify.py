"""Check an unpacked B3-E4 engineering review. No release authority."""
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
 ('C136','1'):'5V_SOURCE',('C136','2'):'C136_RETURN',('R136','1'):'C136_RETURN',('R136','2'):'GND'}
v=bind('evidence/native.xml','evidence/BOM.csv')
for ref,qty in dict(C102=4.7e-9,R102=3.3e6,R103=169000,R104=14700,R114=576000,R115=20e6,R116=20e6,R121=34000,R122=2550,R123=2400,R124=5490,C126=180e-12,C131=100e-6,C136=100e-6,R131=.033,R136=.033).items():
 assert abs(v[ref]/qty-1)<1e-10,ref
assert all(not s['violations'] for s in read('evidence/erc')['sheets'])
assert not any(read('evidence/drc')[k] for k in ['schematic_parity','violations','unconnected_items'])
assert not any(read('evidence/ipc')[k] for k in ['unmatched','shorts','opens','unprobed_conductive_groups'])
assert read('evidence/drills')['counts']==dict(NPTH_hits=21,PTH_hits=826,PTH_slots=4)
w=rows('evidence/webs');assert len(w)==1560 and min(float(r[k]) for r in w for k in ['gap_mask_mm','gap_paste_mm'])>=.1
print('CAD, net delta, fitted model inputs, drill geometry and CAM continuity checked')
r=rows('evidence/labels')
assert len(r)==len({a['reference'] for a in r})==368
assert collections.Counter(q['process'] for q in r)==dict(SMT=311,MIXED=1,OWNER=1,DNP=47,TH=8)
for s in ['top','bottom']:
 for i in [1,2]:assert Path('evidence/'+s+'-'+str(i)+'.png').stat().st_size>10000
 l=[tuple(float(q[k+'_pt']) for k in ['left','bottom','right','top']) for q in r if q['side']==s]
 for i,(x,y,u,v) in enumerate(l):
  assert 0<x<u<2384 and 0<y<v<1684
  assert all(x>=c or y>=d or u<=a or v<=b for a,b,c,d in l[:i])
p=rows('evidence/CPL');sm=rows('forms/SMT-with-J1201');hand=rows('forms/manual')
assert len(p)==320 and len(sm)==312 and len(hand)==8 and sorted(p,key=str)==sorted(sm+hand,key=str)
assert len({(r['side'],r['aperture']) for r in rows('evidence/paste-links')})==933
m={r:i['MPN'] for i in rows('evidence/BOM') for r in i['Designator'].split(',')}
assert len(m)==320 and m=={r:i['mpn'] for i in rows('forms/material') for r in i['refs'].split()}
assert all(r['candidate_mark']=='GR86 R2D B3-E4' and r['disposition']=='UNTESTED' for r in rows('forms/article'))
print('320 positions, 933 apertures, 137 exact MPN requests, both assembly sheets checked')
for tag,n in [('restart47',24),('cross47',84),('fall47',25),('band47',146),('startup',54)]:
 r=[x for x in rows('results/'+tag) if x.get('C102_nF','4.7')=='4.7']
 assert len(r)==n and all(x.get('pass_case',x.get('single_stop_and_start'))=='True' and x.get('initial_regulation','True')=='True' for x in r)
 print(tag,n,'passed')
assert sum(r['pass_case']=='False' for r in rows('results/startup') if r['C102_nF']=='10')==6
cases={(s,str(i),k):str(q['bank_start']!='hard_connected') for s in ['main','uvlo','timing'] for i,q in enumerate(rows('power/issued/'+s),2) for k in ['hot','fast']}
for tag,n in [('fullFinal',13664),('phaseB',612),('refineB',108),('length',478),('opposite',478),('minimum',478),('nominal',478)]:
 r=rows('results/'+tag);assert len(r)==n
 if tag=='fullFinal':
  assert {(x['suite'],x['line'],x['corner']):x['expected'] for x in r}==cases and sum(x['expected']=='False' for x in r)==32
 assert all(x['pass']==x['expected'] for x in r)
 ok=[x for x in r if x['expected']=='True']
 for x in ok:
  t=lambda k:float(x[k])
  assert [int(x[k]) for k in 'ron ra cb rt rb n poly cap L'.split()]==[34000,5490,180,2550,2400,2,100,200,15]
  assert not checks(min(t('pre_min_V'),t('min_V')),max(t('pre_max_V'),t('max_V')),t('short_ns'),t('sw_min_ns'),t('sw_max_ns'),t('ripple_mV'),t('step_ns'),.5,.5,.5,int(x['cycles']))
 print(tag,len(ok),'pass,',len(r)-len(ok),'faults rejected, min lower/upper mV, period ns, ripple mV',*[round(min(float(x[k]) for x in ok),5) for k in ('lower_mV','upper_mV','short_ns','ripple_mV')])
assert sum(x['pass']=='False' for x in rows('results/open'))==15
r=rows('results/dense');assert len(r)==8 and all(x['bench']==x['model']=='pass' for x in r)
assert [i['result'] for i in rows('evidence/mutations')]==['accepted']+9*['rejected']
host=Path('evidence/host.log').read_text()
assert sum(map(int,re.findall(r'Ran (\d+) tests',host)))==54 and 'FAILED' not in host
with zipfile.ZipFile('H2-station-review.zip') as z:
 assert z.testzip() is None and all(z.read(n)==(Path('service')/n).read_bytes() for n in z.namelist())
assert check(Path('forms'))==read('evidence/hold') and read('evidence/hold')['status']=='HOLD'
print('Eight independently reduced window tests, 54 station tests and nine rejected mutations checked')
print('HOLD. No bench evidence or supplier or release approval.')

