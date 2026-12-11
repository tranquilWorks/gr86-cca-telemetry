"""Sweep loop parasitics and turn-on resistance using the calibrated MOSFET charge curves."""
import argparse,itertools,re,shutil,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from charge_solver import rewrite
def build(deck,nH,low_ohms):
 # Move the external VIN and its input capacitors to the board side of the loop impedance.
 lines=[]
 for l in deck.splitlines():
  t=l.split();k=t[0] if t else ''
  if k.startswith(('Mupper','Dh','Bqhi','Fqhi','Cdshi')) or k in ('.save','wrdata'):
   pass
  elif not k.startswith(('.','*')):l=re.sub(r'\bvin\b','vboard',l)
  if k=='Rsh':l=l.replace(' ls ',' kelvin_source ')
  if k=='Rlim':l=l.replace(' ls ',' kelvin_source ')
  if k=='Rgl' and low_ohms:
   if not l.startswith('Rgl lo gl '):raise ValueError(l)
   l=l.replace('Rgl lo','Rgl gate_pad_lo')+f'\nRlo_rise lo gate_pad_lo {low_ohms}\nDlo_fast gate_pad_lo lo off_diode\n.model off_diode D(Is=5n N=1.08 Rs=.5 Cjo=12p)'
  if k=='.options':
   lines.extend([f'Lvin_loop vboard vdrain {nH*.65}n','Rdrain_trace vdrain vin .003',f'Llow_loop ls vsource {nH*.35}n','Rsource_trace vsource kelvin_source .002'])
  lines.append(l)
 return rewrite('\n'.join(lines)+'\n','native')
def run(a):
 def one(job):
  case,nH,resistance,step=job;band=f'{nH:g}nH-{resistance:g}ohm';src=a.out/'inputs'/band/case.name;src.mkdir(parents=True,exist_ok=True);s=build((case/'trial.cir').read_text(),nH,resistance);(src/'trial.cir').write_text(s);shutil.copyfile(case/'vendor.lib',src/'vendor.lib')
  dst=a.out/('solved-'+str(step)+'ns')/band/case.name
  subprocess.run([sys.executable,Path(__file__).with_name('gate_klu.py'),src,dst,a.library,a.modules,'--method','trap','--step',str(step)],check=True)
 jobs=itertools.product(sorted(a.source.glob('*/trial.cir')),a.nH,a.ohms,a.steps)
 with ThreadPoolExecutor(a.jobs) as ex:list(ex.map(one,((f.parent,l,r,dt) for f,l,r,dt in jobs)))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('source','out','library','modules'):p.add_argument(k,type=Path)
 p.add_argument('--steps',type=float,nargs='+',default=[1,.5]);p.add_argument('--nH',type=float,nargs='+',default=[.5,2,5]);p.add_argument('--ohms',type=float,nargs='+',default=[0,4.7]);p.add_argument('--jobs',type=int,default=4);run(p.parse_args())
