"""Measure bootstrap voltage at each actual high-side crossing and interpolate time spent below the timing test bias."""
import argparse,csv,json
from pathlib import Path
import numpy as np
def audit(root):
    result=[]
    for m in sorted(root.glob('*/solved/result.json')):
        if json.loads(m.read_text())['solve']!='measured':continue
        folder=m.parent
        rows=list(csv.DictReader((folder/'cycles.csv').open()));a=float(rows[0]['start_us'])*1e-6;b=float(rows[-1]['start_us'])*1e-6+float(rows[-1]['period_ns'])*1e-9
        with (folder/'closed.dat').open() as f:cols=next(f).lower().split();wave=np.loadtxt(f)
        t=wave[:,0];grid=np.r_[a,t[(t>a)&(t<b)],b]
        val=lambda k:np.interp(grid,t,wave[:,cols.index(k)])
        bst=val('v(bst,sw)');ho=val('v(ho,sw)');v=ho-.5*bst
        idx=bst.argmin()
        crossings=[]
        for j in np.flatnonzero((v[:-1]<0)!=(v[1:]<0)):
            frac=v[j]/(v[j]-v[j+1]);crossings.append((1 if v[j+1]>v[j] else -1,bst[j]+frac*(bst[j+1]-bst[j])))
        n=len(grid)-1;below=(bst<7);dur=np.zeros(n);dur[below[:-1]&below[1:]]=1
        i=np.flatnonzero(below[:-1]!=below[1:]);frac=(7-bst[i])/(bst[i+1]-bst[i]);dur[i]=np.where(below[i],frac,1-frac)
        j=int(np.argmin(bst));by=dict(case=folder.parent.name,accepted_samples=len(grid),window_us=(b-a)*1e6,BST_min_V=bst[j],HO_at_min_V=ho[j],upper_VGS_at_min_V=val('v(gh,sw)')[j],lower_VGS_at_min_V=val('v(gl,ls)')[j],VCC_at_min_V=val('v(vcc)')[j],BST_rising_min_V=min(v for s,v in crossings if s==1),BST_falling_min_V=min(v for s,v in crossings if s==-1),rising_below_7=sum(v<7 for s,v in crossings if s==1),falling_below_7=sum(v<7 for s,v in crossings if s==-1),ns_below_7=sum(dur*np.diff(grid))*1e9)
        result.append(by)
    with (root/'crossings.csv').open('w') as f:
        w=csv.DictWriter(f,list(result[0]),lineterminator='\n');w.writeheader();w.writerows(result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);audit(p.parse_args().root)
