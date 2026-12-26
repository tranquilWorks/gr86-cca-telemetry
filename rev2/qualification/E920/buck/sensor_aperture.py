"""U1401 converter input charge over a complete cycle and any one microsecond.

Triangular CCM and three loss allocations are analytical sensitivity models.
The waveform is locally periodic. A measured, nonperiodic start is mandatory.
"""
from itertools import product
from math import floor,isfinite,isclose
from pathlib import Path
import sys,csv
from inlet import HERE,require
from run_filter import consume
import input_oil as plant


def integral(freq,duty,load,g,dc,w):
    # Current during the on interval is load + 2*g/f*(x-D/2).
    # Integrate the n full periods plus whichever terminal fraction of
    # the positive ramp fits in the remaining part of a one-us aperture.
    start=duty-w
    charge=dc
    for i in range(4):
        a=max(0.,start-i)
        b=min(duty,start+freq-i)
        if b>a:
            charge+=(b-a)*(load+g*(a+b-duty)/freq)/freq
    return charge


def window(duty,load,g,dc):
    # 2.1...2.7 MHz and 1 us ⇒ two complete cycles. Below the breakpoint
    # f = 2 + D, q = dc + load*(1-(2-2D)/f)
    # + g*(-1+(D+4)/f-(2D+4)/f²). Above it q is decreasing.
    # For discontinuous supply current, residual width w (in us)
    # is bounded by max(0,1-(3-D)x) and min(Dx,1-2x) for x=1/f.
    # Select the latest w on the increasing ramp. Negative instantaneous
    # current permits stopping before w=max. The stationary free optimum
    # w=(I+gDx)/(2g) must also be compared. Each branch is a
    # quadratic in x, so use all intersections and stationary points.
    lines=[(0.,0.),(1.,duty-3.),(0.,duty),(1.,-2.)]
    if g>0.:lines.append((load/(2.*g),duty*.5))
    xs=[1./2.1,1./2.7]
    for i,(a,b)in enumerate(lines):
        for A,B in lines[:i]:
            if b!=B:xs.append((A-a)/(b-B))
        linear=2*load*duty+b*load+a*g*duty-2*a*b*g
        quadratic=g*b*(duty-b)
        if quadratic<0.:xs.append(-linear/(2*quadratic))
    def moved(x):
        w=min(1.-2.*x,duty*x)
        if g>0.:
            w=max(1.-(3.-duty)*x,0.,min(w,.5*(load/g+duty*x)))
        return dc+2.*load*duty*x+w*(load+g*(duty*x-w)),1./x,w/x
    peak,f,w=max(moved(x) for x in xs if 1./2.7<=x<=1./2.1)
    part=integral(f,duty,load,g,dc,w)
    mean=dc+duty*load
    require(abs(part-peak)<1.e-10 and peak+1.e-10>=mean,'window integral')
    return mean,peak,f,part


def draw(vin,volts,load,eff,L,rule):
    direct=.005
    ratio=volts/vin
    duty=ratio/eff if rule=='duty'else ratio
    mean=load*ratio/eff
    if duty<1.:
        current=load if rule!='pulsed' else load/eff
        dc=direct+mean-current*duty
        g=(vin-volts)/(2.*L)
        cycle,peak,rate,independent=window(duty,current,g,dc)
        high=dc+current+duty*g/rate
        mode='buck'
    else:
        mode='boost'
        duty=1.-1./duty
        cycle=direct+mean
        rate=2.4
        ramp=vin*duty/(L*rate)
        peak=cycle+.5*ramp*.4*.6/rate
        high=cycle+.5*ramp
        # Homogeneous linear sides imply a uniform spread of current.
        # The largest 40% of a period centered on its crest has this mean.
        independent=(2.*cycle+.4*(high-.20*ramp))/rate
    require(abs(cycle-direct-mean)<1.e-10 and
            abs(peak-independent)<1.e-10,'power accounting')
    return dict(cycle_A=cycle,sliding_A=peak,checked_A=independent,hz_MHz=rate,
          converter_peak_A=high,duty=duty,mode=mode,cycle_spare_mA=1000*(.480-cycle),
          sliding_spare_mA=1000*(.480-peak),within=max(cycle,peak)<=.480)


def peak(C,ff,pre,T,eff=.70,L=.70,rule='duty',port=3.90,x=4.65):
    # A directly precharged C1409 and VREG at the same voltage also
    # cover zero FB on engagement. The passive off trajectory is separate.
    delta=.0025
    t,p=plant.simulated(C,ff,0.,T,.808,level=0. if pre==0. else 1.,load=.0,
                         eta=eff,drift=delta,state=(pre,pre))
    def at(u):
        ix,v,fb,dv=p(u)
        sink=C*dv+fb/(1014.*(1.-delta))+.00000015+.00207+(.085 if v>=port else 0.)
        q=draw(x,v,sink,eff,L,rule)
        return dict(u_us=u,V=v,feedback=fb,dV_us=dv,output_A=sink,**q)
    # Retain both sides of the slope break and explicitly find a port edge.
    times={T,T+.00001}
    for z in (port,x,x*eff):
        lo=0.
        hi=13000.
        if p(hi)[1]<z:continue
        for _ in range(46):
            m=(lo+hi)*.5
            if p(m)[1]<z:lo=m
            else:hi=m
        times.update((lo,hi))
    # Extra samples do not imply a timing guarantee for the physical IC.
    for n in range(1,49):
        times.add(T*n/48.)
        times.add(T+ff*5350.*n/12.)
    hit=max((at(z)for z in sorted(times)),key=lambda r:r['sliding_A'])
    return dict(C_uF=C,Cff_nF=round(ff*1000.,3),residual_V=pre,ramp_us=T,
         efficiency=eff,L_uH=L,allocation=rule,port_V=port,X_V=x,**hit)


RULES=('duty','constant','pulsed')
FIT=(.2068,.22,.2332)
# Compare a single tighter 220, parallel 220+18 and 220+47 ±2% installed.
OPTIONS=(.2156,.2244,.23324,.24276,.26166,.27234)


def histories():
    for c,b0,t,e,l,allocation in product((49.528,125.,145.,149.,172.802,173.,209.5),
               (0.,.35),(400.,600.,850.,1600.),(.70,.80,.85,.90),(.70,1.20),RULES):
        for ff in FIT:
            yield peak(c,ff,b0,t,e,l,allocation)
    for ff,b0,e,l,allocation in product(OPTIONS,(0.,.35),(.70,.80,.85),(.70,1.20),RULES):
        yield peak(173.,ff,b0,400.,e,l,allocation)


def conduction(hit,k=1.,rd_wire=.03):
    # TI table values at 5 V, with scaled-FET pressures and a separate
    # winding + board debit. Buck output supplied continuously through
    # the boost high side. This is a mode-level loss check only.
    vin=hit['X_V']
    vo=hit['V']
    io=hit['output_A']
    r_hi=k*.08
    r_lo=k*.16
    r_pass=k*.07+rd_wire
    d=(vo+io*(r_lo+r_pass))/(vin+io*(r_lo-r_hi))
    require(0.<d<1.,'buck stage required')
    ripple=(vin-vo)/(2.*hit['L_uH'])
    cycle,m,hz,q=window(d,io,ripple,.005)
    # A full additional positive packet once per switching cycle:
    # charge three events to 1 us even if the third landed partly outside.
    ns=1000*vin*(.480-m)/3.
    cy=1000*vin*(.480-cycle)/2.7
    return dict(scale=k,winding_path=rd_wire,ratio=d,rate=hz,
                unmodeled_nJ=min(ns,cy),window_nJ=ns,period_nJ=cy,
                base_A=m,cycle_A=cycle,clip_A=q,
                rise_budget_ns=2.*ns/(vin*io))


def loss():
    for c,ff,b0,l in product((145.,172.802,173.),FIT+OPTIONS,(0.,.35),(.7,1.20)):
        z=peak(c,ff,b0,400.,.70,l,'pulsed')
        require(abs(z['u_us']-400.)<.001,'400 us corner')
        for k in (.625,1.,1.25,1.5):
            g=conduction(z,k)
            yield dict(C_uF=c,ff_nF=round(1000.*ff,3),pre_V=b0,L=l,vo=z['V'],io=z['output_A'],
                       **g,at_20nJ_A=g['base_A']+.060/z['X_V'],
                       at_50nJ_A=g['base_A']+.150/z['X_V'],at_100nJ_A=g['base_A']+.300/z['X_V'])


def discharge():
    for r,c,ff,start,p,td,dx in product((18.4,20.5,22.5,23.5,24.),(49.528,172.802),
                 FIT+OPTIONS,(0.,300.),(0.,.085),(0.,100.),(-.0025,.0025)):
        lo,v,q=plant.bleed(r,c,ff,11000.,start,6000.,p,tripDelay=td,drift=dx)
        yield dict(ohm=r,C_uF=c,Cff_nF=round(1000.*ff,3),start=start,port_A=p,delay_us=td,drift=dx,
               lowest_V=lo,FB_reserve_mV=1000*(lo+.25),FB_abs_mV=1000*(lo+.30),
               Vout=v,Vff=q,residual_mV=1.e3*(.35-v),within=lo>-.25 and 0<=v<.35)


def check(update=False):
    # This is a falsification screen. A locally periodic waveform is not
    # a bound on arbitrary discontinuous turn-on or cycle skips.
    events=list(histories())
    require(len(events)==4248,'aperture cases')
    require(all(isfinite(q['sliding_A'])and
            abs(q['sliding_A']-q['checked_A'])<1.e-9 and
            q['mode']in ('buck','boost') and 2.1-1.e-9<=q['hz_MHz']<=2.7+1.e-9 and
            q['within']==(min(q['cycle_spare_mA'],q['sliding_spare_mA'])>=0.)for q in events),
            'aperture classifications')
    ref=[q for q in events if q['C_uF']==173. and q['Cff_nF']==206.8 and
              q['ramp_us']==400. and q['residual_V']==.35 and q['L_uH']==.70 and
              q['efficiency']==.70]
    require(len(ref)==3 and all(q['cycle_A']<.480 and q['sliding_A']>.55 and
            q['mode']=='buck' for q in ref),'lost adverse aperture')
    require(any(q['within']and q['C_uF']==173. and q['Cff_nF']==220.
            and q['residual_V']==.35 for q in events),'lost conforming example')
    alt=list(discharge())
    require(len(alt)==1440 and all(q['within']for q in alt if q['ohm']in(18.4,22.5)and
            q['Cff_nF']in(206.8,233.2))and
            any(q['lowest_V']<-.25 and q['Cff_nF']==272.34 and q['ohm']==18.4 for q in alt)
            and any(q['residual_mV']<0. and q['ohm']==24. for q in alt),'bleed controls')
    curves=list(loss())
    require(len(curves)==432 and any(q['at_50nJ_A']>.48 for q in curves) and
            any(q['at_100nJ_A']<.48 for q in curves),'edge energy stress')
    consume('aperture',events,update)
    consume('aperture-loss',curves,update)
    consume('aperture-bleed',alt,update)
    print('Excitation converter',len(events),'waveform alternatives,',
            sum(not q['within']for q in events),'outliers, physical gate remains')


if __name__=='__main__':
    require(sys.argv[1:]in([],['--write']),'command')
    check('--write'in sys.argv)
