"""Move the physical load step only. Keep the capture and decision windows fixed."""
import sys,os,csv,tempfile,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ['ISSUED_CASES']='issued'
sys.argv=['phase','..']
from regulated import read,conditions,bind
from model import simulate
v=bind('../evidence/native.xml','../evidence/BOM.csv')
source=Path('sync.cpp').read_text()
a=source.index('        double target=')
b=source.index('        // A resistive',a)
body=source[a:b].replace('.006','t_apply').replace('.008','t_release')
source=source[:a]+"""        const double shift=std::atof(std::getenv("LOAD_DELAY_NS"))*1e-9;
        const double t_apply=.006+shift,t_release=.008+shift;
"""+body+source[b:]
trials={'layout':v}
for j,r in enumerate([i for i in read('../evidence/search.csv') if i['decision']=='survivor'],1):
 a,b,c,d,e,f=map(float,[r[k] for k in 'R121 R124 cb rt rb poly'.split()])
 trials['S'+str(j)]=dict(v,R121=a,R124=b,C126=c*1e-12,R122=d,R123=e,C131=f*1e-6)
inputs={k:read('issued/'+k+'.csv') for k in ['timing','uvlo','main']}
def run(job):
 trial,suite,n,corner,delay,step=job
 case,env=conditions(inputs[suite][n-2],corner);case['dt_ns']=step
 env['LOAD_DELAY_NS']=str(delay)
 r=simulate(exe,trials[trial],case,env=env)
 return dict(trial=trial,suite=suite,line=n,corner=corner,delay_ns=delay,dt_ns=step,**{k:r[k] for k in 'pass reason pre_min_V pre_max_V min_V max_V short_ns ripple_mV current_limit_cutoffs'.split()})
cases=[('uvlo',736,'hot'),('uvlo',737,'hot'),('uvlo',1940,'fast'),('uvlo',2009,'hot'),('timing',205,'hot'),('timing',239,'fast'),('timing',254,'fast'),('main',2977,'hot')]
with tempfile.TemporaryDirectory() as temp,ThreadPoolExecutor(6) as pool,open('../evidence/phase.csv','w') as f:
 src=Path(temp)/'phase.cpp';src.write_text(source);exe=Path(temp)/'phase'
 subprocess.run(['c++','-O3','-std=c++17',src,'-o',exe],check=True)
 jobs=[(key,*case,delay,5) for key in trials for case in cases for delay in range(0,2001,125)]
 rs=list(pool.map(run,jobs))
 for i,r in enumerate(rs):
  if i==0:w=csv.DictWriter(f,r,lineterminator='\n');w.writeheader()
  w.writerow(r)
 # Refine the largest rail departures on each population, retaining the same load shift.
 for t in trials:
  part=[r for r in rs if r['trial']==t]
  for k,fn in [('max_V',max),('min_V',min),('pre_min_V',min),('short_ns',min),('ripple_mV',min)]:
   r=fn(part,key=lambda x:x[k])
   w.writerow(run((t,r['suite'],r['line'],r['corner'],r['delay_ns'],.625)))

