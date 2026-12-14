import sys,os,csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent;os.chdir(root.parent)
tag='full';opts=[]
os.environ['ISSUED_CASES']=str(root/'issued');sys.path.insert(0,'power')
sys.argv=['x','fix']
from regulated import read,bind,E2,conditions
from model import simulate
v=bind('evidence/native.xml','evidence/BOM.csv')
src={s:read(E2/(s+'.csv')) for s in ['timing','main','uvlo']}
small=[dict(suite=s,line=i,corner=k,expected=r['bank_start']!='hard_connected') for s in ['timing','uvlo','main'] for i,r in enumerate(src[s],2) for k in ['hot','fast']]
if not tag.startswith('full'):
 ids={(r['suite'],int(r['line']),r['corner']) for r in read('power/'+tag+'-cases.csv')}
 small=[r for r in small if (r['suite'],r['line'],r['corner']) in ids]
offset=int(os.getenv("RESUME",0))
jobs=[(o,r) for o in opts for r in small]
if offset:
 old=read("evidence/"+tag+".csv");assert len(old)==offset and offset<=len(jobs)
 for r,(o,p) in zip(old,jobs):
  assert (r['suite'],int(r['line']),r['corner'])==(p['suite'],p['line'],p['corner'])
  assert tuple(int(r[k]) for k in 'R121 R124 L121 cb bank rt rb poly'.split() if k in r)==o
def job(params):
 (a,b,l,cb,bank,rt,rb,*poly),r=params
 dcr,rms,sat={15:(.028,9,12.5),22:(.037,9,12),33:(.058,8,11),47:(.09,6.5,9.5)}[l]
 s,i,k=r['suite'],int(r['line']),r['corner']
 case,env=conditions(src[s][i-2],k)
 rec=simulate('power/freq',dict(v,C131=poly[0]*1e-6 if poly else v["C131"],R122=rt,R123=rb,C126=cb*1e-12,C127=bank*1e-6/2,C128=bank*1e-6/2,R121=a,R124=b,L121=l*1e-6,DCR_max_25C_ohm=dcr,Irms_A=rms,Isat_A=sat),case,env=env)
 return [a,b,l,cb,bank,rt,rb,*poly,s,i,k,case['dt_ns'],r.get('expected_pass',r.get('expected'))]+[rec[x] for x in keys]
keys='pass original min_V max_V cycles short_ns sw_min_ns sw_max_ns ripple_mV reason settled_max_Hz whole_peak_A loaded_rms_A cold_peak_V pre_min_V pre_max_V current_limit_cutoffs'.split()
import itertools,collections
def key(r):return r['suite'],int(r['line']),r['corner']
critical={key(r) for r in read('power/critical-cases.csv')}
p={}
for name in ['full-common','full-challenge','full2','full1']:
 for r in read('evidence/'+name+'.csv'):
  if r['expected']=='False':continue
  score=min(float(r['min_V'])-4.90,5.10-float(r['max_V']),float(r.get('pre_min_V',5))-4.90,(float(r['ripple_mV'])-13)*.001)
  p[key(r)]=min(p.get(key(r),1),score)
small=[r for r in small if key(r) not in critical]
small.sort(key=lambda r:p.get(key(r),2))
options=[tuple(int(r[k]) for k in 'R121 R124 L121 cb bank rt rb poly'.split()) for r in read('evidence/search.csv') if r['decision']=='survivor']
assert len(small)+len(critical)==13664
with open('evidence/holdout.csv','w') as f,ThreadPoolExecutor(12) as pool:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('R121 R124 L121 cb bank rt rb poly tried required decision suite line corner step_ns expected'.split()+keys)
 for o in options:
  for start in range(0,len(small),48):
   batch=list(pool.map(job,[(o,r) for r in small[start:start+48]]))
   bad=next((j for j in batch if j[12]!=j[13]),None)
   if bad:
    w.writerow(list(o)+[start+batch.index(bad)+1,len(small),'reject']+bad[8:]);f.flush();break
  else:
   w.writerow(list(o)+[len(small),len(small),'survivor']+['']*(5+len(keys)));f.flush()
