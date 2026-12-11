"""Count comparator decisions and report signed threshold headroom on every accepted sample in the observed window."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

def collect(root,out):
    rows=[]
    for f in sorted(root.glob('*/solved/result.json')):
        meta=json.loads(f.read_bytes())
        row=dict(case=f.parent.parent.name,solve=meta['solve'],deck_sha256=meta['deck_sha256'])
        if meta['solve']=='measured':
            with (f.parent/'closed.dat').open() as g:
                k=next(g).lower().split()
                t,s,th,fi,cur,rail,ss,comp=np.loadtxt(g,usecols=[k.index(n) for n in ['time','v(sense)','v(thresh)','v(filt)','v(thr)','v(rail)','v(ss)','v(comp)']],unpack=True)
            a=s-th;b=fi-cur
            row.update(start_us=t[0]*1e6,end_us=t[-1]*1e6,min_comp_margin_mV=-max(a)*1e3,min_current_margin_mV=-max(b)*1e3,
                       comp_rising_crossings=int(np.sum((a[:-1]<=0)&(a[1:]>0))),current_rising_crossings=int(np.sum((b[:-1]<=0)&(b[1:]>0))),
                       TP122_min_V=rail.min(),TP122_max_V=rail.max(),min_SS_V=ss.min())
        rows.append(row)
    with out.open('w') as h:
        w=csv.DictWriter(h,list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('out',type=Path)
    collect(**vars(p.parse_args()))
