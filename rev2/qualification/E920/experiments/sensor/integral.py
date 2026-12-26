"""Exact (to roundoff) integral of linearly interpolated, nonuniform points."""
import math
import numpy as np


def edge(t,v,level):
    ii=np.flatnonzero((v[:-1]<level)&(v[1:]>=level))
    return t[ii]+(t[ii+1]-t[ii])*((level-v[ii])/(v[ii+1]-v[ii]))


def knots(t,y):
    assert len(t)==len(y) and np.all(np.diff(t)>0.) and np.isfinite(y).all()
    return np.cumsum(np.r_[0.,np.diff(t)*(.5*(y[1:]+y[:-1]))])


def integral(t,y,q,when):
    i=np.clip(np.searchsorted(t,when,side='right')-1,0,len(t)-2)
    dt=when-t[i]
    v=y[i]+(y[i+1]-y[i])*(dt/(t[i+1]-t[i]))
    return q[i]+(.5*dt)*(y[i]+v),v


def direct(t,y,a,b):
    # No antiderivative table or cancellation. Include each interior
    # vertex and compensate the final sum over signed areas.
    x=t[np.searchsorted(t,a,side='right'):np.searchsorted(t,b)]
    x=np.r_[a,x,b]
    rows=np.interp(x,t,y)
    return .5*math.fsum(np.diff(x)*(rows[1:]+rows[:-1]))/(b-a)


def cycles(t,y,order):
    if len(order)<2:
        return dict(count=0,first_us='',first_ns='',first_mA='',highest_mA='',
                    at_us='',first_two_mA='',shortest_ns='',longest_ns='')
    vals,_=integral(t,y,knots(t,y),order)
    span=np.diff(order)
    avg=np.diff(vals)/span
    i=int(np.argmax(avg))
    assert np.all(span>0.) and abs(avg[i]-direct(t,y,order[i],order[i+1]))<2.e-7
    return dict(count=len(span),first_us=order[0]*1.e6,first_ns=span[0]*1.e9,
                first_mA=avg[0]*1.e3,highest_mA=avg[i]*1.e3,at_us=order[i]*1.e6,
                first_two_mA=(vals[2]-vals[0])/(order[2]-order[0])*1.e3 if len(span)>1 else '',
                shortest_ns=span.min()*1.e9,longest_ns=span.max()*1.e9)


def moving(t,y,window=1.e-6,batch=50000):
    # The derivative of Q(t+w)-Q(t) is i(t+w)-i(t), affine between
    # knots of either trace. Search every positive-to-negative zero
    # as well as both ends. Iterate in blocks to bound peak memory.
    assert window>0. and t[-1]-t[0]>=window and batch>0
    last=t[-1]-window
    best=(-float('inf'),0.)
    for j in range(0,len(t),batch):
        lo=t[j]
        if lo>last:
            break
        hi=min(t[min(j+batch,len(t)-1)],last)
        stop=min(len(t),np.searchsorted(t,hi+window,side='right')+1)
        s=t[j:stop]
        a=y[j:stop]
        q=knots(s,a)
        k=np.union1d(s,s-window)
        k=np.r_[lo,k[(k>lo)&(k<hi)],hi]
        end,v=integral(s,a,q,np.minimum(k+window,t[-1]))
        start,u=integral(s,a,q,k)
        delta=end-start
        slope=v-u
        i=int(np.argmax(delta))
        best=max(best,(delta[i]/window,-k[i]))
        i=np.flatnonzero((slope[:-1]>0.)&(slope[1:]<0.))
        if len(i):
            dt=np.diff(k)[i]*(slope[i]/(slope[i]-slope[i+1]))
            extra=delta[i]+slope[i]*dt*.5
            m=int(np.argmax(extra))
            best=max(best,(extra[m]/window,-(k[i[m]]+dt[m])))
    peak,at=best
    # Independent endpoint reconstruction checks the winning interval.
    assert abs(direct(t,y,-at,-at+window)-peak)<2.e-8
    return peak,-at


def validate():
    # A single triangular pulse peaks between observed points. Translating
    # it, reversing signed polarity or splitting the search must not snap
    # either limit to an adjacent sample.
    for scale in (1.,1.e-6):
        t=scale*(np.array([0.,.2,.77,1.,1.31,1.83,2.])+18.)
        x=1.-abs(t/scale-19.)
        for n in (1,2,3,100):
            for offset in (0.,-7.,5.5):
                for width in (1.,.27,2.):
                    w=width*scale
                    if w>t[-1]-t[0]:
                        w=t[-1]-t[0]
                    peak,at=moving(t,x+offset,w,n)
                    assert abs(peak-offset-(1.-width/4))<1.e-9
                    assert abs(at/scale-(19.-width/2))<1.e-9
    rng=np.random.default_rng(20319)
    for m in range(60):
        t=np.r_[0.,np.cumsum(rng.uniform(.001,.9,size=18))]
        y=rng.normal(size=len(t))
        w=rng.uniform(.21,.91)
        peak,at=moving(t,y,w,m%7+1)
        # Generate quadratic coefficients independently by evaluating
        # three numerical quadratures per piece instead of differentiating.
        starts=np.union1d(t,t-w)
        starts=starts[(starts>=0.)&(starts<=t[-1]-w)]
        best=-float('inf')
        for left,right in zip(starts,starts[1:]):
            a,b,c=[direct(t,y,q,q+w) for q in (left,(left+right)/2,right)]
            best=max(best,a,b,c)
            p=2*(c+a-2*b)
            z=c-a-p
            if p<0 and 0.<-z/(2*p)<1.:
                best=max(best,a-z*z/(4*p))
        assert abs(peak-best)<1.e-9,(peak,best)
    for bad in (np.array([1.,1.,2.]),np.array([1.,3.,2.])):
        try:
            knots(bad,np.ones(3))
        except AssertionError:
            pass
        else:
            raise ValueError('time reversal accepted')
    print('Nonuniform sliding integration. 72 triangles, 60 independent quadratures, 2 refusals.')


if __name__=='__main__':
    assert __debug__
    validate()
