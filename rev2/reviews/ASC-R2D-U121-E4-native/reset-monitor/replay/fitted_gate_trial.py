"""Replay identified gate-network options with the main converter closed and R171 bound to its native netlist."""
import argparse
import csv
import itertools
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import shutil
import subprocess
import sys
from native import read,value,verify


def run(a):
    parts=read(a.cad/'candidate.xml');verify(parts,json.loads((a.cad/'contract.json').read_text()))
    assert parts['R171'][1]=='TNPW060369K8BEEA' and value(parts,'R171')==69800
    profiles=[('direct',None)]+[(p.parent.name,p) for p in a.profiles]
    def one(job):
        file,(name,template),step=job
        circuit=file.read_text()
        for element in ('Rgl lo gl 4.0','Rparallel rail fb 66500.0','.options method=','\nwrdata '):assert circuit.count(element)==1
        circuit=circuit.replace('Rparallel rail fb 66500.0',f'Rparallel rail fb {value(parts,"R171")}')
        if template:
            t=template.read_text()
            if t.count('Rrise lo padgate ')!=1:raise ValueError('unexpected gate trial')
            block=t[t.index('Rrise lo padgate '):t.index('.options ')]
            circuit=circuit.replace('Rgl lo gl ','Rgl padgate gl ')
            extra=' i(Vsense_diode) v(padgate,lo) v(vcc) v(lo) v(padgate) v(ls)'
            circuit='\n'.join(line+extra if line.startswith(('.save ','wrdata ')) else line for line in circuit.splitlines())+'\n'
        else:block='.temp 25\n'
        folder=a.out/'input'/name/file.parent.name;folder.mkdir(parents=True,exist_ok=True)
        circuit=circuit.replace('.options method=',block+'.options method=')
        f=folder/'trial.cir'
        if f.exists():assert f.read_text()==circuit
        else:f.write_text(circuit)
        shutil.copyfile(file.parent/'vendor.lib',folder/'vendor.lib')
        dest=a.out/f'solved-{step:g}ns'/name/file.parent.name
        subprocess.run([sys.executable,Path(__file__).with_name('gate_klu.py'),folder,dest,a.library,a.modules,
                        '--step',str(step),'--method','trap'],check=True)
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one,itertools.product(sorted(a.inputs.glob('*/trial.cir')),profiles,a.steps)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('cad','inputs','out','library','modules'):p.add_argument(n,type=Path)
    p.add_argument('profiles',type=Path,nargs='+');p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--steps',nargs='+',type=float,default=[.5]);run(p.parse_args())
