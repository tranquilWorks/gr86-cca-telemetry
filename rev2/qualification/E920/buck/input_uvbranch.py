"""Increment from replacing the reduced UV shunt by the R133/R185 network.

Bound the whole passive set, including intermediate capacitances, through
the input terminal at R133. Demonstrate reciprocity and one explicit solve
of each substituted two-resistor polarity. The supply driving RELEASE is
treated as AC ground or floating here. Nonlinear release is in input_spice.
"""
from collections import defaultdict
from itertools import product
from pathlib import Path
from functools import lru_cache
import numpy as np
import sys
from inlet import write,require
from input_check import get
from input_pair import errors
from input_pickup import injected,model,N,edge


def solve(links,shunts,s,root):
    # Re-root the radial impedance solve at R133.1. Do not reuse the
    # production recursion for this independent transfer measurement.
    adjacent=defaultdict(list)
    for a,b,r,l in links:
        adjacent[a].append((b,r+l*s))
        adjacent[b].append((a,r+l*s))
    y=defaultdict(float)
    for a,r,l,c in shunts:y[a]+=1./(r+l*s+(1./(c*s)if c else 0.))
    pending=[root]; parent={root:None}; order=[]
    for a in pending:
        for b,z in adjacent[a]:
            if b==parent[a]:continue
            require(b not in parent,'acyclic model')
            parent[b]=a
            pending.append(b);order.append((a,b,z))
    require(set(adjacent)==set(pending),'connected model')
    transfer={}
    for a,b,z in reversed(order):
        transfer[b]=1./(1.+z*y[b])
        y[a]+=transfer[b]*y[b]
    v={root:1./y[root]}
    for a,b,z in order:v[b]=v[a]*transfer[b]
    return v


@lru_cache(maxsize=3)
def pulse(f):
    return np.max([np.abs(injected(f,v,t))for v in (8.,6.,6.55,6.69,6.77575,6.81,7.)
                   for t in edge.EDGE],axis=0)


def branch(s,polarity):
    hi,lo=errors(.0045)
    r1=33200.+polarity*hi
    r2=10000.-polarity*lo
    r3=2870.*(1.+polarity*.00425)
    c=5.1e-9*(1.+polarity*.06)
    if polarity>0:
        c+=150e-12*1.06
        r3=1./(1./r3+1./19.2e6)
    m=1.5e-12 if polarity>0 else .3e-12
    sense=1./r3+s*c
    mid=1./(1./sense+r2)+s*m
    return r1,r2,r3,c,m,1./(r1+1./mid)


def measure(mid,cap,ret,sign,references):
    values=tuple(r+z*delta for r,z,delta in zip((100000.,10000.,10000.,14.3),sign,
                (485.30,23.55,23.55,.22875),strict=True))
    ratio=1.+(values[0]+values[1])/(values[2]+values[3])
    stamp=''.join('+'if a>0 else '-'for a in sign)
    keys=(mid,cap,ret,stamp)
    samples=0
    probe=0.
    raw_probe=0.
    precount=0
    worst=-1.
    norm=0.
    explicit=0.
    # Any passive one-port after R133 has nonnegative real input
    # impedance. Hence |Ynew| <= 1/R133_min regardless of passive branch
    # reactance. This also bounds the omitted grounded C135 and R135.
    ymax=1./(33200.-errors(.0045)[0])+1./43200.
    with model.alarm(model.LEGS,mid,cap,ret,values):
        for name,b,f in product(edge.SWEEPS,(.35,1.,1.56),edge.FREQ):
            links,shunts=edge.network(name,b)
            s,z=edge.responses(name,b,f,N,8)
            a=solve(links,shunts,s,'uvdiv')
            # Leading resonance terms can lose absolute reciprocity at
            # binary64 precision. Preserve the uncorrected error separately.
            # Re-solve BOTH directions in long double whenever that
            # happens. Update the actual contribution, not just a check.
            discrepancy=abs(a['vin5']-z['uvdiv'])
            raw_probe=max(raw_probe,np.max(discrepancy))
            mask=discrepancy>1.e-10
            if np.any(mask):
                require(np.finfo(np.longdouble).nmant>=63,'extended arithmetic unavailable')
                reduced=s[mask].astype(np.clongdouble)
                forward=edge.impedance(name,b,reduced,8)
                adjoint=solve(links,shunts,reduced,'uvdiv')
                discrepancy[mask]=abs(adjoint['vin5']-forward['uvdiv'])
                z=dict(z);a=dict(a)
                for q,extended in ((z,forward),(a,adjoint)):
                    for k in ('sense','uvdiv','vin5'):
                        q[k]=q[k].copy()
                        q[k][mask]=extended[k]
                precount+=int(mask.sum())
            probe=max(probe,np.max(discrepancy))
            require(probe<1.e-9,'passive response reciprocity')
            out=np.abs(a['sense']*z['uvdiv'])
            k=np.abs(a['uvdiv'])*ymax
            norm=max(norm,np.max(k))
            require(norm<1.,'passive perturbation denominator')
            cost=2.e3*ratio*np.sum(pulse(f)*out*ymax/(1.-k))
            if cost>worst:
                worst=cost;point=name,b,f
            if (name,b,f)==('resonant',.35,500):
                old=1./(43200.+1./(s*5.1e-9))
                shunts.remove(('uvdiv',43200.,0.,5.1e-9))
                for pole in (-1,1):
                    r1,r2,r3,c,m,Y=branch(s,pole)
                    q=solve(links+[('uvdiv','miduv',r1,0.),('miduv','inu',r2,0.)],
                            shunts+[('miduv',0.,0.,m),('inu',r3,0.,0.),('inu',0.,0.,c)],s,'vin5')
                    analytic=z['sense']-a['sense']*z['uvdiv']*(Y-old)/(1.+a['uvdiv']*(Y-old))
                    explicit=max(explicit,np.max(abs(analytic-q['sense'])))
            samples+=28
    late,early=(references[keys+(side,)]for side in ('late','early'))
    return dict(mid_pF=mid,sense_pF=cap,return_pF=ret,sign=stamp,group_count=samples,
         profile=point[0],bank=point[1],kHz=point[2],bound_delta_S=ymax,norm=norm,
         reciprocity_ohm=probe,raw_reciprocity_ohm=raw_probe,recomputed=precount,update_error_ohm=explicit,prior_late_mV=late,
         prior_early_mV=early,delta_mV=worst,late_spare_mV=40.-late-worst,
         early_spare_mV=42.-early-worst,decision='HOLD')


def run(dest,pilot):
    references={(float(r['mid_pF']),float(r['sense_pF']),float(r['return_pF']),r['sign'],r['direction']):
              float(r['bound_mV'])for r in get('pickup',dest,'watch-')}
    rows=[]
    for mid,cap,ret in product((.3,1.5),(16.,25.),(0.,1.5)):
        for sign in product((-1,1),repeat=4):
            if pilot and sign!=(-1,-1,-1,-1):continue
            rows.append(measure(mid,cap,ret,sign,references))
        print(mid,cap,ret,*(max(r[k]for r in rows)for k in ('delta_mV','norm','reciprocity_ohm','update_error_ohm')),flush=True)
    if not pilot:write(dest/'watch-uvbranch-HOLD.csv',rows)


if __name__=='__main__':
    model.artwork.toolcheck()
    run(Path(sys.argv[1]),'pilot'in sys.argv[2:])
