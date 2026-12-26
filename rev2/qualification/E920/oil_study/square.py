"""Conditional low-voltage CCM screen for the 256 U1401 launch."""
from math import exp,expm1,floor,sqrt
from itertools import product
from oil_launch import BIAS,PORT,LOCAL,REFERENCE,QIN,network
from bleed import bisection

H0,H1,B0=network(2,2)
B1=2028.6-B0
V0=4.65
V1=5.10

def triangular(I,D,c):
    # Complete 2 periods in 1 us, then take an interval of length r/f.
    # It covers either the entire high-side pulse or its rising end.
    def peak(f):
        r=min(D,f-2.)
        return I*(2.*D+r)/f+c*r*(D-r)/f**2,f
    candidates=[2.1,2.7]
    if 2.1<=2.+D<=2.7:candidates.append(2.+D)
    den=c*(D+4.)-2.*I*(1.-D)
    if den>0:
        f=4.*c*(D+2.)/den
        if 2.1<f<min(2.+D,2.7):candidates.append(f)
    return max(map(peak,candidates))

def feedback(begin,bottom,top,c0,c1,T,V):
    # Upper on feedback voltage as a function of Vout for slope <=s,
    # w=Vout-FB nonnegative when tracking starts. To minimize w at a
    # given f use the latest permitted tracking origin f0 and the
    # smallest prior ramp integral, maximum tau, minimum k, adverse Ib.
    s=REFERENCE/T
    tau=top*c1
    k=H0/B1
    def w(f):
        if f<begin:return -top*BIAS
        t=(f-begin)/s
        z=exp(-t/tau)
        return k*(f-begin*z-s*tau*(-expm1(-t/tau)))-top*BIAS
    f=bisection(0.,REFERENCE,lambda a:a+w(a)>V)
    # w'<=k since f0<=s*tau. Thus (f/B-w/H+I) is nondecreasing.
    assert begin<=s*tau
    # If w is negative, a smaller resistance maximizes -w/H.
    return f,s+(f/bottom-min(w(f)/top,w(f)/H0)+BIAS)/c0

def stage(initial,C,T,threshold,cf,ripple,diode,early):
    c1=cf+.000825
    f,slope=feedback(initial,B0,H1,cf,c1,T,threshold)
    I=C*slope+LOCAL+f/B0+BIAS+(PORT if early else 0.)
    # For positive CCM, use the fixed-R triangle drops. Duty increases
    # with Vout, I, either diode drop and Rw. Input HS is <=80mOhm,
    # at assumed minimum Vin, both diodes conduct on the low side and
    # only the output diode conducts during on-time.
    D=(threshold+.030*I+2.*diode)/(V0+diode-.080*I)
    # For r<=D, the additional ripple term c*r*(D-r)/f^2 at fixed r
    # increases with D when c=K*(1-D) because
    # 2*I*f+K*r*(1-2*D+r)>0. For r>=D, total charge increases with D.
    scale=(V1+diode)/(2*ripple)
    assert 2.*I*2.1>scale*max(0.,2.*D-1.)**2/4. and D<.65
    avg,freq=triangular(I,D,scale*(1.-D))
    # A DCM cycle starting from zero has positive charge <=
    # (Vin+Vf)*D^2*(1-D)/(2*f^2*L), since its pulse occupies at most
    # D/f us. Three such complete pulses bound the 1 us partial sum.
    dcm=3.*scale*D*D*(1.-D)/2.1**2
    peak=QIN+.060/V0+max(avg,dcm)
    return dict(fb_V=f,slew_mV_us=1e3*slope,peak_A=I,max_duty=D,
          frequency_MHz=freq,input_A=I*D+QIN+.0027*20./V0,
          CCM_A=QIN+.060/V0+avg,DCM_A=QIN+.060/V0+dcm,
          upper_A=peak,spare_mA=1.e3*(.48-peak),Cff_low_uF=cf,Cff_high_uF=c1)

def sweeps(emit):
    rows=[]
    for cap,t,pre,limit,ell,vf,early in product(
            (133.2,147.5,172.802),(400.,600.),(0.,.037,.35),
            (1.2,),(1.2,.7),(.5,.6,.7,.8,1.),(False,True)):
        rr=[stage(pre,cap,t,limit,.2068+.000825*i,ell,vf,early) for i in range(32)]
        r=max(rr,key=lambda z:z['upper_A'])
        rows.append(dict(C_uF=cap,FB_ramp_us=t,FB_initial_V=pre,until_V=limit,L_uH=ell,
                         diode_V=vf,early_85_mA=early,**r))
    emit('diode-range',rows)
    return rows
