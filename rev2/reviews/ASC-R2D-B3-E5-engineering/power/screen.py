"""Candidate search only. No change to production data."""
import sys,os,itertools,csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
os.chdir(root.parent)
os.environ['ISSUED_CASES']=str(root/'issued')
if len(sys.argv)==1:sys.argv.append("screen")
from regulated import bind,conditions,read
from model import simulate
v=bind('evidence/native.xml','evidence/BOM.csv')
v['C131']+=v['C136']
inputs={s:read(root/'issued'/(s+'.csv')) for s in ('timing','uvlo','main')}
key=lambda i:(i['suite'],int(i['line']),i['corner'])
focus=[('timing',i,k)for i,k in [(69,'fast'),(205,'hot'),(164,'hot'),(247,'hot'),(254,'fast'),(238,'hot'),(238,'fast')]]+[('uvlo',736,'hot'),('uvlo',450,'hot'),('main',3534,'hot'),('main',2798,'fast'),('main',2977,'hot')]
metrics='pre_min_V pre_max_V min_V max_V ripple_mV short_ns sw_min_ns sw_max_ns min_shunt_mA loaded_rms_A whole_peak_A cold_peak_V enables resets original pass reason'.split()
def run(pair):
 par,case=pair
 ron,ra,cb,rt,rb,coil,cap,ca=par
 s,i,k=case
 c,e=conditions(inputs[s][i-2],k)
 e.update(LEGS='2',LOAD_DELAY_NS='0')
 w=dict(v,R121=ron,R124=ra,C126=cb*1e-12,R122=rt,R123=rb,L121=coil*1e-6,C127=cap/2*1e-6,C128=cap/2*1e-6,C125=ca*1e-9)
 r=simulate('power/passives',w,c,env=e)
 return [*par,*case,*[r[a]for a in metrics]]
def search(f,pars,cases):
 with open('review/'+f+'.csv','w') as h,ThreadPoolExecutor(int(os.getenv('JOBS',10))) as pool:
  w=csv.writer(h,lineterminator='\n')
  w.writerow('ron ra cb rt rb L cap ca suite line corner'.split()+metrics)
  for i,r in enumerate(pool.map(run,itertools.product(pars,cases))):
   w.writerow(r)
   if i%12==0:h.flush()
if __name__=='__main__':
 pars=itertools.product([34000,37400,40200,44200,48700],[3300,4020,4990,5490,6190,7500],[100,180,330],[2550],[2400],[15],[200],[10])
 search('alternatives',pars,focus)
