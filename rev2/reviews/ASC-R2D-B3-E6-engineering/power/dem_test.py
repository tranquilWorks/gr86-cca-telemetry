"""Isolate the discontinuous-mode update on a single previously passing case."""
import csv,sys,os,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root.parent)
sys.argv.append('study')
os.environ['ISSUED_CASES']=str(root/'issued')
from regulated import bind,conditions,read
from model import simulate
v=bind('evidence/native.xml','evidence/BOM.csv')
v['C131']+=v['C136']
old=(root/'edge.cpp').read_text().replace('il=(!on && il==0)?0:std::max','il=std::max')
saved=old.replace('out+=dt','double saved=out;out+=dt').replace('dt*(sw-out-dcr','dt*(sw-saved-dcr')
rows=[]
with tempfile.TemporaryDirectory() as tmp:
 for name,code in [('legacy',old),('zero clamp',(root/'edge.cpp').read_text()),('synchronous slope',saved)]:
  exe=tmp+'/edge'
  Path(exe+'.cpp').write_text(code)
  subprocess.run(['g++','-O3','-std=c++17',exe+'.cpp','-o',exe],check=True)
  c,e=conditions(read(root/'issued/main.csv')[3532],'hot')
  c.update(dt_ns=.3125,poly_ESR=.04)
  e.update(LEGS='2',LOAD_DELAY_NS='0')
  r=simulate(exe,v,c,env=e)
  rows.append([name,3534,'hot',.3125,.04,r['ripple_mV'],r['short_ns'],r['whole_peak_A']])
assert rows[1][5]>13 and abs(rows[1][5]-rows[2][5])<1e-5,rows
with open('review/dem.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('implementation main_line corner dt_ns per_leg_ESR_ohm ripple_mV shortest_ns peak_A'.split())
 w.writerows(rows)
