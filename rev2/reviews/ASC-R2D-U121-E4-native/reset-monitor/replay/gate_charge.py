"""Integrate positive gate-feed current over complete cycles in native switching samples."""
import argparse,bisect,csv,json,re
from pathlib import Path

def positive_area(left,right,duration):
    if min(left,right)>=0:return duration*(left+right)/2
    if max(left,right)<=0:return 0.
    positive=max(left,right)
    return .5*duration*positive**2/abs(left-right)

def measure(folder):
    with (folder/'cycles.csv').open() as f:cycles=list(csv.DictReader(f))
    deck=(folder/'trial.cir').read_text()
    resistance=[float(re.search('(?m)^R'+r+' .* (\\S+)$',deck)[1]) for r in ('gh','gl')]
    with (folder/'closed.dat').open() as f:
        cols=f.readline().split();idx=[cols.index(n) for n in ('time','v(ho,sw)','v(lo,ls)','v(gh,sw)','v(gl,ls)')]
        samples=[[float(r[i]) for i in idx] for line in f if (r:=line.split())]
    times=[p[0] for p in samples];result=[]
    for c in cycles:
        start=float(c['start_us'])*1e-6;end=start+float(c['period_ns'])*1e-9
        if times[0]>start or times[-1]<end:raise ValueError('missing window')
        first=bisect.bisect_right(times,start)-1;last=bisect.bisect_left(times,end)
        charge=[0.,0.]
        for j in range(first,last):
            a,b=samples[j:j+2];span=b[0]-a[0];left=max(a[0],start);right=min(b[0],end)
            if span<=0 or right<=left:continue
            for i,r in enumerate(resistance):
                i0=(a[1+i]-a[3+i])/r;i1=(b[1+i]-b[3+i])/r
                il=i0+(i1-i0)*(left-a[0])/span;ir=i0+(i1-i0)*(right-a[0])/span
                charge[i]+=positive_area(il,ir,right-left)
        result.append([folder.parent.name,folder.name,c['start_us'],c['period_ns'],charge[0]*1e9,charge[1]*1e9,1000*sum(charge)/(end-start)])
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('folders',nargs='+',type=Path);a=p.parse_args()
    allrows=[]
    for path in a.folders:
        for f in sorted(path.glob('*/cycles.csv')):allrows.extend(measure(f.parent))
    if not allrows:raise ValueError('missing complete cycles')
    with a.out.open('w') as h:
        w=csv.writer(h,lineterminator='\n');w.writerow('series case start_us period_ns QH_positive_nC QL_positive_nC positive_gate_current_mA'.split());w.writerows(allrows)
    print(len(allrows),'cycles',min(x[-1] for x in allrows),max(x[-1] for x in allrows),'mA')
