"""Integrate gate component dissipation on accepted closed-loop waveforms and inspect pad stress."""
import argparse,csv,hashlib,json,re
from pathlib import Path
import numpy as np

def measure(folder):
    src=(folder/'trial.cir').read_bytes();s=src.decode()
    assert 'Rgl padgate gl 4.0' in s and 'Drelease padgate diode_k dout' in s and 'Vsense_diode diode_k lo 0' in s
    r=float(re.search(r'(?m)^Rrise lo padgate (\S+)$',s)[1]);esr=float(re.search(r'(?m)^Rcap_land padgate cap_trace (\S+)$',s)[1])
    c=list(csv.DictReader((folder/'cycles.csv').open()));t0=float(c[0]['start_us'])*1e-6;end=float(c[-1]['start_us'])*1e-6+float(c[-1]['period_ns'])*1e-9
    with (folder/'closed.dat').open() as f:cols=next(f).lower().split();wave=np.loadtxt(f)
    t=wave[:,0];grid=np.r_[t0,t[(t>t0)&(t<end)],end]
    v=lambda k:np.interp(grid,t,wave[:,cols.index(k)])
    avg=lambda x:np.trapezoid(x,grid)/(end-t0)
    pad=v('v(padgate,ls)');gl=v('v(gl,ls)');vd=v('v(padgate,lo)');id=v('i(vsense_diode)');ig=(pad-gl)/4;iwire=-vd/r;icap=iwire-ig-id
    return dict(group=folder.parent.name,case=folder.name,cycles=len(c),fitted_R_ohm=r,external_R_W=avg(vd**2/r),diode_W=avg(vd*id),diode_peak_A=id.max(),diode_rms_A=np.sqrt(avg(id**2)),diode_forward_avg_A=avg(np.maximum(0,id)),diode_reverse_V=max(-vd),internal_gate_W=avg(ig**2*4),cap_branch_ESR_W=avg(esr*icap**2),pad_min_V=pad.min(),pad_max_V=pad.max(),source_sha256=hashlib.sha256(src).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('folders',nargs='+',type=Path);a=p.parse_args();r=[measure(q) for q in a.folders]
    with a.out.open('w') as f:
        w=csv.DictWriter(f,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r)
