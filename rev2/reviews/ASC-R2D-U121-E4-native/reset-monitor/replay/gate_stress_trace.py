"""Preserve accepted steps around the largest fitted diode and gate-pad stresses."""
import argparse,csv,gzip,json,hashlib
from pathlib import Path
import numpy as np
from window_audit import audit
def capture(src,out):
    out.mkdir(parents=True,exist_ok=True)
    cycles=audit(src);start=cycles[0][0]*1e-6;last=cycles[-1];end=(last[0]+last[1]*1e-3)*1e-6
    assert end>start
    with (src/'closed.dat').open() as f:
        names=next(f).lower().split();data=np.loadtxt(f)
    wave=data[(data[:,0]>=start)&(data[:,0]<=end)];t=wave[:,0]
    pad=wave[:,names.index('v(padgate,ls)')];junction='v(padgate,die_cathode)' if 'v(padgate,die_cathode)' in names else 'v(padgate,lo)';reverse=-wave[:,names.index(junction)];di=wave[:,names.index('i(vsense_diode)')]
    gl=wave[:,names.index('v(gl,ls)')];driver=wave[:,names.index('v(lo,ls)')]
    c=dict(deck_sha256=hashlib.sha256((src/'trial.cir').read_bytes()).hexdigest(),waveform_sha256=hashlib.sha256((src/'closed.dat').read_bytes()).hexdigest(),method=json.loads((src/'result.json').read_text())['method'],cycles=len(cycles),first_s=start,last_s=end,max_driver_V=driver.max(),min_driver_V=driver.min(),max_intrinsic_V=gl.max(),min_intrinsic_V=gl.min(),max_pad_V=pad.max(),min_pad_V=pad.min(),max_diode_A=di.max(),max_diode_reverse_V=reverse.max())
    chosen=set()
    for k,z,h in [('pad_above_10V',pad,10),('pad_below_minus10V',-pad,10),('diode_above_40V',reverse,40)]:
        mask=z>h
        c[k+'_samples']=int(mask.sum());c[k+'_sum_s_left_rectangle']=float(np.sum(np.diff(t)*mask[:-1]))
        idx=int(np.argmax(z));chosen.update(range(max(0,idx-40),min(len(t),idx+41)))
    (out/'stress.json').write_text(json.dumps(c,indent=2)+'\n')
    cols=['time','v(padgate,ls)','v(gl,ls)','v(lo,ls)','v(padgate,lo)','i(vsense_diode)','v(sw,ls)','v(vin,sw)','v(bst,sw)','v(rail)']
    if junction not in cols:cols.append(junction)
    with (out/'accepted-edges.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(cols)
        for i in sorted(chosen):w.writerow([wave[i,names.index(n)] for n in cols])
    return c
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('src',type=Path);p.add_argument('out',type=Path);print(capture(**vars(p.parse_args())))
