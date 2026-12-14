import sys,os,csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ['ISSUED_CASES']='issued'
sys.argv=['convergence','..']
from regulated import read,conditions,bind
from model import simulate
v=bind('../evidence/native.xml','../evidence/BOM.csv')
def run(job):
 trial,suite,n,corner,dt=job
 values=v if trial=='layout' else dict(v,R121=36500,R124=4870,C126=160e-12,R122=2430,R123=2290)
 case,env=conditions(read(Path('issued')/(suite+'.csv'))[n-2],corner);case['dt_ns']=dt
 r=simulate('./freq',values,case,env=env)
 return dict(trial=trial,suite=suite,line=n,corner=corner,dt_ns=dt,**{k:r[k] for k in 'pass reason pre_min_V pre_max_V min_V max_V short_ns sw_min_ns sw_max_ns ripple_mV cycles current_limit_cutoffs whole_peak_A loaded_rms_A'.split()})
jobs=[(name,suite,n,corner,dt) for name in ['layout','trial2'] for suite,n,corner in [('timing',205,'hot'),('main',2977,'hot'),('uvlo',1721,'hot'),('timing',254,'fast'),('uvlo',736,'hot')] for dt in [5,2.5,1.25,.625,.3125]]
with ThreadPoolExecutor(5) as pool,open('../evidence/convergence.csv','w') as f:
 for i,r in enumerate(pool.map(run,jobs)):
  if not i:w=csv.DictWriter(f,r,lineterminator='\n');w.writeheader()
  w.writerow(r)

