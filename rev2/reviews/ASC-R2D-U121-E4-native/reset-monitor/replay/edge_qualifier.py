"""Compare a directly driven captured transition with the input-filter and driver candidates on the identical gate commands."""
import argparse
import csv
import hashlib
import itertools
import re
import subprocess
from pathlib import Path
import numpy as np


def run(a):
    with (a.edge/'edge.csv').open() as f:
        reference=next(row for row in csv.DictReader(f) if row['filter']=='0ohm-0pF')
    template=(a.edge/'0ohm-0pF/edge.cir').read_bytes()
    assert hashlib.sha256(template).hexdigest()==reference['deck_sha256']
    baseline=template.decode()
    rows=[]
    for profile in sorted(a.profiles.glob('*')):
        example=next(profile.glob('*/trial.cir')).read_text()
        begin=example.index('* Low gate circuit.')
        network=example[begin:example.index('.options ',begin)]
        for bias in a.bias:
            tag=profile.name+'-'+str(bias)+'V'
            p=a.out/tag;p.mkdir(parents=True,exist_ok=True)
            d=baseline.replace('Rgl lo gl ','Rgl local_gate gl ').replace('.options ',f'Vbias_qual vcc ls {bias}\n'+network+'.options ')
            d=d.replace('@mupper[id] @mlower[id]','@mupper[id] @mlower[id] v(filtered,ls) v(local_gate,ls) v(lo,ls) v(ho,sw)')
            (p/'edge.cir').write_text(d)
            with (p/'solver.log').open('wb') as f:
                result=subprocess.run([a.spice,'-b','edge.cir'],cwd=p,stdout=f,stderr=subprocess.STDOUT)
            r=dict(profile=profile.name,bias_V=bias,deck_sha256=hashlib.sha256(d.encode()).hexdigest(),solve='incomplete')
            if result.returncode==0 and not re.search(rb'(?im)timestep too small|aborted|^Error:',(p/'solver.log').read_bytes()):
                x=np.loadtxt(p/'edge.dat',skiprows=1)
                assert x.shape[1]==11 and x[-1,0]>260e-9
                amps=np.maximum(0,np.minimum(x[:,5],x[:,6]));energy=np.trapz(amps*(x[:,3]+x[:,4]),x[:,0])*1e9 if not hasattr(np,'trapezoid') else np.trapezoid(amps*(x[:,3]+x[:,4]),x[:,0])*1e9
                gate=x[x[:,10]>4]
                r.update(solve='measured',overlap_nJ=energy,peak_A=amps.max(),min_low_Vgs_before_edge=x[x[:,0]<50e-9,2].min(),max_low_Vgs_during_high_gate=gate[:,2].max(),max_filtered_V_during_high_gate=gate[:,7].max())
            rows.append(r)
    with (a.out/'results.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
        w.writeheader();w.writerows(rows)
    print(rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('edge','profiles','out'):p.add_argument(key,type=Path)
    p.add_argument('--bias',type=float,nargs='+',default=[6.5,7.5])
    p.add_argument('--spice',default='ngspice')
    run(p.parse_args())
