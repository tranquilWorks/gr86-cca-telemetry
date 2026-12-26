"""Constant-on-time test of LM5168P-Q1, deliberately separate from issued LV buck.
Units V, A, us, uH, kOhm/nF except Rdc and switch resistances in ohm.
The idealized DEM zero interval treats high-Z SW as Vout, ignoring ringing.
"""
from itertools import product
from math import exp, expm1, floor, sqrt
from channels import D, MID0, MID1

BH=.356
SC=.484
IQ=.00088
BASE=23.7
RA=26.7
CA=2.4
CB=1.
L=100.
RFT=40.7
RFB=10.
C_D=46.8
RDC=.384*(1+.00393*105)
TMAX=.05


def exponents(a,b,r,q):
    # Intended type 3: SW -> R -> X, A from X to rail, B from X to FB.
    # q = RFT || RFB. A*R, B*q etc in us. Small signal FB step is
    # g*(exp(-p*t) - exp(-s*t)). Both poles are positive decay rates.
    one=1/(a*r)
    total=one+1/(a*q)+1/(b*q)
    d=one/(b*q)
    diff=sqrt(total*total-4*d)
    s=(total+diff)/2
    return d/s,s,one/diff


def ripple(e,phases):
    # phases: (us, SW level). Modal states at the start of the first pulse.
    # Propagate two low-pass states independently. Close the periodic orbit.
    p,s,g=e
    total=sum(t for t,v in phases)
    def run(k,x=0.):
        z=[]
        for t,v in phases:
            z.append(x)
            x+=(-expm1(-k*t))*(v-x)
        return x,z
    def state(k):
        at=run(k)[0]/(-expm1(-k*total))
        end,x=run(k,at)
        assert abs(end-at)<1e-11
        return x
    x,y=state(p),state(s)
    f=lambda i:g*(y[i]-x[i])
    # For each phase the derivative is a difference of two exponentials.
    # The sign cannot change twice, so endpoints suffice for monotonicity.
    def rate(i):
        t,v=phases[i]
        u,z=s*(v-y[i]),p*(v-x[i])
        return g*(u-z),g*(u*exp(-s*t)-z*exp(-p*t))
    return f(0),f(1),min(rate(0)),max(rate(1))


def current(t,h,a,b,win=1.,full=False):
    # Linear high-side ramp from a to b, then off. The upper window
    # includes complete copies plus the rightmost suffix of a rising ramp.
    assert 0<h<=t and 0<=a<=b and win>0
    q=h*(a+b)/2
    n=floor(win/t)
    z=min(h,win-n*t)
    best=(n*q+z*(b-(b-a)*z/(2*h)))/win
    if full:
        def charge(time):
            m=floor(time/t)
            x=min(h,time-m*t)
            return (m*q+x*(a+x*(b-a)/(2*h)))
        # Independent integration at all phase boundaries + 32 unrelated offsets.
        # If both ends fall within on time the window derivative is constant.
        phase=[0,h,(-win)%t,(h-win)%t]+[k*t/32 for k in range(32)]
        direct=max((charge(j+win)-charge(j))/win for j in phase)
        assert abs(direct-best)<3e-12
        assert abs(charge(3.36*t)-charge(2.36*t)-q)<3e-12
    return q/t,best


def cycle(vi,v,load,L_uH,h,k,r,on=(1.91,.74)):
    # Average voltage loss approximation. At low loads enforce DEM pulse
    # charge and use half the triangular peak as the on/off mean for losses.
    Rhi,Rlo=on[0]*k,on[1]*k
    l=(vi-v)*h/(L_uH+(Rhi+r)*h*.5)
    avg=max(load,l*.5)
    sw1,sw0=vi-avg*Rhi,-avg*Rlo
    out=v+r*avg
    if sw1<=out:
        return
    off=h*(sw1-out)/(out-sw0)
    di=h*(sw1-out)/L_uH
    hi=avg+di/2
    lo=max(0.,avg-di/2)
    t=(h+off)*avg/load
    phases=[(h,sw1),(off,sw0)]
    if t>h+off+1e-10:phases.append((t-h-off,v))
    assert abs((lo+hi)*(h+off)/2/t-load)<1e-10
    assert abs((sw1-out)*h+(sw0-out)*off)<1e-9
    return phases,t,lo,hi


def closed(vi,load,L_uH,k,r,rt,rt_err,top,bot,fb,ib,ra,ca,cb,full=False,on=(1.91,.74),timing=.4):
    # Fixed-point at constant output. Regulation is on the falling FB crossing.
    # A discrete zero-current interval can satisfy equality without a valid
    # retrigger. Such roots are diagnostic only, never a DCM stability proof.
    h=timing*rt*(1+rt_err)/vi
    q=top*bot/(top+bot)
    e=exponents(ca,cb,ra,q)
    base=fb*(top+bot)/bot+ib*top*.001
    v=base
    for j in range(31):
        x=cycle(vi,v,load,L_uH,h,k,r,on)
        if x is None:return
        ps,t,i0,i1=x
        edge,maxfb,rise,fall=ripple(e,ps)
        vm=base-edge*(top+bot)/bot
        if abs(v-vm)<2e-10:break
        v=vm
    else:
        return
    m,p=current(t,h,i0,i1,1.,full)
    regulation='CCM' if len(ps)==2 else 'DEM'
    return dict(mode=regulation,Vmid=v,Iavg=load,MHz=1/t,on_ns=h*1000,
        off_ns=(t-h)*1000,freewheel_ns=ps[1][0]*1000,
        jump_ns=(t-h-ps[1][0])*1000,high_A=i1,low_A=i0,
        peak_spare_mA=(BH-i1)*1e3,Isat_spare_mA=(.610-i1)*1e3,di=i1-i0,
        CA_min_nF=10*t/q,CA_spare_nF=ca-10*t/q,
        CB_spare_us=3*top*cb-100.,vmargin_us=(vi-v)*h/.020-ra*ca,
        fb_pp_mV=1000*(maxfb-edge),fb_edge_mV=1000*edge,
        fb_rise=micro(rise),fb_fall=micro(fall),icap_A=m,Imicro_A=p,
        cycle_mA=1000*(m+IQ),micro_mA=1000*(p+IQ),
        cycle_spare_mA=1000*(.480-m-IQ),micro_spare_mA=1000*(.480-p-IQ),
        peak_reserve_mA=1000*(.480-i1-IQ),lo_spare_V=v-MID0,hi_spare_V=MID1-v,
        frequency_room_kHz=1000*(1.-1/t),on_room_ns=1000*(h-.05),
        off_room_ns=1000*(t-h-(.25 if h<.30 else .05)))


def micro(dv):return dv*1e3


def scan(v,i,name='primary',full=False):
    # Cross low and high references, both timer extremes, losses, ripple
    # networks and L corners. Oppose divider and FB-bias at the extremes.
    rt=BASE if name!='fast timer' else 19.6
    cap=CA
    ra=RA if name!='weak injection' else 56.2
    dt=D if name=='wide timing' else .010
    elapsed=.10 if name=='wide timing' else TMAX
    for L_uH,pm,sign,k,s,b in product((L*.8*.7,1.20*L),(-elapsed,elapsed),
             (-1,1),(1,2),(-1,1),(-1,1)):
        top=RFT*(1+sign*dt)
        bot=RFB*(1-sign*dt)
        fb=1.181 if sign==-1 else 1.218
        r=.384 if k==1 else RDC
        data=closed(v,i,L_uH,k,r,rt,pm,top,bot,fb,sign,ra*(1+s*D),
                  cap*(1+s*.05),CB*(1+b*.05),full=full)
        yield data


def sweep(demands,full=False):
    for vi in (6.73210998,8.,8.8,9.2,10.,12.,16.,24.,45.2317718,60.,100.,115.):
        for label,i in demands:
            for name in ('primary','wide timing','fast timer','weak injection'):
                if name not in ('primary','wide timing') and vi not in (10.,16.,45.2317718):continue
                rows=list(scan(vi,i,name,full=full))
                sel=[r for r in rows if r is not None]
                low=lambda key:min((r[key] for r in sel),default='')
                high=lambda key:max((r[key] for r in sel),default='')
                yield dict(VIN=vi,load=label,mid_mA=1e3*i,circuit=name,tests=len(rows),
                    unregulated=len(rows)-len(sel),DEM=sum(r['mode']=='DEM' for r in sel),
                    Vmid_low=low('Vmid'),Vmid_high=high('Vmid'),
                    floor_spare_mV=1000*low('lo_spare_V') if sel else '',
                    ceiling_spare_mV=1000*low('hi_spare_V') if sel else '',
                    minMHz=low('MHz'),maxMHz=high('MHz'),Ton_min_ns=low('on_ns'),
                    Toff_min_ns=low('off_ns'),off_room_ns=low('off_room_ns'),max_idle_ns=high('jump_ns'),
                    CA_spare_nF=low('CA_spare_nF'),CB_spare_us=low('CB_spare_us'),
                    RA_CA_spare_us=low('vmargin_us'),minpp_mV=low('fb_pp_mV'),
                    maxpp_mV=high('fb_pp_mV'),fall_mV_us=high('fb_fall'),rise_mV_us=low('fb_rise'),
                    peak_A=high('high_A'),p356_spare_mA=low('peak_spare_mA'),p610_spare_mA=low('Isat_spare_mA'),
                    primary_cycle_max_mA=high('cycle_mA'),primary_micro_max_mA=high('micro_mA'),
                    cycle_spare_mA=low('cycle_spare_mA'),micro_spare_mA=low('micro_spare_mA'),
                    point_spare_mA=low('peak_reserve_mA'))


def adverse(full):
    # Intentional hostile envelope. Peak sense + nH-independent delay
    # followed by minimum possible off-time. This is not a model of
    # valley foldback. In particular it does not assume 0.34 A is a bound.
    for vi,lat,threshold in product((8.,8.8,9.2,10.,12.,16.,24.,45.2317718,60.,115.),(.1,.2),(.356,.420,.484)):
        h=BASE*1.05/(2.5*vi)
        off=.25 if h<.3 else .05
        cap=threshold+vi*lat/(L*.8*.7)
        c,u=current(h+off,h,cap,cap,1.,full=full)
        yield dict(VIN=vi,delay_ns=lat*1000,trip_A=threshold,
            at_peak_A=cap,on_ns=1000*h,min_off_ns=1000*off,
            cycle_spare_mA=(.480-c-IQ)*1e3,micro_spare_mA=(.480-u-IQ)*1e3,
            saturation_spare_mA=(.610-cap)*1000)
