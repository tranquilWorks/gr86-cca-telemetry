"""Timing screen independent of the sampled buck model.

Use a finite sink approximation on U123, an explicit two-pole settle time
after its .25 V plateau, and receiver pin times separately. A hold interval
that ends sooner than this construction requires a measured pulse response.
"""
from itertools import product
from math import sqrt,exp,log
from controller import require
from network import G
from sensing import solve

def rc(a,b,r,cb,cw):
    R=a*b/(a+b)
    t=(R*cb+(R+r)*cw)*1e-6
    k=R*cb*r*cw*1.e-12
    y=(t+sqrt(t*t-4.*k))/2.
    x=k/y
    def late(u):
        return (y*exp(-u/y)-x*exp(-u/x))/(y-x)
    return R,t,x,y,late

def timings():
    for r,v,sink,cp,charge in product((10000.,22600.,53600.),(7.,8.,16.,25.6,30.),(.003,.005),
                                         (25.,50.),(1.,10.)):
        ia=50.e-9*charge
        ib=25.e-9*charge
        sign=[]
        for sa,sb,sr in product(G,repeat=3):
            a=16000.*(1+.00235*sa)+.05*sa
            b=3090.*(1+.0125*sb)+.05*sb
            d=r*(1+(.005 if r==10000. else .0125)*sr)
            ratio=b/(a+b)
            R,t,x,y,late=rc(a,b,d,cp,cp)
            error=R*(ia+ib)+ia*d
            # Position the local rising source above the highest early
            # warning release. Use a separately fixed .25 V off level.
            watchhigh=(3.46*ratio-error)-.439
            # The bias source may be higher than the instantaneous line if
            # C133 retained charge. Bound the released node through R132.
            g=10000.*(1-.0024)
            hold=1./(a+b)+1./g
            v0=(v/g+.375e-6+ratio*(ia+ib))/hold
            high=ratio*v0+error
            low=ratio*.25+error
            if high<=.352:slow=0.
            else:
                slow=solve(
                            lambda u:(high-low)*(1.-late(u)),high-.352,50.*y)
            require(slow>=0. and low<.352,'turn-off reachable')
            if watchhigh<=0.:rise=-1.
            else:rise=solve(lambda u:(watchhigh+.439+error)*(1.-late(u)),.439+error,50.*y)
            # Q121/C135 and both sense branches are deliberately charged in
            # full before settling the tap again under the plateau command.
            cap=(2200.*1.06+150.*1.06+250.+2.*cp)*1.e-6
            head=sink-.375e-6-ia-ib
            deficit=g*head-v
            slew=g*cap*log((v0+deficit)/(.25+deficit)) if (.25+deficit)>0. else -1.
            # This second expression credits current through the full
            # ground return and is a cross-check, not the conservative gate.
            sink2=(sink-.375e-6-ia-ib-v/g)/hold
            alt=cap/hold*log((v0+sink2)/(.25+sink2)) if (.25+sink2)>0. else -1.
            high_i=(5.18+.060)/45000.+1.5e-6
            mr=(5.18+.060-.28)*100.e-6/(.003-high_i)
            d2=(5.18+.060-.28)*50.e-6/(.003-high_i)
            sign.append(dict(Rtop=a,Rbottom=b,R142=d,pin_mV=1e3*error,source=R+d,
               RELEASEx_V=v0,highV=high,lowV=low,rise_mV=watchhigh*1000.,trip_margin_mV=(.352-low)*1e3,
               slow_us=y,fast_us=x,RC_us=slow,bareLag_us=t,rise_us=rise,slew_us=slew,other_slew_us=alt,
               spill=mr,full_us=slew+slow+mr if slew>=0. else -1.,
               fitted_us=slew+slow+d2 if slew>=0. else -1.))
        mx=lambda k:max(a[k]for a in sign)
        mn=lambda k:min(a[k]for a in sign)
        valid=mn('full_us')>=0.
        bar=mx('full_us')
        yield dict(series=r,bias_V=v,sink_mA=1000.*sink,cap_each_pF=cp,probe_nA=ia*1.e9,
                   signs=len(sign),upper_V=mx('RELEASEx_V'),pin_high_V=mx('highV'),pin_error_mV=mx('pin_mV'),
                   release_rise_mV=mn('rise_mV'),trip_margin_mV=mn('trip_margin_mV'),
                   latest_rise_us=mx('rise_us')if mn('rise_us')>=0. else '',
                   pole_us=mx('slow_us'),fast_us=mx('fast_us'),RC_1_us=mx('bareLag_us'),
                   after_release_low_us=mx('RC_us'),slew_us=mx('slew_us')if valid else '',
                   shunted_slew_us=mx('other_slew_us')if mn('other_slew_us')>=0. else '',
                   MR_discharge_us=mx('spill'),excl_U156_us=bar if valid else '',
                   excl_U156_50pF_us=mx('fitted_us')if valid else '',
                   hold_nominal_us=bar+20.+1. if valid else '',hold_heavy_us=bar+100.+1. if valid else '',
                   clamp_heavy_us=bar+100.+10. if valid else '')

