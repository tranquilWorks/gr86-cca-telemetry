"""Small-signal RC candidates with finite reference and dump transients.

All time is in us, capacitance in uF and resistance in ohms. Currents are A.
"""
import math, sys
from pathlib import Path
from functools import lru_cache
from itertools import product
import numpy as np

BASE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE/'buck'))
from sensor_rectifier import envelope
from input_oil import bleed

def direct(cff,vf=1,pre=0):
    f=envelope(172.802,cff,pre,400.,vf,20.)
    lo,hi=0.,400.
    if f(hi)[0]<1.2:
      t=hi
    else:
      for _ in range(65):
        t=.5*(lo+hi)
        if f(t)[0]<1.2:lo=t
        else:hi=t
      t=lo
    return f(t)[-1]
def root(f,lo,hi):
   a,b=f(lo),f(hi);assert a*b<=0,(a,b)
   for _ in range(42):
      t=.5*(lo+hi)
      if a*f(t)>0:lo=t
      else:hi=t
   return .5*(lo+hi)
def dis(cff,Rd=18.4,L=11000.,fast=True):
    mot=product((0.,300.),(0.,.085),(0.,100.),(-.0025,.0025))
    z=[bleed(Rd,49.528 if fast else 172.802,cff,L,start,6000.,p,tripDelay=td,drift=dx)for start,p,td,dx in mot]
    return min(x[0]for x in z) if fast else max(x[1]for x in z)
def brief(cff):
   dr=root(lambda r:dis(cff,r)+.25,10.,500.)
   drhi=root(lambda r:dis(cff,r,fast=False)-.350,10.,500.)
   drnom=dr/.92
   dhi=drnom*1.08+.9
   tsum=root(lambda t:dis(cff,dhi,t,False)-.35,3800.,1e6)
   return [dr,drhi,drnom,tsum,dis(cff,18.4),dis(cff,22.5,11000,False)]
from sensor_aperture import window

# Cap in uF, time in us; values in ohm. C0 direct across upper, Cx with r in series.
def launch(c0,cx=0.,r=0.,H=5355.4215,B=1011.60225,start=0.,T=400.,C=172.802,V=.808,bias=.15e-6):
    slope=V/T
    # z(t) left-right drop across upper branch = convolution of current into Z(s).
    if cx==0: modes=[(1.,H*c0)]
    elif c0==0:modes=[(H/(H+r),cx*(H+r))]
    else:
        # Z(s)/H=(1+s*r*cx)/[1+s*(H*c0+(H+r)*cx)+s²*H*c0*r*cx]
        Tsum=H*c0+(H+r)*cx
        Tprod=H*c0*r*cx
        u=.5*(Tsum+math.sqrt(Tsum*Tsum-4*Tprod))
        b=Tprod/u
        a=(u-r*cx)/(u-b)
        modes=[(a,u),(1.-a,b)]
    def active(t):
        if t>T:
            s=0.
            ref=V
        else:
            s=slope;ref=t*s
        Z=0.;dZ=0.
        # Separate initial stored voltage from the incremental ramp terms.
        for a,tau in modes:
            if t<=T:
                g=math.exp(-t/tau)
                z=H*(bias+slope*(t-tau)/B)+(start-H*(bias-slope*tau/B))*g
                dz=H*slope/B-(start-H*(bias-slope*tau/B))*g/tau
            else:
                g=math.exp(-T/tau)
                y=H*(bias+slope*(T-tau)/B)+(start-H*(bias-slope*tau/B))*g
                z=H*(bias+V/B)+(y-H*(bias+V/B))*math.exp((T-t)/tau)
                dz=(H*(bias+V/B)-z)/tau
            Z+=a*z;dZ+=a*dz
        Z+=H*(1.-sum(a for a,_ in modes))*(bias+ref/B)
        dZ+=H*(1.-sum(a for a,_ in modes))*s/B
        v=ref+Z
        load=C*(s+dZ)+ref/B+bias+.00207+(.085 if v>=3.90 else 0.)
        return v,load,s+dZ
    return active

def demand(fn,Vf=1.,tmax=400.,L=1.2,vin=4.65,loss=20.):
    lo,hi=0.,tmax
    if fn(hi)[0]<1.2:lo=hi
    else:
        for _ in range(41):
            t=.5*(lo+hi)
            if fn(t)[0]<1.2:lo=t
            else:hi=t
    v,io,rate=fn(lo)
    up=vin-Vf-v-.11*io
    down=v+.03*io+2*Vf
    duty=down/(up+down)
    mean,moving,f,_=window(duty,io,up/(2.*L),.005)
    return moving+.001*loss*3./vin
@lru_cache(maxsize=4096)
def dynamics(Rs,Rd,c0,cx=0.,r=0.,C=49.528,drift=.0025,H=None,B=None):
    if H is None:H=5350.*(1+drift)
    if B is None:B=1014.*(1-drift)
    B0=B-Rs
    gd=1./Rd
    gb=1./B0
    As=(gd+gb)*Rs/(1.+(gd+gb)*Rs)
    Ks=gb*Rs/(1.+(gd+gb)*Rs)
    # VS=As*v-Ks*z. FB=v-z. IB=(v*(1-As)-z*(1-Ks))*gb
    e=np.eye(1+bool(c0)+bool(cx))
    v=e[0]
    if cx:q=e[-1]
    if c0:z=e[1]
    else:z=(gb*(1.-As)*v+q/r)/(gb*(1.-Ks)+1./H+1./r)
    src=As*v-Ks*z
    iB=gb*(v-src-z)
    iD=gd*(v-src)
    A=[-(iB+iD)/C]
    if c0:A.append((iB-z/H-((z-q)/r if cx else 0))/c0)
    if cx:A.append((z-q)/(cx*r))
    A=np.array(A)
    d,V=np.linalg.eig(A)
    assert (abs(np.imag(d))<1.e-11).all() and np.max(d)<0
    V=V.real;d=d.real
    inv=np.linalg.inv(V)
    m=np.array([v,v-z,src,z,e[-1]])
    return A,d,V,inv,m

# find all stationary points of up to a three-exponential modal sum on an interval
def roots(w,d,limit):
    s=np.argsort(d)[::-1]
    z=d[s];v=w[s]
    w=v;d=z-z[0]
    def fn(t):
      return sum(x*math.exp(p*t)for x,p in zip(w,d))
    knots=[0.]
    if len(w)>=3:
      x,y=w[1]*d[1],w[2]*d[2]
      if x*y<0:
        mid=math.log(-x/y)/(d[2]-d[1])
        if 0<mid<limit:knots.append(mid)
    knots.append(limit)
    t=[0.,limit]
    for a,b in zip(knots,knots[1:]):
        if fn(a)*fn(b)<0:t.append(root(fn,a,b))
    return np.array(t)

def discharge(Rs,Rd,c0,cx=0.,r=0.,C=49.528,drift=.0025,start=0.,delay=100.,port=.085,span=11000.,H=None,B=None,fb=.808,limit=3.9427357706152013):
    if H is None:H=5350.*(1+drift)
    if B is None:B=1014.*(1-drift)
    v=fb*(1+H/B)
    st=np.array([v]+[v-fb]*(bool(c0)+bool(cx)))
    low=fb; mx=0.
    def phase(total,load,Ractive,exit_below):
        nonlocal st,low,mx
        A,d,S,inv,m=dynamics(Rs,Ractive,c0,cx,r,C,drift,H,B)
        rhs=np.eye(len(A))[0]*load/C
        inf=np.linalg.solve(A,rhs)
        expv=S@np.diag(inv@(st-inf))
        offset=m@inf
        M=m@expv
        duration=total
        if exit_below:
          def test(t):return float(offset[0]+M[0]@np.exp(d*t)-limit)
          if test(total)<0 and test(0)>=0:
            k=root(test,0,total)
            duration=min(total,k+delay)
        for idx in (1,2):
            probes=roots(M[idx]*d,d,duration)
            values=offset[idx]+M[idx]@np.exp(d[:,None]*probes[None,:])
            if idx==1:low=min(low,float(values.min()))
            else:mx=max(mx,float(values.max()))
        st=inf+expv@np.exp(d*duration)
        return duration,m@st
    if start:
        t,s=phase(start,port,1.e12,True)
        if t<start:phase(start-t,0.,1.e12,False)
    if port and st[0]>limit:
        u,s=phase(span,port,Rd,True)
        span-=u
    t,s=phase(span,0.,Rd,False)
    return low,s[0],s[3],s[4],mx
def basic():
  for ff in (.2068,.2332,.261,.3672,.390,.409,.430,.47):
    for pre in (0.,.35):
        assert abs(demand(launch(ff,start=pre))-direct(ff,1.,pre))<1e-10
    for dx,co,rr,t in product((-.0025,.0025),(49.528,172.802),(18.4,22.5),(0.,300.)):
        a=bleed(rr,co,ff,11000.,t,6000.,.085,tripDelay=100.,drift=dx)
        b=discharge(0.,rr,ff,C=co,start=t,drift=dx)
        assert max(abs(x-y)for x,y in zip(a,b))<1e-7,(a,b)



def timeline(rs,rd,c,ff,segments,fb=.808,volts=5.10,hi=5355.4215,bottom=1011.60225,
             port=.085,cut=3.9427357706152013,lag=100.,leak=0.,bias=0.):
    """Piecewise linear dump with an adjustable pulse and an independent oil sink.

    segments contains (duration, enabled). Durations are in us from converter
    shutdown. The cycle ends with the actual electrical state. A positive leak
    feeds SENSOR_REG, a positive bias leaves the FB node. Both are signed in A.
    """
    st=np.array([volts,volts-fb])
    low=high=fb
    elapsed=peak=velocity=drop=gate_on=0.
    port_stop=math.inf
    for duration,on in segments:
        if duration<=0:continue
        A,d,S,iv,m=dynamics(rs,rd if on else 1.e12,ff,C=c,H=hi,B=bottom)
        v,f,s,z=m[:4]
        until=elapsed+duration
        while elapsed<until-1.e-8:
            drawing=port and elapsed<port_stop-1.e-8
            active=port if drawing else 0.
            # Positive current out of the FB pin and port must discharge
            # the output bank. Solve KCL in [Vreg, Vreg-FB] coordinates.
            rhs=np.array([(active+bias-leak)/c,-bias/ff])
            inf=np.linalg.solve(A,rhs)
            mat=S@np.diag(iv@(st-inf))
            def state(t):
                return inf+mat@np.exp(d*t)
            left=until-elapsed
            if drawing and math.isinf(port_stop) and state(left)[0]<cut:
                crossed=0. if st[0]<=cut else root(lambda t:state(t)[0]-cut,0.,left)
                port_stop=elapsed+crossed+lag
            if drawing:left=min(left,max(0.,port_stop-elapsed))
            if left<1.e-10:
                assert elapsed>=port_stop-1.e-8
                continue
            for row,k in ((f,0),(s,1),(v,2)):
                w=row@mat
                if k==2:w=w*d
                t=roots(w*d,d,left)
                values=w@np.exp(d[:,None]*t[None,:])
                if k==0:
                    vals=values+row@inf
                    low=min(low,float(vals.min()));high=max(high,float(vals.max()))
                if k==1:peak=max(peak,float(values.max()+row@inf))
                if k==2:velocity=max(velocity,float(abs(values).max()))
            if on:
                gate_on+=left
                drop=max(drop,(st[0]-s@st)/rd)
            st=state(left)
            elapsed+=left
    return dict(Vreg=st[0],Vff=st[1],FB_end=st[0]-st[1],FB_min=low,FB_max=high,
                S_peak=peak,dump_peak_A=drop,max_ramp_mV_us=velocity*1e3,on_us=gate_on,
                stop_us=port_stop if port_stop<elapsed else -1.,
                spare_mV=1e3*(.35-max(st)),FB_spare_mV=1e3*(low+.25))
