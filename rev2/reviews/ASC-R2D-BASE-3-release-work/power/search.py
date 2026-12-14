import sys,os,csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent;os.chdir(root.parent)
tag='critical';opts=[]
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
def screen(o):
 for count,r in enumerate(small,1):
  v=job((o,r))
  if not v[13]:return v[:8]+[count,len(small),'reject']+v[8:]
 return list(o)+[count,len(small),'survivor']+['']*(5+len(keys))
import itertools,collections
priority=collections.Counter((r['suite'],int(r['line']),r['corner']) for r in read('evidence/critical.csv') if r['pass']=='False')
small.sort(key=lambda r:-priority[r['suite'],r['line'],r['corner']])
options=list(itertools.product([34000,34800,35700,36500,37400],[4990,5110,5230,5360,5490,5620], [15],[150,160,180,200],[200],[(2670,2520),(2430,2290),(2800,2640)],[220,270]))
skip=int(os.getenv('SKIP','0'))
with open('evidence/search.csv','a' if skip else 'w') as f,ThreadPoolExecutor(14) as pool:
 w=csv.writer(f,lineterminator='\n')
 if not skip:w.writerow('R121 R124 L121 cb bank rt rb poly tried required decision suite line corner step_ns expected'.split()+keys)
 for row in pool.map(screen,[(a,b,l,c,x,*pair,p) for a,b,l,c,x,pair,p in options[skip:]]):
  w.writerow(row);f.flush()
