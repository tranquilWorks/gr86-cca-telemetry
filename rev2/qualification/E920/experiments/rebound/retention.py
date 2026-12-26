"""Independent charged-rail bound using three, four or five branch states."""
import csv
from itertools import product
from math import exp
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'auxiliary'


def check(ok,explanation):
    if not ok:
        raise ValueError(explanation)


def read(name):
    with (DATA/(name+'-HOLD.csv')).open() as f:
        return list(csv.DictReader(f))


def lower_start(c,d,r,s,lead):
    """Recalculate the two-branch arbitrary-charge lower limit in split.py."""
    a,b=c*r,d*s
    mismatch=abs(a-b)/(c+d)
    delta=.525*mismatch
    shift=delta*mismatch/(r+s)
    resistance=lead+1./(1./r+1./s)
    extra=.525-.024106
    charge=27.72
    area=extra*(1.-exp(-charge/(extra*resistance*(c+d))))
    total=resistance*(.024106+area)+shift+delta*max(c,d)/(c+d)+1.e-6
    return 4.55-min(.525*lead,total)


def basis(caps,series,lead,initial):
    """Symmetric state matrix in sqrt(C)*V units. Terminals are Y and GPS."""
    n=len(caps)
    c=np.asarray(caps)
    channels=np.eye(2)[[0,1,1]+[0]*(n-3)]
    g=np.diag(1./np.asarray(series))
    direct=np.array([[1.,-1.],[-1.,1.]])/lead
    z=np.linalg.inv(direct+channels.T@g@channels)
    scale=np.diag(1./np.sqrt(c))
    roots,bases=np.linalg.eigh(scale@(g-g@channels@z@channels.T@g)@scale)
    w=z@channels.T@g@scale@bases
    init=np.sqrt(c)*initial@bases
    check(abs(roots[0])<1e-10 and roots[1]>1.e-5 and
          abs(w[0,0]**2-1./sum(c))<1.e-9,'uncoupled charge mode')
    # The voltage-weighted initial mean is invariant without sinks.
    # All other modes decay, and their signed GPS->Y impulse may change sign.
    # For each mode keep only positive loss coefficients of an arbitrary sink.
    m=np.dot(c,initial)/sum(c)
    root=roots[1:]
    v=w[0,1:]
    free=v*init[1:]
    own=v*v/root
    joint=np.maximum(0.,v*w[1,1:])/root
    own_limit=z[0,0]+sum(own)
    gps_limit=z[0,1]+sum(joint)
    aged=own@np.exp(-62.72*root)
    return m,root,free,own_limit,gps_limit,aged,own


def grid():
    rows=[r for r in read('run-retention') if r['case']=='selected']
    v=np.array([[float(r[f]) for r in rows] for f in
        ('left_us','right_us','q_uC','required_V','shunt_G_uS')])
    check(v[0,0]==0. and v[1,-1]==4200. and np.all(v[0,1:]==v[1,:-1]),'time bins')
    base=next(r for r in read('residual-demand') if r['component']=='C162_leak_mA')
    check(float(base['allowance_mA'])==.47,'leakage ledger')
    return v


def profile(samples,caps,series,lead,initial):
    a,b,q,req,shunt=samples
    m,root,free,own,gps,aged,modes=basis(caps,series,lead,initial)
    # On every interval positive free modes are smallest at right and
    # negative ones at left. A 100 mA reverse pulse ending by 17.28 us
    # contributes at most the 62.72 us old modal tail starting at 80 us.
    early=a<80.
    low=m+(free[:,None]*np.exp(-root[:,None]*np.where(free[:,None]>0,b,a))).sum(axis=0)
    low-=own*(.942+.1*early)+.525*gps+.1*aged*(~early)+q/sum(caps)
    # An independently bounded second non-GPS sink from 80 us onward
    # changes only the positive modes. Keep the entire booked charge.
    relax=np.maximum(0.,own-(modes[:,None]*np.exp(-root[:,None]*np.maximum(0.,a-80.))).sum(axis=0))
    relax=np.where(a>=150.,relax,0.)
    return low,own,gps,1./(1.+.004420*1.0125*shunt),relax


def reference(samples):
    # Independent cross-check with the retained R415 qualification.
    worst=0.
    count=0
    for i,r in enumerate(read('R415-split')):
        if i%79 or r['empty_control']=='True':continue
        c,d,r1,r2,lead,k,r3,ext=(float(r[x]) for x in
                ('C408_uF','C411_uF','C408_ohm','C411_ohm','R415_ohm',
                 'C175_uF','C175_ohm','extra_mA'))
        initial=lower_start(c,d,r1,r2,lead)
        caps=[210.56,c,d]+([k] if k else [])
        z=[.12,r1,r2]+([r3] if k else [])
        charge=[4.025,initial,initial]+([4.025] if k else [])
        low,own,gps,gain,relax=profile(samples,caps,z,lead,charge)
        low-=samples[1]*ext*.001/sum(caps)
        actual=[initial,own,gps,min(low),min(gain*(low-samples[3]))]
        prior=[float(r[f])*s for f,s in
               [('V408_start',1.),('effective_Y_mOhm',.001),('effective_GPS_mOhm',.001),
                ('Y4200_V',1.),('Q152_guard_mV',.001)]]
        worst=max(worst,max(abs(x-y) for x,y in zip(actual,prior,strict=True)))
        count+=1
    check(count>40 and worst<1e-6,'reference split solution')
    return count,worst


def records():
    samples=grid()
    n,error=reference(samples)
    a,b,q,req,shunt=samples
    # E162 corresponds to component ESR. The 14.3359969 mOhm case is
    # local routed 80%-width series wiring. The 22.5 mOhm challenge
    # allows additional positive series impedance. Separate .120 total
    # and zero C175/C151 cases reproduce old and isolated assumptions.
    for c,esr,copper in product((210.56,300.8,376.,564.),
                             (1,20,25,30,40,50,80,120,200),(0.,14.3359969,22.5)):
        for tag,cz,ck in [('remote',7.7,0.),('pair',7.7,7.7),('bare',0.,0.),
                          ('cold',9.25,9.25),('hot',9.87,9.87)]:
            variants=[]
            floor=max(7.70,ck)
            for n1,n2,lead in product((floor,34.32),(floor,34.32),(2.90,2.97,3.70,3.90)):
                for e1,e2 in product((.002,.12),(.002,.18)):
                    v=lower_start(n1,n2,e1,e2,lead)
                    caps=[c,n1,n2]+([cz] if cz else [])+([ck] if ck else [])
                    rs=[(esr+copper)*.001,e1,e2]+([.15] if cz else [])+([.12] if ck else [])
                    state=[4.025,v,v]+[4.025]*(len(caps)-3)
                    low,own,gps,gain,relax=profile(samples,caps,rs,lead,state)
                    variants.append((low,sum(caps),n1,n2,e1,e2,lead,own,gps,relax))
            for leakage,extra in product((.470,.940,2.35,4.7,9.4),(0.,1.5)):
                # Upper debit includes the measured-at-rating DCL pressure
                # for the full time. No credit for leakage decaying with bias.
                debit=(leakage-.47+extra)*.001
                check(.93+debit<=.942,'instantaneous charge budget')
                all_low=np.array([low-b*debit/total for low,total,*_ in variants])
                location=np.unravel_index(np.argmin(all_low),all_low.shape)
                _,total,n1,n2,e1,e2,lead,own,gps,_=variants[location[0]]
                y=float(all_low[location])
                start=float(all_low[:,a<150].min())
                gap=(all_low-req)*gain
                second={}
                memory=np.asarray([v[-1] for v in variants])
                for mA in (500,100,50):
                    limited=all_low+(.942-mA*.001)*memory
                    check(np.min(limited)>=y,'nonnegative kernel')
                    second[f'Y_{mA}_V']=np.min(limited)
                    second[f'gate_{mA}_mV']=np.min((limited-req)*gain)*1000
                yield dict(c_uF=c,esr_mOhm=esr,series_mOhm=copper,C175_uF=cz,C151_uF=ck,
                           fixture=tag,leak_mA=leakage,extra_mA=extra,
                           topology_count=len(variants),time_bins=len(a),crosschecks=n,
                           max_delta_nV=round(error*1e9,1),C408_uF=n1,C411_uF=n2,
                           ESR408_mOhm=e1*1000,ESR411_mOhm=e2*1000,lead_ohm=lead,
                           Zown_mOhm=own*1000,Zcross_mOhm=gps*1000,Y150_V=start,
                           Y4200_V=y,min_bin_us=b[location[1]],Y_spare_mV=(y-2.738)*1000.,
                           gate_spare_mV=np.min(gap)*1000.,
                           within=(y>=2.738 and np.min(gap)>0. and start>=3.3),**second)
