"""Enumerate passive redesigns against issued stimuli, retaining original acceptance limits."""
import os,csv,sys,itertools,collections,math,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
os.chdir(root.parent)
os.environ['ISSUED_CASES']=str(root/'issued')
mode=sys.argv[1];opt=[tuple(map(int,s.split(','))) for s in sys.argv[2:]]
from regulated import conditions,bind,read
from model import simulate
base=bind('evidence/native.xml','evidence/BOM.csv')
src={s:read(root/'issued'/(s+'.csv')) for s in ('timing','uvlo','main')}
cases={(s,i,k):(row,row['bank_start']!='hard_connected') for s in src for i,row in enumerate(src[s],2) for k in ('hot','fast')}
def key(r):return r['suite'],int(r['line']),r['corner']
witnesses=list(dict.fromkeys(key(r) for f in ('full-challenge','holdout','search','full2','full-common') for r in read('reference/'+f+'.csv') if r['pass']=='False' and r['expected']=='True'))
special=[('timing',205,'hot'),('main',2977,'hot'),('uvlo',736,'hot'),('timing',239,'fast'),('timing',254,'fast'),('uvlo',1940,'fast'),('uvlo',2009,'hot'),('uvlo',2002,'fast'),('uvlo',737,'hot'),('main',3110,'fast'),('main',4109,'hot'),('main',2989,'hot'),('timing',231,'hot'),('timing',109,'hot')]
cols='ron ra cb rt rb n poly cap L'.split()
metrics='pass reason pre_min_V pre_max_V min_V max_V short_ns ripple_mV sw_min_ns sw_max_ns cycles current_limit_cutoffs cold_peak_V whole_peak_A loaded_rms_A enables resets min_shunt_mA max_shunt_mA original pre_starts loaded_starts unloaded_starts late_starts settled_max_Hz permissible_threshold_pair delayed_peak_ceiling_A winding_Isat_A winding_Irms_A regulated_ton_min_ns regulated_ton_max_ns regulated_off_slack_ns'.split()
def job(args):
 o,(s,i,k),dt,shift=args
 ron,ra,cb,rt,rb,n,poly,cap,L=o
 inp,expected=cases[s,i,k]
 c,e=conditions(inp,k)
 if mode.startswith("nominal"):c.update(poly_ESR=.057,loop_nH=30,poly_uF=220)
 if mode.startswith("minimum"):c.update(poly_ESR=.03237,loop_nH=15)
 if dt:c['dt_ns']=dt
 e['LOAD_DELAY_NS']=str(shift)
 # Identical parallel branches reduce R and ESL and add C. Retain issued per-leg spread.
 e['LEGS']=str(n)
 v=base.copy()
 assert o==(34800,43200,560,1330,15800,2,220,66,15)
 assert v['R137']==120 and round(v['C125']*1e12)==2200 and v['R121']==ron and v['R124']==ra and v['R122']==rt and v['R123']==rb and round(v['C126']*1e12)==cb
 assert v['C131']==v['C136'] and v['R131']==v['R136']==.033
 assert round(v['C131']*1e6)==poly and round((v['C127']+v['C128'])*1e6)==cap and round(v['L121']*1e6)==L
 v['C131']+=v['C136']
 r=simulate('power/passives',v,c,env=e)
 lo=min(r['pre_min_V'],r['min_V']);hi=max(r['pre_max_V'],r['max_V'])
 return [*o,s,i,k,c['dt_ns'],shift,expected,*[r[a] for a in metrics],(lo-4.9)*1e3,(5.1-hi)*1e3]
spec=special
if mode.startswith('full'):spec=list(cases)
if mode.startswith(('stress','nominal','minimum')):spec=list(dict.fromkeys(special+witnesses))
if mode.startswith('phase'):spec=special
if mode.startswith(("focus","nominal","minimum","stressB","phaseB","refineB")):
 rows=[r for r in read("results/fullA.csv") if r["expected"]=="True"]
 worst=list(dict.fromkeys(key(r) for m in ["lower_mV","upper_mV","short_ns","ripple_mV"] for r in sorted(rows,key=lambda r:float(r[m]))[:20]))
 if mode.startswith("focus"):spec=special+worst
 elif mode.startswith(("stressB","nominal","minimum")):spec=list(dict.fromkeys(spec+worst))
 else:spec=list(dict.fromkeys(spec+worst[:2]+worst[-20:]))
jobs=[(o,k,t,shift) for o in opt for k in spec for t in ([5,1.25,.625] if mode.startswith('refine') else [None]) for shift in (range(0,2001,125) if mode.startswith('phase') else [0])]
resume=int(os.getenv("RESUME",0))
if resume:
 old=read("results/"+mode+".csv");assert len(old)==resume and all(tuple(int(row[k]) for k in cols)==o and key(row)==r for row,(o,r,t,delay) in zip(old,jobs))
 jobs=jobs[resume:]
with open("results/"+mode+".csv","a" if resume else "w") as f,ThreadPoolExecutor(int(os.getenv('JOBS',14))) as pool:
 w=csv.writer(f,lineterminator='\n')
 if not resume:w.writerow(cols+'suite line corner step_ns shift_ns expected'.split()+metrics+['lower_mV','upper_mV'])
 for i,row in enumerate(pool.map(job,jobs)):
  w.writerow(row)
  if i%32==0:f.flush()

