"""Audit every complete gate cycle in a powered-start observation window using 50% of local BST–SW."""
import argparse,csv,gzip,json
from pathlib import Path
def audit(src):
    rows=[]
    with (src/'closed.dat').open() as f:
        next(f)
        for line in f:
            t=line.split()
            if t:rows.append(list(map(float,t)))
    tmax=rows[-1][0];rows=[r for r in rows if r[0]>=tmax-24e-6]
    rising=[];falling=[]
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        va=a[3]-.5*a[9];vb=b[3]-.5*b[9]
        if (va<0)==(vb<0):continue
        at=a[0]+(b[0]-a[0])*(-va)/(vb-va)
        (rising if vb>va else falling).append((at,i+1))
    metrics=[]
    for (a,i),(b,j) in zip(rising,rising[1:]):
        falls=[at for at,k in falling if a<at<b];assert len(falls)==1,src
        v=rows[i:j];fall=falls[0]
        metrics.append([(a*1e6),(b-a)*1e9,(fall-a)*1e9,(b-fall)*1e9,min(r[1] for r in v),min(r[2] for r in v),max(r[2] for r in v),
                        1000*(max(r[5] for r in v)-min(r[5] for r in v)),min(r[9] for r in v),max(abs(r[10]) for r in v)])
    if len(metrics)<2:raise ValueError(src)
    return metrics
def run(a):
    a.dest.mkdir(exist_ok=True,parents=True);records=[]
    fields='start_us period_ns high_ns low_ns local_VIN_min_V TP122_min_V TP122_max_V FB_mVpp BST_min_V peak_winding_A'.split()
    with (a.dest/'all-cycles.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['clock','case','solver',*fields])
        for name,base in [('locked','ripple-syncout'),('lost-low','ripple-syncout-lostlow'),('lost-high','ripple-syncout-losthigh')]:
            for folder in sorted((a.work/base).iterdir()):
                if not folder.is_dir():continue
                summary=json.loads((folder/'result.json').read_text());actual=folder;solver='initial'
                if summary['solve']!='measured':
                    actual=a.work/(base+'-refined')/folder.name;summary=json.loads((actual/'result.json').read_text());solver='4ns direct-PWL'
                if summary['solve']!='measured':raise ValueError(str(actual))
                data=audit(actual)
                for r in data:w.writerow([name,folder.name,solver,*r])
                lo=lambda k:min(r[k] for r in data);hi=lambda k:max(r[k] for r in data)
                records.append(dict(clock=name,case=folder.name,solver=solver,cycles=len(data),frequency_Hz=len(data)/sum(r[1]*1e-9 for r in data),
                                    shortest_period_ns=lo(1),minimum_on_ns=lo(2),maximum_on_ns=hi(2),minimum_off_ns=lo(3),local_VIN_min_V=lo(4),
                                    TP122_min_V=lo(5),TP122_max_V=hi(6),FB_min_mVpp=lo(7),FB_max_mVpp=hi(7),BST_min_V=lo(8),peak_winding_A=hi(9)))
    with (a.dest/'windows.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n');w.writeheader();w.writerows(records)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('work',type=Path);ap.add_argument('dest',type=Path);run(ap.parse_args())
