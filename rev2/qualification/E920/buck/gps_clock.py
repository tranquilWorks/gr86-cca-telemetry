"""Measure GNSS-input recovery from charger enable, including a late current burst."""
from itertools import product
from math import sqrt,exp,log,expm1
import sys
from inlet import require
from run_filter import consume

Q=27.72
BASE=.024106
YMIN=4.70
REQUIRED=4.60
EDGES=(0.,250.,400.,500.,550.,650.,1000.,1400.,1450.,1500.)


def kernel(r,c,d,u,v):
    # Z= r(1+s*u*c)(1+s*v*d)/(1+a*s+b*s**2). Resistances
    # in ohms and capacitances in uF give pole times in us.
    a=r*(c+d)+u*c+v*d
    b=c*d*(u*v+r*(u+v))
    slow=(a+sqrt(a*a-4.*b))*.5
    rapid=b/slow
    high=r*u*v/(u*v+r*(u+v))
    # Positive residues of the exponential step tail. The small
    # second term can vanish exactly for equal capacitor time constants.
    x=r*(slow-u*c)*(slow-v*d)/(slow*(slow-rapid))
    y=r*(rapid-u*c)*(rapid-v*d)/(rapid*(rapid-slow))
    require(0.<rapid<slow and min(x,y)>=-1.e-12 and
            abs(x+y+high-r)<1.e-10 and
            abs(x*slow+y*rapid-r*r*(c+d))<1.e-7,'RC residues')
    return ((x,slow),(max(0.,y),rapid))


def burst(z,r,amp,width,t):
    # Incremental sag. Include the adverse side of the ESR jump at t=width.
    if t<0.:return 0.
    if t<=width:return amp*(r-sum(x*exp(-t/s)for x,s in z))
    return amp*sum(x*exp(-(t-width)/s)*-expm1(-width/s)for x,s in z)


def clock_rows():
    for r,c,d,u,v,peak in product((2.90,2.97,3.,3.30,3.7,3.9),(7.7,22.,34.32),
              (7.7,22.,34.32),(.002,.120),(.002,.180),(.500,.525)):
        amp=peak-BASE
        width=Q/amp
        z=kernel(r,c,d,u,v)
        floor=YMIN-r*BASE
        dip=floor-burst(z,r,amp,width,width)
        lo,hi=width,5000.
        require(dip<REQUIRED<floor-burst(z,r,amp,width,hi),'recoverable pulse')
        for _ in range(56):
            mid=.5*(lo+hi)
            if floor-burst(z,r,amp,width,mid)>=REQUIRED:hi=mid
            else:lo=mid
        probes={}
        for lag in EDGES:
            for t in (1500,2000):
                probes[f'EN{t}_lag{int(lag)}_V']=floor-burst(z,r,amp,width,t-lag)
        for t in (1500,2000):
            probes[f'end_plus{t}_V']=floor-burst(z,r,amp,width,t+width)
        yield dict(R415=r,C408=c,C411=d,ESR408=u,ESR411=v,peak_A=peak,
              beginning_Y=YMIN,steady_V=floor,slow_us=z[0][1],rapid_us=z[1][1],
              full_us=width,min_V=dip,from_onset_us=hi,latest_start_us=1500.-hi,
              latest_end_us=1500.-hi+width,**probes)


def residual(r,tau,amp,t):
    # After the last excess current, maximize the positive convolution
    # subject to peak and charge for every suffix. The rectangular packet
    # ending last majorizes every suffix and thus the weighted integral.
    # For t >= tau this expression is increasing with each modal time.
    require(t>=tau,'too early for this upper bound')
    return r*amp*(-expm1(-Q/(amp*tau)))*exp(-t/tau)


def continuous():
    for y,r,peak,end in product((4.60,4.70,4.72),(2.97,3.0,3.3,3.7,3.9),
                                  (.500,.525),(250.,375.,500.,550.,600.,800.,1000.)):
        # Largest eigenvalue of dV/dt inverse, bounded by the sum of
        # the rank-one and diagonal spectral radii. At earlier times
        # the positive step response cannot exceed the DC resistance.
        tau=34.32*(2*r+.180)
        amp=peak-BASE
        after=residual(r,tau,amp,1500.-end)
        room=y-r*BASE-REQUIRED
        lim='' if room<=0. else 1500.-tau*log(r*amp*(-expm1(-Q/(amp*tau)))/room)
        if lim!='':require(1500.-lim>=tau,'inactive falling-tail bound')
        gap=room-after
        later=room-residual(r,tau,amp,2000.-end)
        settled=room-residual(r,tau,amp,1500.)
        yield dict(Y=y,max_R415=r,peak_A=peak,last_extra_us=end,tau_bound_us=tau,
             peak_floor_V=y-r*peak,latest_end_us=lim,
             EN1500_mV=gap*1000.,EN2000_mV=later*1000.,end_plus1500_mV=settled*1000.,
             minimum_Y_EN1500=REQUIRED+r*BASE+after,
             design=y>=YMIN and r<=3.7 and end<=500.,
             within=y-r*peak>=2.70 and min(gap,later,settled)>0.)


def inspect(rows,bounds):
    require(len(rows)==432 and len(bounds)==210,'GNSS propagation coverage')
    for q in rows:
        amp=q['peak_A']-BASE
        require(abs(amp*q['full_us']-Q)<1.e-8 and
             q['rapid_us']<q['slow_us']<=34.32*(2*q['R415']+.180) and
             q['min_V']>=YMIN-q['peak_A']*q['R415'] and
             abs(q['from_onset_us']+q['latest_start_us']-1500.)<1.e-7,
             'local step bounds')
        for b in bounds:
            if (b['peak_A'],b['Y'],b['max_R415'])!=(q['peak_A'],YMIN,q['R415']):continue
            require(b['latest_end_us']<q['latest_end_us'],'resistor-time envelope')
    require(all(x['within']for x in bounds if x['design']) and
        any(x['EN1500_mV']<0 and x['last_extra_us']==500. and x['Y']==YMIN and
            x['max_R415']==3.9 for x in bounds) and
        any(q['R415']==3.7 and q['EN1500_lag650_V']<REQUIRED for q in rows),
        'missing late, low or high-R controls')


def check(update=False):
    a=list(clock_rows())
    b=list(continuous())
    inspect(a,b)
    for table,pos,k,v in ((a,0,'peak_A',.50+1.),(a,1,'latest_start_us',5e3),
                         (b,70,'latest_end_us',2.e3)):
        q=table[pos]
        old=q[k]
        q[k]=v
        try:inspect(a,b)
        except ValueError:pass
        else:require(False,'unrejected GNSS corruption '+k)
        finally:q[k]=old
    consume('gps-edges',a,update)
    consume('gps-tails',b,update)
    print('GNSS lag',min(q['latest_start_us'] for q in a if q['R415']<=3.7),
          'us from onset, at 500 us end',min(q['EN1500_mV']for q in b if q['design']),'mV')


if __name__=='__main__':check(sys.argv[1:]==['--write'])
