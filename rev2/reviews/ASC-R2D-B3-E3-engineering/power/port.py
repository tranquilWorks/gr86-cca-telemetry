"""Distributed RC sensitivity only. Assumed PI gains, no vendor control law."""
import os,csv,math,subprocess,itertools,tempfile,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
b={r['to']:float(r['total_mohm'])*.001 for r in csv.DictReader(open('review/branch-E3.csv'))}
def run(q):
 fraction,efuse,freq,zeta,bulk,rb,step,sign=q
 v=.8*(1+5350/1014.3)+sign*.025
 before,after=(0,.075) if sign<0 else (.075,0)
 w=2*math.pi*freq
 cap=76e-6*fraction
 rf=efuse+b['U501.1'];rs=.020+b['R507.1']
 u=v-before*rf;o=u-before*rs
 deck=f"""B3-E3 sensor supply RC approximation
Vset set 0 {v}
Gint 0 state set reg {w*w*cap}
Cint state 0 1 IC={before}
Bcmd cmd 0 V=v(state)+{2*zeta*w*cap}*(v(set)-v(reg))
Rdrive cmd sense 1
Cdrive sense 0 {1/(5*w)} IC={before}
Bdrive 0 reg I=v(sense)
Creg reg 0 {10e-6*fraction} IC={v}
Rfeed reg ef {rf}
Cef ef 0 {66.01e-6*fraction} IC={u}
Rs ef rail {rs}
Crail rail 0 {22e-6*fraction} IC={o}
Rbulk rail bank {rb+b['C507.1']}
Cbulk bank 0 {220e-6*bulk} IC={o}
Rport rail port {b['J704.1']}
Iload port 0 PWL(0 {before} 5u {before} 6u {after})
"""
 for i in range(4,7):
  deck+=f"R{i} reg c{i} {b['C140'+str(i)+'.1']}\nC{i} c{i} 0 {22e-6*fraction} IC={v}\n"
 deck+=f""".tran {step}u 1m 0 {step}u uic
.meas tran lo min V(port) from=4u to=1m
.meas tran hi max V(port) from=4u to=1m
.end
"""
 with tempfile.TemporaryDirectory() as d:
  Path(d,'case.cir').write_text(deck)
  a=subprocess.run([os.environ['NGSPICE'],'-b','case.cir'],cwd=d,check=True,capture_output=True,text=True)
  m={k:float(v) for k,v in re.findall(r'^(lo|hi)\s*=\s*([-0-9.eE+]+)',a.stdout,re.M)}
  return [*q,m['lo'],m['hi'],m['lo']>=4.9 and m['hi']<=5.1]
if __name__=='__main__':
 with ThreadPoolExecutor(10) as pool,open("review/port.csv","w") as h:
  w=csv.writer(h,lineterminator="\n");w.writerow("ceramic_factor efuse_ohm assumed_Hz damping polymer_factor added_ESR_ohm step_us signed_25mV lo_V hi_V in_window".split())
  w.writerows(pool.map(run,itertools.product((.35,1),(.001,.25),(2500,10000,40000),(.5,1),(.8,1.2),(.02,.08),(.15,.075),(-1,1))))

