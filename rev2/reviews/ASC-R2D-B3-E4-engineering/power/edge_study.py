"""Use the same electrical solver, anchoring all score windows to actual load edges."""
from pathlib import Path
import subprocess
p=Path('passives.cpp').read_text()
# Only the sampling windows move. Keep independent physical loads on the issued schedule.
p=p.replace('const double stop_time=', 'const double shift=std::stod(std::getenv("LOAD_DELAY_NS"))*1e-9;\n    const double stop_time=shift+').replace('shift+sag?.042:(bank_model>=2?.130:.009);','(sag?.042:(bank_model>=2?.130:.009))+shift;')
p=p.replace('        const double shift=std::stod(std::getenv("LOAD_DELAY_NS"))*1e-9;','')
for token in ('.00585','.006','.007','.00875','.008','.009','.129','.130'):
 for op in ('>=','<'):
  for tail in (' ',')','?'):
   p=p.replace('t'+op+token+tail,'t'+op+'('+token+'+shift)'+tail)
Path('edge.cpp').write_text(p)
subprocess.run('g++ -std=c++17 -O3 edge.cpp -o edge'.split(),check=True)
s=Path('design.py').read_text().split('spec=special')[0].replace("simulate('power/passives'","simulate('power/edge'").replace('if dt:c','if s=="timing" and i==238:c["poly_ESR"]=.08 if "80" in mode else .12\n if dt:c')
exec(s)
spec=[('timing',238,k) for k in ['fast','hot']]
if "120" in mode:spec+=[('uvlo',736,'hot'),('uvlo',2004,'fast'),('main',2798,'fast'),('main',3534,'hot'),('timing',133,'hot'),('main',2977,'hot')]
o=(34000,5490,180,2550,2400,2,100,200,15)
jobs=[(o,k,dt,shift) for k in spec for dt in (2.5,1.25,.625,.3125) for shift in range(0,2001,250)]
if mode.startswith("tight"):jobs=[(o,k,t,p) for k in spec for t in (.15625,.078125) for p in range(0,2001,250)]
if mode=="resolve":jobs=[(o,("main",3534,"hot"),t,p) for t in (.625,.3125,.15625,.078125,.0390625) for p in (990,997.5,999,999.5,1000,1000.5,1001,1002.5,1010)]
if mode=="convergence":jobs=[(o,("main",3534,"hot"),t,p) for t in (1.,.8,.7,.65,.63,.626,.6251,.625,.6249,.624,.62,.6,.55,.5,.45,.4,.35,.3,.25,.2,.175,.15,.125,.1,.09,.08,.075,.07,.065,.0625,.05,.045,.04,.035,.03125) for p in (0,1000,1500)]
with open('review/'+mode+'.csv','w') as f,ThreadPoolExecutor(12) as pool:
 w=csv.writer(f,lineterminator='\n')
 w.writerow(cols+'suite line corner step_ns shift_ns expected'.split()+metrics+['lower_mV','upper_mV'])
 for i,r in enumerate(pool.map(job,jobs)):
  w.writerow(r)
  if i%8==0:f.flush()
