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
 file=Path('results/fullE6.csv')
 if rows is None:rows=read(file)
 cases={(s,i,k):(r['bank_start']!='hard_connected',float(r['dt_ns'])) for s in ['main','timing','uvlo']for i,r in enumerate(read('power/issued/'+s+'.csv'),2) for k in ('hot','fast')}
 require(len(cases)==len(rows)==13664 and set(cases)==set(map(key,rows)),'missing or duplicate test')
 from model import bind
 v=bind('evidence/native.xml','evidence/BOM.csv')
 require(v['R137']==120 and round(v['C125']*1e12)==2200,'bias and ripple network')
 low=10;high=0;ripple=1e5;period=1e5
 errors=Counter();empty=set();negative=0;required=0
 for r in rows:
  case=key(r)
  require(r['expected']==str(cases[case][0]),'changed stimulus')
  require([int(r[n])for n in 'ron ra cb rt rb n poly cap L'.split()]==[34800,43200,560,1330,15800,2,220,66,15],'wrong fitted model')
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
  require(r['original']==r['permissible_threshold_pair']=='True','primary conditions')
  require(min(t(k+'_starts') for k in ['pre','loaded','unloaded'])>=2 and t('settled_max_Hz')<=1e6,'cycle coverage')
  require(0<t('whole_peak_A')<=t('delayed_peak_ceiling_A') and t('whole_peak_A')<v['Isat_A'] and 0<t('loaded_rms_A')<v['Irms_A'],'current')
  require(.13<=t('min_shunt_mA')<=t('max_shunt_mA')<=30 and t('cold_peak_V')<=5.1 and t('enables')==1 and t('resets')==0,'startup or shunt')
  require(50<t('regulated_ton_min_ns')<=t('regulated_ton_max_ns')<=10000 and t('regulated_off_slack_ns')>=-1e-4,'timing')
  if r['pass']=='False':
   if not flags:empty.add(case)
   errors[' + '.join(flags) or 'inadequate pre-load sampling']+=1
  low=min(low,lo);high=max(high,hi);ripple=min(ripple,t('ripple_mV'));period=min(period,t('short_ns'))
 require(not empty,'unexplained failed cases')
 require(required==13632 and negative==32,'coverage')
 mat=read('review/shift-low.csv')
 require(len(mat)==len({tuple(r[k] for k in list(r)[:7]) for r in mat})==944,'timing coverage')
 extended=read('review/extended.csv')
 refined=read('review/refined.csv')
 for extra,n in [(extended,1100),(refined,88)]:
  require(len(extra)==len({tuple(r[k]for k in list(r)[:7])for r in extra})==n,'additional timing coverage')
 for r in mat+extended+refined:
  require(r['passed']=='True' and 4.9<=float(r['guarded_low_V'])<=float(r['guarded_high_V'])<=5.1 and float(r['ripple_mV'])>=13 and float(r['shortest_ns'])-2*(float(r['dt_ns'])+.5)>=1000 and int(r['cycles'])>=3,'timing envelope')
 asym=read('results/asymmetric.csv')
 require(len(asym)==448 and all(r['pass']=='True' and 4.9<=float(r['low_V'])<=float(r['high_V'])<=5.1 and .13<=float(r['min_shunt_mA'])<=float(r['max_shunt_mA'])<=30 for r in asym),'reservoir mismatch')
 failed=sum(errors.values())
 return dict(phase_checks=len(mat)+len(extended)+len(refined),all_phase_guarded_max_V=max(float(r["guarded_high_V"])for r in mat+extended+refined),all_phase_guarded_min_V=min(float(r["guarded_low_V"])for r in mat+extended+refined),split_branch_checks=len(asym),status='FAIL' if failed else 'PASS',required=required,passed=required-failed,failed=failed,rejected_controls=negative,breakdown=dict(errors),guarded_low_V=round(low-.0005,9),guarded_high_V=round(high+.0005,9),minimum_ripple_mV=ripple,minimum_period_ns=round(period,5),solver_sha256=hashlib.sha256(Path('power/passives.cpp').read_bytes()).hexdigest(),table_sha256=hashlib.sha256(file.read_bytes()).hexdigest())
if __name__=='__main__':
 s=score()
 print(json.dumps(s,indent=2))
 sys.exit(2 if s['failed'] else 0)
