"""Replay the existing gate-charge fixture with selective filtering at the external low-side gate."""
import argparse
import itertools
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from charge_solver import rewrite

def build(circuit,rise,capacitance):
    old='Rgl lo gl '
    if circuit.count(old)!=1:raise ValueError('low-side package gate resistance absent')
    circuit=circuit.replace(old,'Rgl pkg_gate gl ')
    add=[f'Rgate_rise lo pkg_gate {rise:g}',
         'Dgate_fall pkg_gate lo gate_diode',
         '.model gate_diode D(Is=5n N=1.08 Rs=.5 Cjo=12p)']
    if capacitance:add.append(f'Cgate_bus pkg_gate ls {capacitance:g}p')
    original,suffix=circuit.split('.options',1)
    return original+'\n'.join(add)+'\n.options'+suffix

def run(a):
    def one(item):
        case,(ohm,pf),step=item;group=f'{ohm:g}ohm-{pf:g}pF';src=a.out/'input'/group/case.name
        src.mkdir(parents=True,exist_ok=True)
        circ=rewrite(build((case/'trial.cir').read_text(),ohm,pf),'native')
        (src/'trial.cir').write_text(circ)
        shutil.copyfile(case/'vendor.lib',src/'vendor.lib')
        target=a.out/f'solved-{step:g}ns'/group/case.name
        subprocess.run([sys.executable,Path(__file__).with_name('gate_klu.py'),src,target,a.library,a.modules,
                        '--step',str(step),'--method','trap'],check=True)
    profiles=[tuple(map(float,profile.split(','))) for profile in a.profiles]
    if any(len(item)!=2 or item[0]<=0 or item[1]<0 for item in profiles):raise ValueError('invalid resistance or capacitance')
    jobs=itertools.product(sorted(a.source.glob('*/trial.cir')),profiles,a.steps)
    with ThreadPoolExecutor(a.jobs) as pool:list(pool.map(one,((f.parent,z,t) for f,z,t in jobs)))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('source','out','library','modules'):p.add_argument(n,type=Path)
    p.add_argument('--profiles',nargs='+',default=['4.7,0','10,0','22,0','10,470'])
    p.add_argument('--steps',nargs='+',type=float,default=[.5,1]);p.add_argument('--jobs',type=int,default=4);run(p.parse_args())
