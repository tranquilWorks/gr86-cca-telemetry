"""Sweep passive lower-gate delay and local gate-source bypass capacitance using a fitted automotive discharge diode."""
import argparse,csv,hashlib,itertools,json,re,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

def run(a):
    direct=a.baseline.read_text();models=json.loads(a.models.read_text())
    def one(cfg):
        rs,cap,model=cfg
        label=f'{rs}ohm-{cap}pF-{model}';p=a.out/label;p.mkdir(parents=True,exist_ok=True)
        src=direct.replace('Rgl lo gl ','Rgl padgate gl ')
        network=f'Rrise lo padgate {rs}\nClocal padgate ls {cap}p\nVsense_diode diode_k lo 0\nDrelease padgate diode_k dout\n'+models[model][0]+'\n.temp 25\n'
        src=src.replace('.options ',network+'.options ').replace('@mlower[id]','@mlower[id] i(Vsense_diode) v(padgate,ls)')
        (p/'edge.cir').write_text(src)
        with (p/'solver.log').open('wb') as f:r=subprocess.run([a.spice,'-b','edge.cir'],cwd=p,stdout=f,stderr=subprocess.STDOUT)
        row=dict(profile=label,series_ohm=rs,cap_pF=cap,diode=model,deck_sha256=hashlib.sha256(src.encode()).hexdigest(),solve='incomplete')
        if r.returncode or re.search(rb'(?im)timestep too small|aborted|^Error:',(p/'solver.log').read_bytes()):return row
        x=np.loadtxt(p/'edge.dat',skiprows=1);assert x.shape[1]==9 and x[-1,0]>260e-9
        amp=np.maximum(0,np.minimum(x[:,5],x[:,6]));intg=np.trapezoid if hasattr(np,'trapezoid') else np.trapz
        row.update(solve='measured',peak_A=amp.max(),overlap_nJ=1e9*intg(amp*(x[:,3]+x[:,4]),x[:,0]),diode_peak_A=x[:,7].max(),
                   initial_low_Vgs=x[x[:,0]<50e-9,2].min())
        return row
    jobs=itertools.product((22,33,47,68,100),(470,1000,2200,4700,6800),[k for k in models if k.startswith('PMEG')])
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(one,jobs))
    with (a.out/'passive.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('baseline','models','out'):p.add_argument(key,type=Path)
    p.add_argument('--spice',default='ngspice');run(p.parse_args())
