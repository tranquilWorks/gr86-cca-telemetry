"""Evaluate a delayed low-side turn-on and fast passive turn-off using an explicit gate-driver sensitivity."""
import argparse
import itertools
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from charge_solver import rewrite


def circuit(original,delay_ns,cap_pf,source_r,sink_r):
    baseline=rewrite(original,'native')
    if baseline.count('Rgl lo gl ')!=1:raise ValueError('missing calibrated package gate resistance')
    baseline=baseline.replace('Rgl lo gl ','Rgl local_gate gl ')
    extra=f'''* Low gate circuit. All input and output voltages are referenced to the low MOSFET source.
Rgate_input lo filtered 1000
Cgate_input filtered ls {cap_pf:g}p
Dfastin filtered lo fastd
Dfastout local_gate lo fastd
.model fastd D(Is=5n N=1.08 Rs=.5 Cjo=12p)
Rgate_in_bias filtered ls 200k
* Input Schmitt threshold is typical 2.2 V on and 1.2 V off.
Vdrv_one drv_one ls 1
Sdrv_logic drv_one drv_switch filtered ls driver_input
.model driver_input SW(Ron=1 Roff=1e10 Vt=1.7 Vh=.5)
Rdrv_zero drv_switch ls 10k
Edrv_repeat drv_in ls drv_switch ls 2
Rdrv_send drv_in drv_tx 50
Tdrv_delay drv_tx ls drv_rx ls Z0=50 TD={delay_ns:g}n
Rdrv_load drv_rx ls 50
* UVLO and nonoverlapping driver output switches; pullup stays connected to actual controller VCC.
Bdrv_hi drv_hi ls V={{v(drv_rx,ls)>.5 && v(vcc,ls)>4.65}}
Bdrv_lo drv_lo ls V={{v(drv_rx,ls)<.5 || v(vcc,ls)<4.35}}
Sdrv_up vcc local_gate drv_hi ls drv_up
Sdrv_down local_gate ls drv_lo ls drv_down
.model drv_up SW(Ron={source_r:g} Roff=1e10 Vt=.5 Vh=.01)
.model drv_down SW(Ron={sink_r:g} Roff=1e10 Vt=.5 Vh=.01)
Rgate_off local_gate ls 100k
Cdrv_bypass vcc ls 100n IC=7.5
Idrv_static vcc ls 115u
'''
    return baseline.replace('.options ',extra+'.options ')


def run(a):
    profiles=[(4.,68.,5.,.55),(13.,100.,5.,.6),(23.,130.,11.,1.2)]
    def one(job):
        src,profile=job;delay,cap,src_r,sink_r=profile
        label=f'{delay:g}ns-{cap:g}pF';folder=a.out/'input'/label/src.name;folder.mkdir(parents=True,exist_ok=True)
        (folder/'trial.cir').write_text(circuit((src/'trial.cir').read_text(),*profile));shutil.copyfile(src/'vendor.lib',folder/'vendor.lib')
        target=a.out/'solved-0.5ns'/label/src.name
        subprocess.run([sys.executable,Path(__file__).with_name('gate_klu.py'),folder,target,a.library,a.modules,'--step','.5','--method','trap'],check=True)
    with ThreadPoolExecutor(3) as pool:list(pool.map(one,itertools.product(sorted(f.parent for f in a.source.glob('*/trial.cir')),profiles)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('source','out','library','modules'):p.add_argument(key,type=Path)
    run(p.parse_args())
