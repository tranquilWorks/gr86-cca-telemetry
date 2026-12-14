"""Load the H2 protection deck with the BASE-3 comparator and state-dependent logger power."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import subprocess, re, os, csv, gzip, shutil,tempfile
import numpy as np
p=Path(os.environ.get('FRONT_OUTPUT',Path(__file__).resolve().parent));p.mkdir(parents=True,exist_ok=True)
base=(Path(__file__).resolve().parent/'keycycle.cir').read_text()
ng=os.getenv('NGSPICE','ngspice')
def make(job):
 voltage,amp,path,ramp,mode=job; dt=ramp*.001
 bat=f'PWL(0 0 1m 0 2m 13.5 60m 13.5 {0.060+max(dt,2e-5):.7f} {voltage:.5f} 140m {voltage:.5f} 141m 13.5 200m 13.5)'
 ign='PWL(0 0 1m 0 2m 12 200m 12)' if mode!='key' else 'PWL(0 0 1m 0 2m 12 50m 12 51m 0 65m 0 66m 12 200m 12)'
 if mode=='rising':bat=f'PWL(0 0 1m 0 2m 13.5 49m 13.5 50m 6.4 60m 6.4 {0.060+max(dt,2e-5):.7f} {voltage:.5f} 140m {voltage:.5f} 141m 13.5 200m 13.5)'
 s=re.sub(r'^VBAT .*$',f'VBAT BAT breturn {bat}',base,flags=re.M);s=re.sub(r'^VIGN .*$',f'VIGN IG breturn {ign}',s,flags=re.M)
 s=s.replace('Rcable BAT cable_r {CABLE_R}',f'Rcable BAT cable_r {max(.0001,path*.7)}\nRreturn breturn 0 {max(.0001,path*.3)}')
 if os.getenv('COORD_UV'):
  s=s.replace('INPUT_UV 549k','INPUT_UV 536k').replace('INPUT_OV 24.3k','INPUT_OV 32.4k')
 s=s.replace('R110 BUCK_FEED VIN5 0.47','R110 BUCK_FEED VIN5 0.033')
 s=s.replace('Bload5 VIN5 0 I={0.40*clip(v(VIN5)/5,0,1)}',f'''* Native undervoltage comparator and RC networks.
R132 VIN5 RELEASE 10k
R125 RELEASE EN 10k
R126 EN 0 10k
C132 EN 0 4.7n
R133 VIN5 SENSE 178k
R134 SENSE 0 10k
R135 RELEASE SENSE 1.5Meg
C133 VIN5 0 100n
C134 SENSE 0 1n
Icmp VIN5 0 7u
Sreset RELEASE 0 0 SENSE cmp_sw
.model cmp_sw SW(Ron=20 Roff=1e10 Vt=-.40275 Vh=.00275)
Vlogger_one log_one 0 1
Senable log_one active EN 0 en_sw
.model en_sw SW(Ron=.01 Roff=1e10 Vt=1.45 Vh=.05)
Ridle active 0 10k
* Average load model. Capacitance and changing operation of the converter feed back into the entire H2 path.
* Soft-start/output discharge time and 80% conversion efficiency bracket the unmeasured logger.
Bsoft 0 rail I={{if(v(active)>.5,clip((5-v(rail))/.4,-2,.40),-clip(v(rail)/.4,0,{amp}))}}
Cout rail 0 300u
Rleak rail 0 1Meg
Vsense VIN5 load_in 0
Bload load_in 0 I={{if(v(active)>.5, (clip(v(rail),0,5)*{amp} + max(0,5-v(rail))*.14)/(max(5,v(load_in))*.80)+.002, .000015)}}
''')
 s=s.replace('R132 VIN5 RELEASE 10k','R132 VIN5 RELEASE '+os.getenv('FRONT_R132','10k')).replace('R133 VIN5 SENSE 178k','R133 VIN5 SENSE '+os.getenv('FRONT_R133','178k'))
 s=s.replace('R135 RELEASE SENSE 1.5Meg','R135 RELEASE SENSE 1.5Meg\nC135 RELEASE SENSE '+os.getenv('FRONT_C135','0.001p'))
 s=s.replace('C103 PROTECTED_12V 0 {2.2u*CAP_SCALE}', 'C103 PROTECTED_12V 0 {'+os.getenv('FRONT_C103','2.2u')+'*CAP_SCALE}')
 s=s.replace('C134 SENSE 0 1n','C134 SENSE 0 '+os.getenv('FRONT_C134','1n'))
 s=s.replace('32.4k',os.getenv('FRONT_R103','32.4k')).replace('1.5Meg',os.getenv('FRONT_R135','1.5Meg'))
 for ref in ('C121','C122','C129'):
  s=s.replace(ref+' VIN5 0 {2.2u*CAP_SCALE}',ref+' VIN5 0 {'+os.getenv('FRONT_'+ref,'2.2u')+'*CAP_SCALE}')
 s=s[:s.index('.tran ')]+'''.tran 5u 200m 0 5u
.control
run
set wr_singlescale
set wr_vecnames
wrdata trace.dat v(bat,breturn) v(raw_12v) v(protected_12v) v(buck_feed) v(vin5) v(en) v(active) v(rail) i(vsense)
quit
.endc
.end
'''
 if os.getenv('FRONT_FF'):
  s=s.replace('Icmp VIN5 0 7u','C136 VIN5 SENSE '+os.environ['FRONT_FF']+'\nIcmp VIN5 0 7u')
 if os.getenv('FRONT_R109'):
  s=s.replace('R109 PROTECTED_12V BUCK_FEED 0.005','R109 PROTECTED_12V BUCK_FEED '+os.environ['FRONT_R109'])
 if os.getenv('INPUT_CAP_SCALE'):
  s=s.replace('CAP_SCALE=0.5','CAP_SCALE='+os.environ['INPUT_CAP_SCALE'])
 return s
def one(job):
 target,amp,path,ramp,mode=job;s=make(job)
 with tempfile.TemporaryDirectory() as td:
  d=Path(td);(d/'input.cir').write_text(s)
  run=subprocess.run([ng,'-b','input.cir'],cwd=d,capture_output=True,text=True,timeout=65)
  if not (d/'trace.dat').exists():raise ValueError(run.stdout[-500:]+run.stderr[-500:])
  a=np.loadtxt(d/'trace.dat',skiprows=1);t=a[:,0];assert t[-1]>=.199999
  hold=(t>=.110)&(t<.140);rest=(t>=.180)&(t<=.200)
  enabled=a[:,7]>.5
  def edges(mask):return int(np.count_nonzero(np.diff(enabled[mask].astype(int))))
  steady=bool(np.all(enabled[hold]) or not np.any(enabled[hold]))
  recover=bool(np.all(enabled[rest]) and np.min(a[rest,8])>4.90)
  if target in (8.1,8.4,7.84) and amp==.99 and path==.25 and ramp==1 or mode=='key':
   tag=f'{mode}_{target}_{amp}_{path}_{ramp}'
   with gzip.open(p/(tag+'.dat.gz'),'wb') as f:f.write((d/'trace.dat').read_bytes())
   (p/(tag+'.cir')).write_text(s)
  return dict(direction=mode,battery_floor_V=target,load_A=amp,harness_and_return_ohm=path,ramp_ms=ramp,transitions_in_hold=edges(hold),transitions_dip_and_hold=edges((t>=.060)&(t<.140)),stable_hold=steady,recovered=recover,hold_on=bool(enabled[hold][-1]),hold_VIN_min=float(a[hold,5].min()),hold_VIN_max=float(a[hold,5].max()),hold_current_min_A=float(a[hold,9].min()),hold_current_max_A=float(a[hold,9].max()),pass_case=steady and recover and (mode=='key' or edges((t>=.060)&(t<.140))<=1))
if __name__=='__main__':
 jobs=[(v,a,h,1,dr) for v,a,h,dr in product([6.5,7.50,7.74,7.84,8.,8.10,8.2,8.3,8.4,8.5,8.6,8.7,9.0],[.85,.99],[.025,.25],['falling','rising'])]+[(13.5,.99,.25,1,'key')]
 if os.getenv('FRONT_SMOKE'):
  jobs=[(v,.99,.25,1,dr) for v in [6.5,7.74,7.84,8.1,8.2,8.3,8.4,8.5,8.6,8.7,9.] for dr in ['falling','rising']]
 with ThreadPoolExecutor(4) as ex,(p/'front-cases.csv').open('w') as f:
  for i,row in enumerate(ex.map(one,jobs)):
   if not i:out=csv.DictWriter(f,row);out.writeheader()
   out.writerow(row);f.flush()
