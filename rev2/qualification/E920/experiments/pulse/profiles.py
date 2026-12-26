"""Read the exported numeric waveforms without opening a vendor model."""
import csv
import lzma
import numpy as np
from pathlib import Path

HERE=Path(__file__).resolve().parent
TAGS=('nominal','refined','lower','high','upper','trap')
HEADER='time_s,vin_V,enable_V,out_V,input_A,coil_A,l1_V,l2_V,clock_V'
STOP=dict.fromkeys(TAGS,110.)
STOP['trap']=580.


def check(test,why):
    if not test:
        raise ValueError(why)


def segments(tag,folder=HERE.parent/'sensor'):
    check(tag in TAGS,'unknown source')
    files=sorted(folder.glob(tag+'-*.csv.xz'))
    check(files and [f.name for f in files]==[f'{tag}-{i+1:03d}.csv.xz' for i in range(len(files))],
          'missing segment')
    return files


def read(tag):
    files=segments(tag)
    rows=[]
    for path in files:
        with lzma.open(path,'rb')as stream:
            check(stream.readline()==(HEADER+'\n').encode(),'column order')
            a=np.loadtxt(stream,delimiter=',',ndmin=2)
        check(0<len(a)<=70000 and a.shape[1]==9 and np.isfinite(a).all(),'data shape')
        rows.append(a)
    a=np.concatenate(rows)
    check(a[0,0]==0 and (np.diff(a[:,0])>0).all(),'monotone solver time')
    check(abs(a[-1,0]*1e6-(580 if tag=='upper' else STOP[tag]))<1e-6,'terminated early')
    return a


def cut(a,stop):
    # Interpolate the exact last instant. Reject any partial capture.
    time=1e6*a[:,0]
    check(time[-1]+1.e-7>=stop and abs(time[0])<1.e-12,'time boundary')
    u=a[time<stop].copy()
    u[:,0]*=1.e6
    if stop-u[-1,0]<1.e-9:u=u[:-1]
    end=[stop]+[np.interp(stop,time,x)for x in a.T[1:]]
    u=np.vstack((u,end))
    check(np.diff(u[:,0]).min()>0 and np.abs(u[:,4]).max()<10 and np.abs(u[:,6:8]).max()<20,
          'discarded solver blowup or bad time')
    return u


def edges(a,col=8,threshold=.5):
    u,x=a[:,0],a[:,col]
    k=np.flatnonzero((x[:-1]<threshold)&(x[1:]>=threshold))
    return u[k]+(threshold-x[k])*(u[k+1]-u[k])/(x[k+1]-x[k])


class Signal:
    def __init__(self,t,v):
        self.t,self.v=t,v
        dt=np.diff(t)
        self.d=np.diff(v)/dt
        self.q=np.r_[0.,np.cumsum(dt*(v[1:]+v[:-1])*.5)]

    def value(self,t):
        return np.interp(t,self.t,self.v)

    def charge(self,t):
        k=np.clip(np.searchsorted(self.t,t,side='right')-1,0,len(self.t)-2)
        h=t-self.t[k]
        return self.q[k]+h*(self.v[k]+.5*h*self.d[k])

    def mean(self,t,d):
        return (self.charge(t+d)-self.charge(t))/d

    def maximum(self,d):
        # Extremum for the sliding window is attained at its end points,
        # a waveform breakpoint, or a zero of i(t+d)-i(t) between knots.
        t=self.t
        x=np.unique(np.r_[t[t<=t[-1]-d],t[t>=d]-d])
        grad=self.value(x+d)-self.value(x)
        k=np.flatnonzero((grad[1:]<0)&(grad[:-1]>0))
        y=x[k]+(x[k+1]-x[k])*grad[k]/(grad[k]-grad[k+1])
        pts=np.r_[x,y]
        v=self.mean(pts,d)
        p=v.argmax()
        return v[p],pts[p]


def describe(tag):
    orig=read(tag)
    a=cut(orig,STOP[tag])
    t,i=a[:,0],a[:,4]
    trace=Signal(t,i)
    clk=edges(a)
    terminal=edges(a,6)
    check(len(clk)>=31 and len(terminal)>=20,'too few cycles')
    clock=trace.mean(clk[:-1],np.diff(clk))
    l1=trace.mean(terminal[:-1],np.diff(terminal))
    peak,at=trace.maximum(1.)
    r=dict(source=tag,exported=len(orig),used=len(a),stop_us=t[-1],vin_V=a[0,1],
           exported_min_A=orig[:,4].min(),exported_peak_A=orig[:,4].max(),
           exported_L1_max=orig[:,6].max(),minimum_A=i.min(),peak_A=i.max(),
           max_coil_A=a[:,5].max(),charge_uC=trace.q[-1],clock_us=clk[0],
           periods=len(clock),first_ns=1000*(clk[1]-clk[0]),first_A=clock[0],
           clock_max_A=clock.max(),clock_hits=int((clock>.480).sum()),
           first1_A=trace.mean(clk[0],1.),sliding_A=peak,at_us=at,sliding_spare_mA=480-1000*peak,
           L1_first_us=terminal[0],L1_ns=1000*(terminal[1]-terminal[0]),
           L1_A=l1[0],L1_peak_A=l1.max(),L1_hits=int((l1>.480).sum()))
    return r,a,clk


if __name__=='__main__':
    for tag in TAGS:
        r,_,_=describe(tag)
        print(tag,*(r[k]for k in ('first_A','sliding_A','L1_A','exported_peak_A','clock_hits',
                                  'L1_hits','charge_uC')),flush=True)
