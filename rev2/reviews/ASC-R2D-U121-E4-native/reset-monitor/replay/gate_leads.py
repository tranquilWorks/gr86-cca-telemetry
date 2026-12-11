"""Test gate conductor resistance and inductance in the captured high-line commutation."""
import argparse,csv,hashlib,itertools,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

def run(a):
    def one(trial):
        diode,loop,ohms=trial;src=a.source/f'47ohm-1000pF-PMEG4010CEJ-Q-{diode}'/'edge.cir';deck=src.read_text()
        assert deck.count('Rrise lo padgate 47')==deck.count('Vsense_diode diode_k lo 0')==deck.count('Drelease padgate diode_k dout')==1
        if loop:
            parts=f'Rdrivepath lo drive_cu {ohms/2:g}\nLdrivepath drive_cu drive_land {loop/2:g}n\nRgatepath gate_land gate_cu {ohms/2:g}\nLgatepath gate_cu padgate {loop/2:g}n\nRrise drive_land gate_land 47'
            deck=deck.replace('Rrise lo padgate 47',parts).replace('Vsense_diode diode_k lo 0','Vsense_diode diode_k drive_land 0').replace('Drelease padgate diode_k dout','Drelease gate_land diode_k dout')
        assert deck.count('Clocal padgate ls 1000p')==1
        deck=deck.replace('Clocal padgate ls 1000p','RcapESR padgate cp .12\nLcapland cp cq .6n\nClocal cq ls 1000p')
        out=a.out/(f'{diode}-{loop:g}nH-{ohms:g}ohm');out.mkdir(exist_ok=True,parents=True);(out/'edge.cir').write_text(deck)
        with (out/'solver.log').open('wb') as f:rc=subprocess.run([a.spice,'-b','edge.cir'],cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=180).returncode
        result=dict(diode_fit=diode,loop_nH=loop,wire_ohm=ohms,solve='incomplete',deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
        if not rc and not re.search(rb'(?im)aborted|timestep too small|^Error:',(out/'solver.log').read_bytes()):
            with (out/'edge.dat').open() as f:
                fields=next(f).lower().split();x=np.loadtxt(f)
            t=x[:,0];assert t[-1]>260e-9
            v=lambda k:x[:,fields.index(k)]
            share=np.maximum(0,np.minimum(v('@mupper[id]'),v('@mlower[id]')))
            result.update(solve='measured',peak_shared_A=share.max(),shared_energy_uJ=np.trapezoid(share*(v('v(vin,sw)')+v('v(sw,ls)')),t)*1e6,diode_peak_A=v('i(vsense_diode)').max(),gate_min_V=v('v(padgate,ls)').min(),gate_max_V=v('v(padgate,ls)').max())
        return result
    cases=[(k,l,r) for k in ('typ','max') for l,r in ((0,0),(.6,.015),(2,.03),(4,.06),(8,.12),(16,.24),(24,.36))]
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(one,cases))
    with (a.out/'leads.csv').open('w') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',required=True);run(p.parse_args())
