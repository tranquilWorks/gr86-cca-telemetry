"""Solver cross-check of the line-238 unload and the other edge witnesses."""
import os,sys,subprocess,csv,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
os.chdir(root.parent)
sys.argv.append('envelopes')
os.environ['ISSUED_CASES']=str(root/'issued')
from regulated import conditions,bind,read
from model import simulate
v=bind('evidence/native.xml','evidence/BOM.csv')
v['C131']+=v['C136']
src=(root/'edge.cpp').read_text()
# Exponential half-step for the stiff shunt and reservoir. Switching events and
# the enable filter are held on the original grid. Evaluate slopes at midpoint.
alt=src[:src.index('        double current=(drive-vin)')]+"""
        double h=.5*dt;
        const double dv=((drive-vin)/rsource-(on ? il : 0)-((vin-release)/up+(vin-sense)/hi+iqsup))/(cin+input_extra);
        const double vi=vin+h*dv;
        const double li=std::max(0.,il+h*(sw-out-dcr*il)/coil);
        const double sm=on ? vi-switch_r*li : (li>0 ? -std::min(diode,li*ls_r) : out);
        const double gm=gps+h*(out-gps)/(.10*gps_cap);
        const double am=aux+h*(out-aux)/(.10*excitation);
        const double vu=extra_voltage+h*reservoir_i/extra_cap;
        const double irm=reservoir_i+half_rl*((out-extra_voltage)/extra_esr-reservoir_i);
        const double ig=bank && t>=.0058 ? (out-bulk)/bank : 0;
        const double bm=bulk+h*ig/bank_cap;
        if(knee_time<0 && shunt_v>=vz)knee_time=t;
        const double dz=(out-fb)/rt+out/rz;
        const bool regulating=knee_time>=0 && t>=knee_time+turn_delay && shunt_v>=vz && dz-open_g*vz>=knee_current;
        const double g=regulating?closed_g:open_g;
        const double knee=regulating?vz/rd:0.;
        const double zm=shunt_v+((dz+knee)/g-shunt_v)*(regulating?half_closed:half_open);
        const double upper=(out-fb-shunt_v)/rt;
        const double om=out+h*(il-load-(out-gps)/.10-ig-(out-aux)/.10-reservoir_i-(out-shunt_v)/rz+(fb-out)/rb-upper)/cout;
        const double iq=(fb-out)/rb-upper;
        const double va=vca+h*((sw-out-vca)/ra-iq)/ca;
        const double vb=vcb+h*iq/cb;
        const double fm=om+va-vb;
        const double um=(om-fm-zm)/rt;
        const double qm=(fm-om)/rb-um;
        shunt_v+=(((om-fm)/rt+om/rz+knee)/g-shunt_v)*(regulating?closed_fraction:open_fraction);
        const double iz=regulating?(shunt_v-vz)/rd:0;
        if(t>=(.006+shift)){min_iz=std::min(min_iz,iz);max_iz=std::max(max_iz,iz);}
        vin+=dt*((drive-vi)/rsource-(on?li:0)-((vi-release)/up+(vi-sense)/hi+iqsup))/(cin+input_extra);
        gps+=dt*(om-gm)/(.10*gps_cap);
        aux+=dt*(om-am)/(.10*excitation);
        const double im=bank && t>=.0058 ? (om-bm)/bank : 0;
        if(bank && t>=.0058)bulk+=dt*im/bank_cap;else bulk=out;
        reservoir_i+=rl_fraction*((om-vu)/extra_esr-reservoir_i);
        extra_voltage+=dt*irm/extra_cap;
        const double lm=mode==1 && t>=.0058 ? target : om*target/5.;
        out+=dt*(li-lm-(om-gm)/.10-im-(om-am)/.10-irm-(om-zm)/rz+qm)/cout;
        if(t<(.006+shift))start_peak=std::max(start_peak,out);
        il=(!on && li==0)?0:std::max(0.,il+dt*(sm-om-dcr*li)/coil);
        all_peak_current=std::max(all_peak_current,il);
        vca+=dt*((sm-om-va)/ra-qm)/ca;
        vcb+=dt*qm/cb;
"""+src[src.index('        if (!std::isfinite(out)'):]
t='    for (long tick=0;'
assert alt.count(t)==1
alt=alt.replace(t,"""    if(sag || discharged || feed_resistance || excitation<=0 || extra_cap<=0)return 5;
    double half_rl=-std::expm1(-.5*dt*extra_esr/reservoir_l);
    double half_closed=-std::expm1(-.5*dt*closed_g/cz),half_open=-std::expm1(-.5*dt*open_g/cz);
"""+t)
cases={s:read(root/'issued'/(s+'.csv')) for s in ['main','timing','uvlo']}
witnesses=[('timing', 238, 'fast'), ('timing', 238, 'hot'), ('uvlo', 736, 'hot'), ('uvlo', 2004, 'fast'), ('main', 2798, 'fast'), ('main', 3534, 'hot'), ('timing', 133, 'hot'), ('main', 2977, 'hot')]
witnesses+= [('timing',255,'hot'),('uvlo',197,'hot'),('main',4121,'hot'),('main',2572,'fast')]
witnesses=list(dict.fromkeys(witnesses))
jobs=[]
for dt in (1.25,.3125,.15625,.078125):
 for s,i,k in witnesses:
  for r in ([.08,.12] if i==238 else [float(cases[s][i-2]['poly_ESR'])]):
   for p in range(0,2001,125 if i==238 else 500):
    for version in ('base','midpoint'):
     jobs.append((version,s,i,k,r,dt,p))
extended='--extended' in sys.argv
if extended:
 rows=[q for q in read('results/fullE6.csv') if q['expected']=='True']
 assert len(rows)==13632
 jobs=[]
 weak=list(dict.fromkeys([('timing',238,'fast'),('timing',238,'hot')]+[(q['suite'],int(q['line']),q['corner'])for metric in ('lower_mV','upper_mV','short_ns','ripple_mV') for q in sorted(rows,key=lambda r:float(r[metric]))[:4]]))
 for s,i,k in weak:
  for r in ([.04,.08,.12] if i==238 else [float(cases[s][i-2]['poly_ESR'])]):
   for p in range(0,6001,250):
    for version in ('base','midpoint'):jobs.append((version,s,i,k,r,.625,p))
refine='--refine' in sys.argv
if refine:
 jobs=[(solver,s,i,k,.12,step,ph) for s,i,k,stride in [('timing',238,'fast',125),('uvlo',197,'hot',500)] for ph in range(0,2001,stride) for solver in ('base','midpoint') for step in (.0390625,.01953125)]
def run(j):
 version,s,i,k,r,dt,p=j
 c,e=conditions(cases[s][i-2],k)
 c.update(dt_ns=dt,poly_ESR=r)
 e.update(LEGS='2',LOAD_DELAY_NS=str(p))
 rec=simulate(str(tmp/version),v,c,env=e)
 low=min(rec['pre_min_V'],rec['min_V'])-.0005
 high=max(rec['pre_max_V'],rec['max_V'])+.0005
 return [*j,low,high,rec['ripple_mV'],rec['short_ns'],rec['cycles'],rec['pass'],rec['reason']]
with tempfile.TemporaryDirectory() as name:
 tmp=Path(name)
 for version,code in [('base',src),('midpoint',alt)]:
  (tmp/'solver.cpp').write_text(code)
  subprocess.run(['g++','-O3','-std=c++17',str(tmp/'solver.cpp'),'-o',str(tmp/version)],check=True)
 with open('review/refined.csv' if refine else 'review/extended.csv' if extended else 'review/shift-low.csv','w') as f,ThreadPoolExecutor(int(os.getenv('JOBS',13))) as pool:
  w=csv.writer(f,lineterminator='\n')
  w.writerow('integrator suite line corner ohms_per_leg dt_ns shift_ns guarded_low_V guarded_high_V ripple_mV shortest_ns cycles passed reason'.split())
  for i,row in enumerate(pool.map(run,jobs)):
   w.writerow(row)
   if i%10==0:f.flush()
