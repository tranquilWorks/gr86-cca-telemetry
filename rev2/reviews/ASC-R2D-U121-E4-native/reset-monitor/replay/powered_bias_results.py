"""Summarize the accepted complete gate cycles with the protected-input auxiliary load connected."""
import argparse,csv,json
from pathlib import Path
import numpy as np
from window_audit import audit
from gate_network_windows import COLUMNS
from gate_fitted_losses import measure as losses

def collect(root,out):
    rows=[]
    for f in sorted(root.glob('*/solved/result.json')):
        folder=f.parent;meta=json.loads(f.read_text())
        row=dict(case=folder.parent.name,solve=meta['solve'],method=meta['method'],deck_sha256=meta['deck_sha256'])
        if meta['solve']=='measured':
            cy=audit(folder);n=len(cy);a=cy[0][0]*1e-6;b=cy[-1][0]*1e-6+cy[-1][1]*1e-9
            with (folder/'cycles.csv').open('w') as g:w=csv.writer(g,lineterminator='\n');w.writerow(COLUMNS);w.writerows(cy)
            with (folder/'closed.dat').open() as g:names=next(g).lower().split();data=np.loadtxt(g)
            t=data[:,0];times=np.r_[a,t[(t>a)&(t<b)],b]
            get=lambda k:np.interp(times,t,data[:,names.index(k)])
            overlap=np.maximum(0,np.minimum(get('@mupper[id]'),get('@mlower[id]')))
            vdiode='v(padgate,die_cathode)' if 'v(padgate,die_cathode)' in names else 'v(padgate,lo)'
            p=lambda z:np.trapezoid(z,times)/(b-a)
            row.update(cycles=n,min_on_ns=min(x[2] for x in cy),max_on_ns=max(x[2] for x in cy),min_off_ns=min(x[3] for x in cy),Hz=n/(b-a),TP122_min_V=get('v(rail)').min(),TP122_max_V=get('v(rail)').max(),min_FB_mVpp=min(x[7] for x in cy),BST_min_V=get('v(bst,sw)').min(),BST_max_V=get('v(bst,sw)').max(),VCC_min_V=get('v(vcc)').min(),winding_abs_peak_A=max(x[9] for x in cy),overlap_peak_A=overlap.max(),Q121_W=p(get('v(vin,sw)')*get('@mupper[id]')),Q122_W=p(get('v(sw,ls)')*get('@mlower[id]')),lower_pad_min_V=get('v(padgate,ls)').min(),lower_pad_max_V=get('v(padgate,ls)').max(),diode_peak_A=get('i(vsense_diode)').max(),diode_PIV_V=-get(vdiode).min())
            if 'v(auxreg)' in names:
                row.update(aux_min_V=get('v(auxreg)').min(),protected_bias_avg_A=p(get('i(vboostload)')),aux_output_avg_A=p(get('i(vconverter)')))
            if 'v(highgatepad,sw)' in names:
                row.update(upper_pad_min_V=get('v(highgatepad,sw)').min(),upper_pad_max_V=get('v(highgatepad,sw)').max())
            row['passes_regulated_timing_rail']=bool(row['min_on_ns']>50 and row['max_on_ns']<=1000 and row['min_off_ns']>=200 and row['Hz']<=1e6 and row['TP122_min_V']>=4.9 and row['TP122_max_V']<=5.1 and row['min_FB_mVpp']>=12 and row['winding_abs_peak_A']<3.7 and row['BST_min_V']>=7)
        rows.append(row)
    if not rows:raise ValueError('No completed or failed run')
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('w') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('out',type=Path);collect(**vars(p.parse_args()))
