"""Integrate actual simulated branch power over each complete settled switching cycle."""
import argparse
import bisect
import csv
import re
from pathlib import Path

def measure(folder):
    deck=(folder/'trial.cir').read_text()
    r=float(re.search(r'(?m)^Rdcr winding senseplus (\S+)',deck)[1])
    with (folder/'closed.dat').open() as f:
        keys=f.readline().split()
        switches=('@supper[i]','@slower[i]') if '@supper[i]' in keys else ('@mupper[id]','@mlower[id]')
        ids=[keys.index(k) for k in ('time','v(vin,sw)',switches[0],'v(sw,ls)',switches[1],'i(Lcoil)')]
        samples=[[float(p[i]) for i in ids] for line in f if (p:=line.split())]
    times=[p[0] for p in samples]
    with (folder/'cycles.csv').open() as f:cycles=list(csv.DictReader(f))
    for c in cycles:
        start=float(c['start_us'])*1e-6;end=start+float(c['period_ns'])*1e-9
        if start<times[0] or end>times[-1]:raise ValueError('incomplete integration interval')
        energy=[0.]*3
        for i in range(bisect.bisect_right(times,start)-1,bisect.bisect_left(times,end)):
            a,b=samples[i:i+2];dt=b[0]-a[0];lo=max(start,a[0]);hi=min(end,b[0])
            if hi<=lo:continue
            def power(row):
                _,v1,i1,v2,i2,coil=row
                return [v1*i1,v2*i2,coil*coil*r]
            # Integrate terminal power samples. Multiplying interpolated switch
            # current and voltage would add a fictitious crossover loss at an ideal edge.
            p0,p1=power(a),power(b)
            for j,(x,y) in enumerate(zip(p0,p1)):
                lv=x+(y-x)*(lo-a[0])/dt;rv=x+(y-x)*(hi-a[0])/dt
                energy[j]+=(hi-lo)*(lv+rv)/2
        if min(energy)<-1e-14:raise ValueError('unexpected negative passive energy')
        yield [folder.parent.name,folder.name,c['start_us'],c['period_ns'],r,*[v/(end-start) for v in energy]]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('sources',nargs='+',type=Path);a=p.parse_args();rows=[]
    for source in a.sources:
        for f in sorted(source.glob('*/cycles.csv')):rows.extend(measure(f.parent))
    if not rows:raise ValueError('missing complete switching windows')
    with a.out.open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('clock case cycle_start_us period_ns winding_DC_R_ohm Q121_channel_W Q122_channel_W L121_winding_W'.split());w.writerows(rows)
    print(len(rows),'complete cycles')
