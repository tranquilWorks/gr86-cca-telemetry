"""Sensitivity of post-interruption recovery to effective and differential C."""
import csv
from itertools import product
from math import exp
from pathlib import Path

import numpy as np

from retention import check

HERE=Path(__file__).resolve().parent
X=np.array([92.194,103.73,115.26,126.79])
Y=np.array([150.18,142.36,134.90,126.71])


def polynomial(control):
    a,b,c,d=control
    return np.polynomial.Polynomial([a,3*(b-a),3*(a-2*b+c),d-3*c+3*b-a])


# X and Y are the cubic control points of the initial portion of the
# supplier's bias graph. Only the first segment is needed (0 to 3.78 V).
voltage=(polynomial(X)-X[0])*25./(265.17-X[0])
cap=4.7*(1.+(polynomial(Y)-Y[0])/(Y[0]-70.358))
charge=(cap*voltage.deriv()).integ()


def inverse(v):
    lo,hi=0.,1.
    check(0<=v<=voltage(1.),'bias graph range')
    for _ in range(56):
        mid=.5*(lo+hi)
        if voltage(mid)<v:lo=mid
        else:hi=mid
    return (lo+hi)*.5


def curves():
    for v in (0.,.1,1.,2.,3.,3.08,3.20,3.30,3.41,3.42,3.50,3.6,3.74,3.78):
        t=inverse(v)
        q=charge(t)
        check(abs(voltage(t)-v)<1e-12,'bias inverse')
        yield dict(V=v,graph_delta_pct=100*(cap(t)/4.7-1),differential_uF=cap(t),
                   plus10_temp15_uF=cap(t)*1.10*1.15,minus10_temp15_age10_uF=cap(t)*.90*.85*.90,
                   q_from_empty_uC=q,mean_from_empty_uF=(q/v if v else 4.7),
                   q_to_3V78_uC=charge(inverse(3.78))-q)


def nonlinear(interval,start,r,scale,order):
    # With C measured in uF, integrate the discharge equation to time in us.
    nodes,w=np.polynomial.legendre.leggauss(order)
    a,b=0.,inverse(start)
    top=b
    for _ in range(40):
        t=(a+b)/2.
        x=t+(1+nodes)*(top-t)/2.
        elapsed=scale*(top-t)*.5*(w@(cap(x)*voltage.deriv()(x)/(voltage(x)/r+.000010)))
        if elapsed>interval:a=t
        else:b=t
    bottom=(a+b)/2
    check(abs(elapsed-interval)<1.e-6,'nonlinear recovery interval')
    return voltage(bottom),scale*(charge(inverse(3.78))-charge(bottom))


def histories():
    for r,pre,time in product((163.8,171.,189.),(3.42,3.58,3.68,3.74,3.78),
                                (.4,8.4,10.4,13.4,15.4,25.,25.4,50.,100.,525.)):
        # Oppose residuals in two 0.2 ohm allowances at 3.83/R. Include the
        # 10 uA aggregate disabled debit, including the 1M R414 and fixtures.
        initial=pre-.4*3.83/r
        def bottom(c):
            return max(0.,(initial+.000010*r)*exp(-time/(r*c))-.000010*r)
        bound=(3.78-initial)
        def debit(c):
            # Upper bound assuming C_d <= c between initial and target.
            # Loss while coasting can be charged directly as Imax * dt.
            return min(27.72,bound*c+(pre/r+.000010)*time)
        v,q=nonlinear(time,initial,r,1.10*1.15,16)
        v2,q2=nonlinear(time,initial,r,1.10*1.15,24)
        check(max(abs(v-v2),abs(q-q2))<1.e-7,'quadrature')
        check(v>=bottom(1.50)-1e-6 and q<debit(5.148)+1.e-6,'conditional C model')
        yield dict(R413_ohm=r,prior_V=pre,gap_and_lag_us=time,initial_V=initial,
                   floor_at_1p5_V=bottom(1.50),ceiling_at_7p332_V=bottom(7.332),
                   sameC_7p332_uC=7.332*(3.78-bottom(7.332)),
                   sameC_5p148_uC=5.148*(3.78-bottom(5.148)),
                   nonlinear_voltage_V=v,nonlinear_uC=q,
                   debit_5p148_uC=debit(5.148),debit_7p332_uC=debit(7.332),
                   resolved_upper5_uC=5.148*(3.78-bottom(1.50)),
                   over_25us=time>25.)


def ceramics():
    with (HERE.parent/'bias-HOLD.csv').open() as f:
        bank=[r for r in csv.DictReader(f) if r['MPN']=='MCAST32MSB7226KPNA01'
              and float(r['V'])==5.1 and 1.e3<=float(r['Hz'])<=1.e5]
    # Lock engineering stresses to the model used in the parent study.
    series={-55:8.89,-40:9.25,0:10.,25:10.45,60:10.35,85:10.,125:9.87}
    for temp,guard in series.items():
        rows=[r for r in bank if float(r['degC'])==temp]
        item=min(rows,key=lambda r:float(r['series_uF']))
        typical=float(item['series_uF'])
        low=typical*.90*.90
        check(0.<=low-guard<.015,'combined temperature model')
        yield dict(kind='TYSPYCE',Celsius=temp,V=5.1,Hz=item['Hz'],n=len(rows),
                   nominal_uF=typical,multiplier=.90*.90,trend_uF=low,screen_uF=guard)
    for v,y in ((3.4,153.86),(4.6,137.25),(4.8,134.63),(5.,132.03),(5.2,129.49)):
        c=22.*(1.+(y-164.81)/(164.81-37.015))
        factor=.90*.85*.90
        yield dict(kind='older MCAST graph',Celsius=25,V=v,Hz='',n=1,nominal_uF=c,
                   multiplier=factor,trend_uF=c*factor,screen_uF=10.95 if v==5.2 else '')
    for v,bias,floor in ((4.8,-.19470,''),(5.2,-.23422,9.71)):
        factor=.90*.85*.90*.83726
        c=22.*(1.+bias)
        if floor:check(c*factor>floor,'TY-Compas pressure')
        yield dict(kind='TY-Compas separable',Celsius='',V=v,Hz='',n=1,
                   nominal_uF=c,multiplier=factor,trend_uF=c*factor,screen_uF=floor)
