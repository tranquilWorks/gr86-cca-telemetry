"""Reconstruct complete switching cycles from the settled CCM waveform for the ripple case."""
from pathlib import Path
import tempfile,subprocess,csv,os,sys
from concurrent.futures import ThreadPoolExecutor
if len(sys.argv)==1:sys.argv.append("cycles")
from regulated import conditions,bind,read
from model import simulate
root=Path(__file__).resolve().parent
os.chdir(root.parent)
os.environ['ISSUED_CASES']=str(root/'issued')
v=bind('evidence/native.xml','evidence/BOM.csv');v['C131']+=v['C136']
case=read(root/'issued/main.csv')[3532]
# Separate observer. Detect rising and falling edges from actual sampled SW.
s=(root/'edge.cpp').read_text()
target='int which=t>='
assert s.count(target)==1
s=s.replace('std::ofstream wave;', '''std::ofstream stream(std::getenv("CYCLES"));
    stream<<std::setprecision(15);
    long prev=0; bool sampling=false, high=false, cut=false;
    double first=0,down=0,low=0,peak=0,ilo=0,ihi=0;
    std::ofstream wave;''').replace(target,'''long region=(t>=.00585+shift && t<.006+shift)?1:(t>=.007+shift && t<.008+shift)?2:(t>=.00875+shift && t<.009+shift)?3:0;
        if(!region || region!=prev || il<=.010){sampling=false;high=sw>=6;}
        if(region && il>.010){
            if(!high && sw>=6){
               if(sampling && down>first)stream<<region<<","<<first*1e6<<","<<(t-first)*1e9<<","<<(down-first)*1e9<<","<<low<<","<<peak<<","<<(peak-low)*1e3<<","<<ilo<<","<<ihi<<","<<cut<<std::endl;
               first=t;low=peak=fb;ilo=ihi=il;sampling=true;high=true;cut=false;
            }
            if(high && sw<=3){down=t;high=false;}
            if(sampling){low=std::min(low,fb);peak=std::max(peak,fb);ilo=std::min(ilo,il);ihi=std::max(ihi,il);cut|=limit_latched;}
        }
        prev=region;
        '''+target)
def score(dt):
 c,e=conditions(case,'hot');c['dt_ns']=dt
 trace=tmp/(str(dt)+'.csv')
 e.update(CYCLES=str(trace),LOAD_DELAY_NS="1000",LEGS="2")
 r=simulate(str(tmp/'probe'),v,c,env=e)
 data=list(csv.reader(trace.open()));groups=[]
 for row in data:
  if not groups or groups[-1][-1][0]!=row[0] or abs(float(groups[-1][-1][1])+float(groups[-1][-1][2])*.001-float(row[1]))>1e-6:groups.append([])
  groups[-1].append(row)
 eligible=[q for group in groups if len(group)>=3 for q in group]
 m=min(eligible,key=lambda q:float(q[6]))
 assert abs(float(m[6])-r['ripple_mV'])<.0001,(dt,m[6],r['ripple_mV'])
 return [dt,r['pass'],r['cycles'],len(eligible),sum(float(q[6])<13 for q in eligible),*m],[[dt,*q]for q in eligible]
with tempfile.TemporaryDirectory() as td:
 tmp=Path(td);(tmp/'probe.cpp').write_text(s)
 subprocess.run(['g++','-O3','-std=c++17',str(tmp/'probe.cpp'),'-o',str(tmp/'probe')],check=True)
 with ThreadPoolExecutor(10) as pool:
  data=list(pool.map(score,(1.25,.8,.625,.5,.4,.35,.3125,.25,.15,.125,.1,.078125,.05,.0390625,.03125,.02)))
 keys='region rise_us period_ns on_ns fb_low_V fb_peak_V ripple_mV low_A peak_A limiter_latched'.split()
 for f,header,rows in [('cycle-minima','dt_ns pass solver_count observed_count below_13mV'.split()+keys,[r[0] for r in data]),('cycles',['dt_ns']+keys,[row for item in data for row in item[1]])]:
  with open('review/'+f+'.csv','w') as file:
   w=csv.writer(file,lineterminator='\n');w.writerow(header);w.writerows(rows)

