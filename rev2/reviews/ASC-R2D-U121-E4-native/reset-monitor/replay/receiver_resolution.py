"""Refine and compare a matched receiver load step on two KiCad netlist revisions."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np


def run(a):
    case='timing-14-hot-64-0'
    originals={}
    for name, root in [('before',a.before),('after',a.after)]:
        folder=root/case
        deck=(folder/'gear.cir').read_text()
        result=json.loads((folder/'result.json').read_text())
        assert result['solve']=='measured' and hashlib.sha256(deck.encode()).hexdigest()==result['deck_sha256']
        originals[name]=deck
    changes=[x.split()[0] for x,y in zip(originals['before'].splitlines(),originals['after'].splitlines()) if x!=y]
    assert changes and set(changes)<= {'RupperR150','RupperR171'} and len(originals['before'].splitlines())==len(originals['after'].splitlines())
    def solve(item):
        name,step=item
        path=a.out/name/str(step);path.mkdir(parents=True,exist_ok=True)
        deck,n=re.subn(r'(?m)^\.tran \.5u \.140 0 1\.5u uic$',f'.tran .5u .140 0 {step:g}u uic',originals[name]);assert n==1
        if a.accepted:
            assert deck.count('\nlinearize\n')==1
            deck=deck.replace('\nlinearize\n','\n')
        (path/'gear.cir').write_text(deck)
        with (path/'gear.log').open('wb') as f:
            result=subprocess.run([a.spice,'-b','gear.cir'],cwd=path,stdout=f,stderr=subprocess.STDOUT)
        assert result.returncode==0 and not re.search(rb'(?im)timestep too small|aborted|^Error:',(path/'gear.log').read_bytes())
        wave=np.loadtxt(path/'wave.dat',skiprows=1)
        assert wave.shape[1]==10 and abs(wave[-1,0]-.14)<1e-8
        t,v=wave[:,0],wave[:,1];i=np.where(t>=.133)[0];k=i[v[i].argmin()]
        return dict(revision=name,samples_exported='accepted' if a.accepted else 'uniform',maximum_step_us=step,deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),
                    samples=len(t),lowest_s=t[k],regulated_min_V=v[k],whole_peak_V=v.max(),
                    voltage_pass=bool(v[k]>=4.9 and v.max()<=5.1))
    jobs=[(name,step) for name in originals for step in a.steps]
    with ThreadPoolExecutor(2) as pool:rows=list(pool.map(solve,jobs))
    with (a.out/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    print(rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('before','after','out'):p.add_argument(n,type=Path)
    p.add_argument('--steps',type=float,nargs='+',default=[.75,.375])
    p.add_argument('--accepted',action='store_true')
    p.add_argument('--spice',default='ngspice')
    run(p.parse_args())
