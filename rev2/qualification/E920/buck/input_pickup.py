"""Bound warning pickup and recording latency on the independent component corners.

Each closed network includes copper, sense shunt, the two upper branches,
return trim, and the three parasitic nodes. Upper and lower divider
polarities are independent of carrier phase, bank, load and edge. Results
are effective 5V_VIN excursions at the comparator.
"""
from pathlib import Path
import sys
from functools import lru_cache
from itertools import product
import numpy as np
import input_watch as model
from input_watch import edge
from inlet import require,write

N=16384


@lru_cache(maxsize=64)
def injected(f,vin,rate,amps=.93):
    d,r=edge.points(vin,amps,f,True)
    return edge.coefficients(d,r,amps,f*1000.*np.arange(1,N//2),rate)


def signed(middle,end,pad,sign):
    # Outer (4,500 ppm) excursion used for all AC tolerances, even the
    # mandatory shorter-age set. The DC limit uses independent extremes.
    a,b,c,d=(r+z*delta for r,z,delta in zip((100000.,10000.,10000.,14.3),sign,
                      (100000.*(.0045+model.RNCF)+.30,23.55,23.55,14.3*.0125+.05),strict=True))
    ratio=1.+(a+b)/(c+d)
    count=0
    limit=[-1.,-1.]
    rows=[None,None]
    with model.alarm(model.LEGS,middle,end,pad,(a,b,c,d)):
        for t,bank,f in product(edge.SWEEPS,(.35,1.,1.56),edge.FREQ):
            _,z=edge.responses(t,bank,f,N,8)
            for vin,rate in product((8.,6.,6.55,6.69,6.77575,6.81,7.),edge.EDGE):
                out=-injected(f,vin,rate)*z['sense']*ratio
                x=edge.time_domain(out,N)
                steer=int(vin==8.)
                raw=float(-x.min()if steer else x.max())
                # Conservative intersample allowance over retained harmonics.
                # The nearest sample is at most 1/(2N) of a cycle from a
                # smooth maximum. Half of max|x''| * that interval squared.
                interp=np.sum(np.abs(out)*(np.pi*np.arange(1,len(out)+1)/N)**2)
                count+=1
                if raw+interp>limit[steer]:
                    limit[steer]=raw+interp
                    rows[steer]=dict(profile=t,bank=bank,kHz=f,edge_ns=rate,line_V=vin,
                              peak_mV=raw*1000.,interp_mV=interp*1000.,bound_mV=(raw+interp)*1000.)
    require(count==1008,'waveform coverage')
    stamp=''.join('+'if k>0 else '-'for k in sign)
    for direction,row in zip(('late','early'),rows,strict=True):
        yield dict(mid_pF=middle,sense_pF=end,return_pF=pad,sign=stamp,R812=a,R819=b,R813=c,R821=d,
                   effective_ratio=ratio,direction=direction,group_count=count,**row)


def solve(dest):
    q=[]
    for mid,end,pad in product((.3,1.5),(16.,25.),(0.,1.5)):
        for s in product((-1,1),repeat=4):q.extend(signed(mid,end,pad,s))
        print(mid,end,pad,*(max(r['bound_mV']for r in q[-32:]if r['direction']==d)
               for d in ('late','early')),flush=True)
    write(dest/'watch-pickup-HOLD.csv',q)


if __name__=='__main__':
    model.artwork.toolcheck()
    solve(Path(sys.argv[1]))
