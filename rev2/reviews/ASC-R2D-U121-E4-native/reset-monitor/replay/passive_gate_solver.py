"""Repeat the closed-loop external gate trial using alternate integration and a distinct diode interconnect model."""
import argparse,itertools
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil,subprocess,sys

def run(a):
    inputs=sorted(a.trial.glob('22ohm*/*/trial.cir'))+sorted(a.trial.glob('direct/*/trial.cir'))
    def one(item):
        file,method,step,lead=item
        original=file.read_text();circuit=original.replace('.temp 25\n','')
        circuit=circuit.replace('Drelease padgate diode_k dout','Drelease padgate diode_k dout TEMP=25')
        if lead and file.parent.parent.name!='direct':
            circuit=circuit.replace('Vsense_diode diode_k lo 0','Vsense_diode diode_k diode_pin 0\nLdiode_lead diode_pin diode_lead 1n\nRdiode_lead diode_lead lo .10')
        label=file.parent.parent.name+'-'+('lead1nH' if lead else 'ideal-lead')
        folder=a.out/'input'/label/file.parent.name;folder.mkdir(parents=True,exist_ok=True)
        (folder/'trial.cir').write_text(circuit);shutil.copyfile(file.parent/'vendor.lib',folder/'vendor.lib')
        dest=a.out/f'solved-{method}-{step:g}ns'/label/file.parent.name
        subprocess.run([sys.executable,Path(__file__).with_name('gate_klu.py'),folder,dest,a.library,a.modules,
                        '--step',str(step),'--method',method],check=True)
    jobs=[(f,m,s,l) for f,(m,s,l) in itertools.product(inputs,[('trap',.5,False),('gear',1.,False),('trap',1.,True)])
          if not (l and f.parent.parent.name=='direct')]
    with ThreadPoolExecutor(a.jobs) as pool:list(pool.map(one,jobs))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('trial','out','library','modules'):p.add_argument(name,type=Path)
    p.add_argument('--jobs',type=int,default=3);run(p.parse_args())
