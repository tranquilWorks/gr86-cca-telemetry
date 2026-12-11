"""Measure driver contention and cross-conduction, with and without the fast output bypass."""
import argparse,csv,hashlib,itertools,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np


def run(a):
    def integrate(y,t):
        return float((np.trapezoid if hasattr(np,'trapezoid') else np.trapz)(y,t))
    def one(job):
        parent,fall,delay,pop=job
        folder=a.out/(parent.name+f'-{fall:g}V-{delay:g}ns-'+pop)
        folder.mkdir(exist_ok=True,parents=True)
        original=(parent/'edge.cir').read_text();state='Vt=1.7 Vh=.5'
        assert state in original and original.count('Dfastout local_gate lo fastd')==1
        net=original.replace(state,f'Vt={fall+.5:g} Vh=.5')
        net,count=re.subn(r'TD=[0-9.]+n',f'TD={delay:g}n',net);assert count==1
        n='Vout_bypass senseout lo 0'
        if pop=='both':n+='\nDfastout local_gate senseout fastd'
        else:n+='\nRabsent local_gate senseout 1e12'
        net=net.replace('Dfastout local_gate lo fastd',n)
        net=net.replace('Dfastin filtered lo fastd','Dfastin filtered sensein fastd\nVin_bypass sensein lo 0')
        net=net.replace('v(lo,ls) v(ho,sw)','v(lo,ls) v(ho,sw) i(Vout_bypass) i(Vin_bypass) i(Vbias_qual)')
        (folder/'edge.cir').write_text(net)
        with (folder/'solver.log').open('wb') as f:result=subprocess.run([a.spice,'-b','edge.cir'],cwd=folder,stdout=f,stderr=subprocess.STDOUT)
        row=dict(original=parent.name,lower_threshold_V=fall,upper_threshold_V=fall+1,delay_ns=delay,diodes=pop,
                 deck_sha256=hashlib.sha256(net.encode()).hexdigest(),solve='incomplete')
        if result.returncode or re.search(rb'(?im)timestep too small|aborted|^Error:',(folder/'solver.log').read_bytes()):return row
        x=np.loadtxt(folder/'edge.dat',skiprows=1)
        assert x.shape[1]==14 and x[-1,0]>260e-9
        t=x[:,0];common=np.maximum(0,np.minimum(x[:,5],x[:,6]))
        row.update(solve='measured',peak_common_A=common.max(),overlap_nJ=1e9*integrate(common*(x[:,3]+x[:,4]),t),
                   input_diode_peak_A=x[:,12].max(),output_diode_peak_A=x[:,11].max(),
                   output_diode_forward_nC=1e9*integrate(np.maximum(0,x[:,11]),t),
                   VCC_peak_A=-x[:,13].min(),min_initial_low_gate_V=x[t<50e-9,2].min())
        return row
    chosen=sorted(p for p in a.source.iterdir() if p.is_dir() and p.name.endswith('7.5V'))
    jobs=list(itertools.product(chosen,[.8,1.2],[4.,13.,26.],['both','input-only']))
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(one,jobs))
    with (a.out/'diode.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n');w.writeheader();w.writerows(rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('source','out'):p.add_argument(n,type=Path)
    p.add_argument('--spice',default='ngspice');run(p.parse_args())
