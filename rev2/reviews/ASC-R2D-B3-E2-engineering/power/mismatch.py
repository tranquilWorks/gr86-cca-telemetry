from pathlib import Path
import subprocess
p=Path('passives.cpp').read_text()
p=p.replace('double extra_voltage = 0;', '''double extra_voltage = 0;
    double i2=0,v2=0;
    const double c2=std::stod(std::getenv("C2"))*1e-6,r2=std::stod(std::getenv("R2"));
    const double a2=-std::expm1(-dt*r2/(std::stod(std::getenv("L2"))*1e-9));''').replace('extra_voltage+=dt*extra_current/extra_cap;', '''extra_voltage+=dt*extra_current/extra_cap;
            if(c2>0){
               i2+=a2*((out-v2)/r2-i2);
               v2+=dt*i2/c2;
               extra_current+=i2;
            }''')
Path('split.cpp').write_text(p)
subprocess.run('g++ -O3 -std=c++17 split.cpp -o split'.split(),check=True)
s=Path('design.py').read_text().replace("e['LEGS']=str(n)", """e.update(LEGS='1',C2=str((424-float(c['poly_uF']))/2.2),R2=str(.16-float(c['poly_ESR'])),L2=str(115-float(c['loop_nH'])))
 if mode=='length':e.update(C2=str(float(c['poly_uF'])/2.2),R2=c['poly_ESR'],L2='30')
 if mode=='open':e['C2']='0'""").replace("v['C131']+=v['C136']","assert v['C131']==v['C136']").replace("simulate('power/passives'","simulate('power/split'").replace("if mode.startswith(('stress','nominal','minimum')):","if mode in ('length','open','opposite'):").replace('if mode.startswith(("focus"','if mode.startswith(("length","open","opposite","focus"').replace('elif mode.startswith(("stressB","nominal","minimum"))','elif mode in ("length","open","opposite")')
Path('split.py').write_text(s)
