"""Check package integrity and report the *actual* expected failures on the unapproved design."""
from pathlib import Path
import xml.etree.ElementTree as et
import csv,json,hashlib,collections
def rows(n):return list(csv.DictReader(open('evidence/'+n+'.csv')))
def read(n):return json.load(open('evidence/'+n+'.json'))
def pins(n):
 return {(p.get('ref'),p.get('pin')):k.get('name') for k in et.parse('evidence/'+n+'.xml').findall('nets/net') for p in k.findall('node')}
a,b=pins('native'),pins('prototype')
assert {k:b.get(k) for k in set(a)|set(b) if a.get(k)!=b.get(k)}=={
 ('R103','2'):'GND', ('R114','1'):'REV_BLOCKED_12V',('R114','2'):'INPUT_OV',('R115','1'):'INPUT_GATE_DRIVE',('R115','2'):'Net-(R115-Pad2)',('R116','1'):'Net-(R115-Pad2)',('R116','2'):'INPUT_UV'}
for f in ['erc','prototype-erc']:assert all(not s['violations'] for s in read(f)['sheets'])
assert not any(read('drc')[k] for k in ['schematic_parity','violations','unconnected_items'])
assert not any(read('ipc')[k] for k in ['unmatched','shorts','opens','unprobed_conductive_groups'])
w=rows('webs');assert len(w)==1496 and min(float(r[k]) for r in w for k in ['gap_mask_mm','gap_paste_mm'])>=.1
r=rows('labels');assert len({a['reference'] for a in r})==363
assert collections.Counter(q['process'] for q in r)==dict(SMT=306,MIXED=1,OWNER=1,DNP=47,TH=8)
for s in ['top','bottom']:
 for i in [1,2]:assert Path('evidence/'+s+'-'+str(i)+'.png').stat().st_size>10000
 l=[tuple(float(q[k+'_pt']) for k in ['left','bottom','right','top']) for q in r if q['side']==s]
 for i,(x,y,u,v) in enumerate(l):
  assert 0<x<u<2384 and 0<y<v<1684
  assert all(x>=c or y>=d or u<=a or v<=b for a,b,c,d in l[:i])
assert [i['result'] for i in rows('mutations')]==['accepted']+9*['rejected']
assert len(rows('all-windows'))==12 and len(rows('convergence'))==50
print('Power screens (G = ngspice gear, trap separately marked in CSV)')
for name,n in [('divider',262),('positive',262),('gate',112),('refine',127),('scaled',88),('check-scaled',146),('recovery',24),('recovery-positive',24),('recovery-gate',24),('recovery-scaled',24)]:
 r=rows(name);assert len(r)==n
 print(name,n,'passed',sum(i.get('pass_case',i.get('single_stop_and_start'))=='True' for i in r),'unsolved',sum(i.get('solved')=='False' or i.get('solver')=='unresolved' for i in r))
for name in ['full-layout','full1','full2','full-common','full-challenge']:
 r=rows(name);assert len(r)==13664==len(set((x['suite'],x['line'],x['corner']) for x in r))
 ok=[i for i in r if i['expected']=='True'];controls=[i for i in r if i['expected']=='False']
 assert len(ok)==13632 and len(controls)==32 and all(i['pass']=='False' for i in controls)
 bad=[i for i in ok if i['pass']!='True']
 print(name,len(ok),'expected pass,',len(bad),'failed',dict(collections.Counter(i['reason'] or 'legacy' for i in bad)),', 32 negative controls rejected')
 if name=='full-common':
  assert all(int(i['cycles'])>=3 for i in ok)
  for k in ['min_V','max_V','pre_min_V','pre_max_V','ripple_mV','short_ns']:
   row=(max if 'max' in k else min)(ok,key=lambda i:float(i[k]))
   print(k,row[k],row['suite'],row['line'],row['corner'])
assert read("drills")["counts"]=={"NPTH_hits":21,"PTH_hits":794,"PTH_slots":4}
assert len(rows("phase"))==705
key=lambda r:tuple(r[k] for k in "R121 R124 L121 cb bank rt rb poly".split())
search=rows("search");holdout=rows("holdout")
assert len(search)==len(set(map(key,search)))==720 and len(holdout)==4
assert {key(r) for r in search if r["decision"]=="survivor"}==set(map(key,holdout))
assert all(r["pass"]=="False" and r["expected"]=="True" for r in search+holdout if r["decision"]=="reject")
assert all(r["decision"]=="reject" for r in holdout)
assert read('hold')['status']=='HOLD'
print('HOLD. Software checks completed. Engineering or supplier evidence is still required.')

