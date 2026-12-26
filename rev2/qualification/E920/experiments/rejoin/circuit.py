"""Unpopulated supervisors, independent endpoint error directions."""
from dataclasses import dataclass, replace
from math import exp,expm1,log,log1p
from itertools import product

F1=150.+10.+4.46642144*31.41125+1.006+560.+.5+14.78+5.+28.010+.020+10.
# Rpack = (R, installed fractional bound). Installed bounds include leads.
# R156+R822 is one series leg, with no active element at their junction.
MODELS={
    'E4080':(.768,.007,.008,((10000.,.005),),((2000.,.005),(150.,.05)),1.5,.250,30.),
    'E4080_wide':(.768,.007,.008,((10000.,.010),),((2000.,.010),(150.,.090)),1.5,.250,30.),
    'E4080_800':(.800,.007,.008,((10000.,.005),),((2000.,.005),(150.,.05)),1.5,.250,30.),
    'E4080_1050':(.768,.007,.008,((4990.,.005),),((1050.,.0125),),1.5,.250,30.),
    'E4080_2200':(.768,.007,.008,((10000.,.005),),((2200.,.0125),),1.5,.250,30.),
    'E4080_120':(.768,.007,.008,((10000.,.005),),((2000.,.005),(120.,.05)),1.5,.250,30.),
    'E4080_120W':(.768,.007,.008,((10000.,.010),),((2000.,.010),(120.,.090)),1.5,.250,30.),
    'E4080_100':(.768,.007,.008,((10000.,.005),),((2000.,.005),(100.,.05)),1.5,.250,30.),
    'E4080_120H':(.800,.007,.008,((10000.,.005),),((2000.,.005),(120.,.05)),1.5,.250,30.),
    'EG01':(.405,.02,.025,((19100.,.005),),((2000.,.005),),.025,.40,50.),
}
def leg(parts,pol):
    return sum(r*(1.+pol*d) for r,d in parts)

def sense(model,pol,od=.05,line=.020,pickup=.005,current=None):
    """Oppose leakage and R errors against recognition on each edge."""
    base,e,h,a,b,maxbias,vol,pd=MODELS[model]
    top=leg(a,pol)
    bottom=leg(b,-pol)
    ratio=1.+top/bottom
    v=base*(1.+pol*e)
    isense=maxbias if current is None else current
    guard=pol*(line+ratio*pickup+1.e-6*isense*top)
    fall=v*ratio+guard
    trigger=v*(1.-od)*ratio+guard
    rise=v*ratio*(1.+(h if pol>0 else (0 if model=='EG01' else .003)))+guard
    # 1n5 C132 ±2%, optional 20pF stray. Resistances in ohm, tau us.
    tau=top/ratio*1.55e-3
    start=tau*log(4.65/(4.65-rise)) if rise<4.65 else 1.e9
    return dict(k=ratio,trip_V=trigger,low_V=fall,rise_V=rise,tauSense_us=tau,
                settle_us=start,steady_uA=5.10e6/(leg(a,-1)+leg(b,-1))+isense,
                holdLow_V=vol+.020,spec_delay_us=pd)

def diff(positive,drive=.010,ground=.020,noise=.005,leak_nA=25.,r10=.00235,r33=.003125):
    """Bounds for the independent comparator. Rising Y relative to X."""
    p=positive
    # + input X/1.3012, − input Y/1.3162. Oppose all endpoint errors.
    tx=10000*(1-p*r10)
    bx=33200*(1+p*r33)
    ty=10499*(1+p*r10)
    by=33200*(1-p*r33)
    kx=bx/(bx+tx)
    ky=by/(by+ty)
    ve=noise+leak_nA*1.e-9*(tx*kx+ty*ky)
    vx=(kx-ky)/ky
    delta=(drive+p*(ve+ground*ky))/ky
    return vx,delta

def delay(cap=.47,stray=.020,leak_nA=0.,start_V=0.,pct=.02):
    """CT in nF, reset delay in us. Only valid for a recognized external C."""
    lo=cap*(1.-pct)
    hi=cap*(1.+pct)+stray
    return (
      300.+1000.*lo*min(2.7427,1000.*max(0.,1.133-start_V)/(413.+leak_nA)),
      700.+1000.*hi*max(3.4636,1000.*1.167/(337.-leak_nA)))

def resistor(model,pol):
    return ((100000*(1.+pol*.0125),33200*(1.-pol*.0125))
            if model=='EG01' else (10000*(1.+pol*.005),2870*(1.-pol*.005)))

def load(model,pol,c_pf=50.):
    a,b=resistor(model,pol)
    isEG=model=='EG01'
    volt=.4 if isEG else .25
    leak=.40e-6
    g=1./a+1./b
    tau=c_pf*1.e-6/g
    y=(4.65/a-leak)/g
    t=-tau*log1p(-.770/y) if y>.770 else 1.e9
    return dict(top=a,bottom=b,tauEN_us=tau,tEN_us=t,minimum_high_V=y-.020,
        floatPOR_V=(1.70/a+leak)/g+.02,clamped_V=volt+.040,
        OD1V7_uA=1.e6*((1.70+.020)/a+leak),
        OD2V_uA=1.e6*((2.+.020)/a+leak),
        OD5V1_uA=1.e6*((5.10+.020)/a+leak))

