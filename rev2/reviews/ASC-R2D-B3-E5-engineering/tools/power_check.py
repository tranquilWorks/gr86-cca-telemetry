"""Re-score the corrected results. A failed power contract always blocks release."""
import sys,csv,json,hashlib
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'power'))
from limits import checks
def read(path):
 with open(path) as f:return list(csv.DictReader(f))
def key(r):return (r['suite'],int(r['line']),r['corner'])
def require(ok,why):
 if not ok:raise ValueError(why)
def score(rows=None):
 file=Path('results/fullCorrected.csv')
 if rows is None:rows=read(file)
 cases={(s,i,k):(r['bank_start']!='hard_connected',float(r['dt_ns'])) for s in ['main','timing','uvlo']for i,r in enumerate(read('power/issued/'+s+'.csv'),2) for k in ('hot','fast')}
 require(len(cases)==len(rows)==13664 and set(cases)==set(map(key,rows)),'missing or duplicate test')
 pre=read('review/unclassified.csv')
 require(all(float(r['pre_starts'])<2 for r in pre),'pre-load evidence')
 low=10;high=0;ripple=1e5;period=1e5
 errors=Counter();empty=set();negative=0;required=0
 for r in rows:
  case=key(r)
  require(r['expected']==str(cases[case][0]),'changed stimulus')
  require([int(r[n])for n in 'ron ra cb rt rb n poly cap L'.split()]==[34000,5490,180,2550,2400,2,100,200,15],'wrong fitted model')
  require(float(r['shift_ns'])==0 and float(r['step_ns'])==cases[case][1],'unexpected schedule')
  if not cases[case][0]:
   require(r['pass']=='False','negative control accepted')
   negative+=1
   continue
  required+=1
  t=lambda k:float(r[k])
  lo=min(t('pre_min_V'),t('min_V'));hi=max(t('pre_max_V'),t('max_V'))
  flags=checks(lo,hi,t('short_ns'),t('sw_min_ns'),t('sw_max_ns'),t('ripple_mV'),t('step_ns'),.5,.5,.5,int(t('cycles')))
  if ' '.join(flags)!=r['reason']:raise ValueError(' '.join(flags) or 'changed verdict')
  require(r['pass'] in ('True','False') and not (flags and r['pass']=='True'),'false pass')
  if r['pass']=='False':
   if not flags:empty.add(case)
   errors[' + '.join(flags) or 'inadequate pre-load sampling']+=1
  low=min(low,lo);high=max(high,hi);ripple=min(ripple,t('ripple_mV'));period=min(period,t('short_ns'))
 require(empty==set(map(key,pre)) and len(empty)==len(pre),'unexplained failed cases')
 failed=sum(errors.values())
 return dict(status='FAIL' if failed else 'PASS',required=required,passed=required-failed,failed=failed,rejected_controls=negative,breakdown=dict(errors),guarded_low_V=round(low-.0005,9),guarded_high_V=round(high+.0005,9),minimum_ripple_mV=ripple,minimum_period_ns=round(period,5),solver_sha256=hashlib.sha256(Path('power/passives.cpp').read_bytes()).hexdigest(),table_sha256=hashlib.sha256(file.read_bytes()).hexdigest())
if __name__=='__main__':
 s=score()
 print(json.dumps(s,indent=2))
 sys.exit(2 if s['failed'] else 0)
