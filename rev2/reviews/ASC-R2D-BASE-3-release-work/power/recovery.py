"""Run from unpacked verification.zip. Print recovery results for synthetic battery profiles."""
import csv
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
sys.path.insert(0, str(Path.cwd()))
import input_study as study

# Times relative to start of recovery in ms. After each profile hold 12 V for 150 ms.
PROFILES = {
    'direct': [(1,12)],
    'slow': [(100,12)],
    'shelf8': [(1,8.26),(81,8.26),(82,12)],
    'shelf11': [(1,11),(81,11),(82,12)],
    'key_shed': [(1,8.26),(81,8.26),(82,12)],
}
MODELS = (sys.argv[1],)


def cases():
    for name,circuit,corner in product(PROFILES, MODELS, ('stress','low','high','R135+1')):
        yield name,circuit,corner,.99,.25,5
    for circuit,corner in product(MODELS,('stress','R135+1')):
        yield 'shelf8',circuit,corner,.99,.25,1.25
    for circuit,(load,loop) in product(MODELS,((.85,.25),(.99,.025))):
        yield 'shelf8',circuit,'stress',load,loop,5


def attempt(job,method):
    name,circuit,corner,load,loop,step=job
    deck,start,end,_=study.deck(circuit,corner,load,loop,1,'falling',6.5,step,.04)
    deck=deck.replace('method=gear','method='+method)
    last=end+PROFILES[name][-1][0]/1000
    stop=last+.150
    points=[(0,0),(.001,0),(.002,12),(start,12),(start+.001,6.5),(end,6.5)]
    points.extend((end+dt/1000,v) for dt,v in PROFILES[name])
    points.append((stop,12))
    ign=[(0,0),(.001,0),(.002,12)]
    if name=='key_shed':
        ign.extend([(start,12),(start+.001,0),(last,0),(last+.001,12)])
    ign.append((stop,12))
    def pwl(data):
        return 'PWL('+' '.join(f'{t:.7f} {v}' for t,v in data)+')'
    for match,value in [('VBAT','VBAT BAT breturn '+pwl(points)),('VIGN','VIGN IG breturn '+pwl(ign)),
                        (r'\.tran',f'.tran {step}u {stop:.7f} 0 {step}u')]:
        deck,n=re.subn('^'+match+r' .*$',value,deck,flags=re.M)
        assert n==1
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        (root/'case.cir').write_text(deck)
        proc=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-b','case.cir'],
            cwd=root,timeout=120,capture_output=True,text=True)
        if proc.returncode or not (root/'trace.dat').exists():
            raise RuntimeError((job,proc.stderr[-400:]))
        a=np.loadtxt(root/'trace.dat',skiprows=1)
    t=a[:,0]
    assert t[-1]>=stop-1e-7 and np.isfinite(a).all(),job
    en=a[:,7]>.5
    rail=a[:,8]
    before=(t>=start-.012)&(t<start)
    dip=(t>=end-.030)&(t<end)
    final=t>=stop-.030
    valid=en & (rail>=4.90) & (rail<=5.10)
    edge_times=t[1:][en[1:]!=en[:-1]]
    falling=int(np.count_nonzero((edge_times>=start-1e-6)&(edge_times<end-1e-6)))
    rising=int(np.count_nonzero(edge_times>=end-1e-6))
    restored=bool(valid[final].all())
    clean=bool(valid[before].all() and not en[dip].any() and falling==1 and rising==1 and restored)
    shelf=(t>=end+.051)&(t<end+.081)
    state='NA'
    if name in ('shelf8','shelf11','key_shed'):
        state='on' if en[shelf].all() else 'off' if not en[shelf].any() else 'cycling'
    return dict(profile=name,model=circuit,corner=corner,load_A=load,loop_ohm=loop,
        max_step_us=step,initial_regulation=bool(valid[before].all()),off_at_bottom=bool(not en[dip].any()),
        edges_into_dip=falling,edges_on_return=rising,shelf_last30ms=state,
        final_regulation=restored,single_stop_and_start=clean)


def run(job):
    for factor,method in ((1,'gear'),(2,'gear'),(2,'trap'),(4,'trap')):
        try:
            r=attempt((*job[:-1],job[-1]/factor),method)
            return dict(r,solver=method,requested_us=job[-1])
        except (AssertionError,ValueError,RuntimeError,subprocess.TimeoutExpired):
            continue
    name,circuit,corner,load,loop,step=job
    return dict(profile=name,model=circuit,corner=corner,load_A=load,loop_ohm=loop,max_step_us='',initial_regulation='',off_at_bottom='',edges_into_dip='',edges_on_return='',shelf_last30ms='',final_regulation='',single_stop_and_start=False,solver='unresolved',requested_us=step)
if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        for i,row in enumerate(pool.map(run,cases())):
            if not i:
                w=csv.DictWriter(sys.stdout,row,lineterminator='\n')
                w.writeheader()
            w.writerow(row)
            sys.stdout.flush()
