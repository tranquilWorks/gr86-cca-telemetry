"""Try equivalent gate-charge representations and a finite-impedance local capacitor on the loaded gate trial."""
import argparse,itertools,shutil,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def run(a):
    def one(job):
        rep,f,mode=job
        src=f.read_text();assert src.count('Rgl lo gl ')==1 and src.count('Rparallel rail fb 66500.0')==1
        src=src.replace('Rparallel rail fb 66500.0','Rparallel rail fb 69800.0')
        if mode!='direct':
            q=a.template.read_text()
            block=q[q.index('Rrise lo padgate '):q.index('.options ')].replace('.temp 25\n','')
            assert 'Clocal padgate ls 2200p' in block
            block=block.replace('Clocal padgate ls 2200p','Rcap_land padgate cap_trace .12\nLcap_land cap_trace cap_contact .6n\nClocal cap_contact ls 2200p')
            if mode=='smooth':
                # A bounded smooth monotone forward I(V) approximation is a solver sensitivity.
                # Forward voltage follows the fitted 25 C PMEG max curve. Static and junction
                # charge are separate branches. Keep the local junction capacitance explicit.
                a1='Drelease padgate diode_k dout'
                sm='Vd_sense diode_k diode_e 0\nRdiode_ohm diode_x diode_e .098\nBdiode_fwd padgate diode_x I={2.5e-7*(exp(min(22,v(padgate,diode_x)/.032))-1)}\nCdiode_j padgate diode_x 77p'
                block=block.replace(a1,sm)
            src=src.replace('Rgl lo gl ','Rgl padgate gl ').replace('.options method=',block+'.options method=')
        name=rep+'-'+mode;folder=a.out/'input'/name/f.parent.name;folder.mkdir(exist_ok=True,parents=True)
        (folder/'trial.cir').write_text(src);shutil.copyfile(f.parent/'vendor.lib',folder/'vendor.lib')
        dest=a.out/'solved-0.5ns'/name/f.parent.name
        subprocess.run([sys.executable,Path(__file__).with_name('gate_klu.py'),folder,dest,a.library,a.modules,'--step','.5','--method','trap'],check=True)
    jobs=[(rep,f,style) for rep in ('finite5ps','scaled') for f in sorted((a.root/('input-'+rep)/'direct-2.75').glob('*/trial.cir')) for style in ('physical','smooth','direct')]
    with ThreadPoolExecutor(4) as pool:list(pool.map(one,jobs))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('root','template','out','library','modules'):p.add_argument(n,type=Path)
    run(p.parse_args())
