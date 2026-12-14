"""Resolve C131 and C136 independently at the weakest design cases."""
import sys,os,csv,itertools,subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root.parent)
sys.argv.append('mismatch')
os.environ['ISSUED_CASES']=str(root/'issued')
from regulated import bind,read,conditions
from model import simulate
v=bind('evidence/native.xml','evidence/BOM.csv')
assert v['C131']==v['C136'] and round(v['C136']*1e6)==220
actual=read('results/fullE6.csv')
assert len(actual)==13664
cases=[r for r in actual if r['expected']=='True']
def key(r):return r['suite'],int(r['line']),r['corner']
spec=list(dict.fromkeys([('timing',238,'fast'),('timing',238,'hot'),('timing',205,'hot'),('main',3534,'hot')]+[key(q)for k in ('lower_mV','upper_mV','short_ns','ripple_mV','min_shunt_mA') for q in sorted(cases,key=lambda r:float(r[k]))[:6]]))
inputs={s:read(root/'issued'/(s+'.csv'))for s in ('timing','main','uvlo')}
s=(root/'passives.cpp').read_text()
i=s.index('    double extra_voltage')
s=s[:i]+'''
    const double r2=std::stod(std::getenv("R2"));
    const double c2=std::stod(std::getenv("C2"))*1e-6;
    const double l2=std::stod(std::getenv("L2"))*1e-9;
    const double f2=-std::expm1(-dt*r2/l2);
    double v2=0,i2=0;
'''+s[i:]
s=s.replace('extra_voltage+=dt*extra_current/extra_cap;', '''extra_voltage+=dt*extra_current/extra_cap;
            i2+=f2*((out-v2)/r2-i2);
            v2+=dt*i2/c2;
            extra_current+=i2;''')
# Rz includes 1% and 100 ppm/K over 125 K. Exchange the two branches as a symmetry check.
legs=[(.04,160,15),(.12,264,100),(.04,264,100),(.12,160,15),(.071,220,30),(.075,220,40)]
pairs=[(0,1),(1,0),(2,3),(3,2),(4,5),(0,0),(3,3),(1,1)]
def run(job):
 (suite,line,corner),scale,(a,b)=job
 x,y=legs[a],legs[b]
 c,e=conditions(inputs[suite][line-2],corner)
 c.update(poly_ESR=x[0],poly_uF=x[1],loop_nH=x[2],dt_ns=1.25)
 e.update(LEGS='1',R2=str(y[0]),C2=str(y[1]),L2=str(y[2]),LOAD_DELAY_NS='0')
 z=dict(v,R137=v['R137']*scale)
 q=simulate(exe,z,c,env=e)
 return [suite,line,corner,*x,*y,z['R137'],min(q['pre_min_V'],q['min_V'])-.0005,max(q['pre_max_V'],q['max_V'])+.0005,*[q[k]for k in fields]]
fields='cold_peak_V min_shunt_mA max_shunt_mA ripple_mV short_ns sw_min_ns sw_max_ns pass reason'.split()
with tempfile.TemporaryDirectory() as t:
 exe=t+'/asym'
 Path(exe+'.cpp').write_text(s)
 subprocess.run(['g++','-O3','-std=c++17',exe+'.cpp','-o',exe],check=True)
 with open('results/asymmetric.csv','w') as f,ThreadPoolExecutor(10) as pool:
  w=csv.writer(f,lineterminator='\n')
  w.writerow('suite line corner ESR1 uF1 nH1 ESR2 uF2 nH2 R137 low_V high_V'.split()+fields)
  w.writerows(pool.map(run,itertools.product(spec,[.9775,1.0225],pairs)))
