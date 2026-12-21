"""Stationary Q121 extinction and U123 release tests independent of the switched code."""
from itertools import product
from math import sqrt
from pathlib import Path
import sys
from inlet import write,require
from input_check import get
from protection import dc
from input_pair import spread

# R133, R134, R135, R132, R125, R126 and R139, in that order.
STACKS={
    'selected43':(spread(),.00425,.040,.0024,.007,.040,.040),
    'abuseKOA':(spread(.0045),.00425,.040,.0024,.007,.040,.040),
    'highKOA':(spread(.0035),.00425,.040,.0024,.007,.040,.040),
    'selected43_8k':(spread(),.0022,.040,.0024,.007,.040,.040),
    'extra100':(spread(),.00425,.040,.0024,.007,.040,.040),
    'extra500':(spread(),.00425,.040,.0024,.007,.040,.040),
    'nominal':(0.,0.,0.,0.,0.,0.,0.),
    'installed':(.005,.005,.020,.005,.005,.040,.025),
    'retainedR132':(.005,.005,.040,.005,.007,.040,.040),
    'product225k':(.005,.005,.040,.0024,.00463,.040,.040),
    'selected178':(.010,.005,.040,.0024,.007,.040,.040),
    'fitted':(.005,.005,.040,.0024,.007,.040,.040),
    'independent':(.010,.010,.040,.010,.010,.040,.040),
    'combined':(.02225,.024125,.0525,.024125,.024125,.040,.045)
}


def devices(r125,name,r133):
    nominal=(r133,11000.,1500000.,10000.,r125,2000.,4700.)
    extra=0.
    if name in ('selected43','abuseKOA','highKOA','selected43_8k','extra100','extra500'):
        nominal=(43200.,2870.,20.e6,10000.,r125,2000.,4700.)
        extra={'extra100':100,'extra500':500}.get(name,25)*1.e-9
    for signs in product((-1,1),repeat=10):
        values=[v*(1+tol*s)for v,tol,s in zip(nominal,STACKS[name],signs)]
        bias=((25e-9+extra)*signs[7],.2e-6*signs[8],(350e-9+extra)*signs[9],12.e-6 if signs[9]>0 else 0.)
        yield values,bias


def thresholds(r125,name,r133=None):
    # In the service region D122 is cut off. The release and sense
    # nodes are affine in line voltage. Invert both, signed.
    if r133 is None:r133=178000. if name=='selected178'else 180000.
    for values,bias in devices(r125,name,r133):
        _,a,b,_=dc(6.,30.,values,bias)
        _,x,y,_=dc(8.,30.,values,bias)
        ma=(x-a)/2.
        mb=(y-b)/2.
        require(ma>0. and mb>0.,'gate response')
        for threshold in (.397,.403):
            drop=6.+(threshold-b)/mb
            yield dict(R125_nominal=r125,spread=name,threshold=threshold,
                R133=values[0],R134=values[1],R135=values[2],R132=values[3],R125=values[4],
                R126=values[5],R139=values[6],IN_nA=bias[0]*1.e9,EN_nA=bias[1]*1.e9,
                OUT_nA=bias[2]*1.e9,bias_uA=bias[3]*1.e6,drop=drop,
                intercept=a,gradient=ma,release_at_drop=a+(drop-6.)*ma)


def invert(d,en,vt,kp,delta):
    # With the full threshold bound at 1 mA, no subthreshold or
    # transconductance benefit is assumed. A second independent check
    # uses the same 1 mA calibration as the nonlinear transistor test.
    current=(en+delta)/d['R126']+d['EN_nA']*1.e-9
    require(0<current<.001,'follower current span')
    channel=vt
    if kp:
        channel+=sqrt(2.*current/kp)-sqrt(.002/kp)+2.*current
    return 6.+(channel+en+delta-d['intercept'])/d['gradient']


def adverse():
    for r125,name in product((18000.,18200.,18700.,19100.),STACKS):
        corners=list(thresholds(r125,name))
        require(len(corners)==2048,'dc signs')
        high=max(corners,key=lambda q:q['drop'])
        for en,vt,kp,err in product((1.10,1.25),(2.,2.4),(0.,.04,.10),(0.,.010,.030)):
            q=max(corners,key=lambda t:invert(t,en,vt,kp,err))
            value=invert(q,en,vt,kp,err)
            yield dict(**q,EN_floor=en,Vgs_1mA=vt,KP=kp,EN_pad_delta_mV=err*1.e3,
                       maximum_U123_trip=high['drop'],earliest_follower_V=value,
                       early_cut_V=max(high['drop'],value),
                       driver='U123' if high['drop']>=value else 'Q121')


def stationary(folder,q):
    pulses=get('ripple',folder,'watch-')
    levels=get('levels',folder,'watch-')
    # Use the adverse loaded ripple direction separately from the DC
    # pickoff separation. Retain the whole comparator-delay allowance
    # for the dynamic study. Do not infer a delay from this static case.
    def maximum(values,key):
        return max(float(r[key])for r in pulses if float(r['VIN'])in values)*.001
    late=maximum((6.,6.55,6.69,6.77575,6.81,7.),'lag_mV')
    early=maximum((8.,),'lead_mV')
    # Reserve the complete signed upper bound from the termination study.
    late=max(late,.040)
    early=max(early,.042)
    for design,age,offset in product(('prior','candidate'),(1000.,2000.,3000.,3500.,4500.),(5.,10.)):
        refs={float(r['logic_V']):r for r in levels if r['network']==design and
              float(r['age_ppm'])==age and float(r['offset_mV'])==offset}
        low=late if design=='candidate'else .035
        high=early if design=='candidate'else .035
        for index,a in enumerate(q):
            if a['KP']!=0 and (a['spread'] not in ('installed','fitted','selected178','selected43','selected43_8k') or a['Vgs_1mA']!=2.4):continue
            worst=a['early_cut_V']
            nominal=float(refs[3.11605]['OD_low_V'])
            at3=float(refs[3.]['OD_low_V'])
            slope=(nominal-at3)/.11605
            upper=float(refs[3.46]['high_V'])
            yield dict(network=design,leg_age_ppm=age,offset_mV=offset,dc_case=index,
                 R125=a['R125_nominal'],spread=a['spread'],Vgs=a['Vgs_1mA'],EN_floor=a['EN_floor'],
                 KP=a['KP'],EN_pad_delta_mV=a['EN_pad_delta_mV'],driver=a['driver'],cut_V=worst,
                 DC_tap_mV=8.,PWM_lag_mV=low*1.e3,PWM_lead_mV=high*1.e3,warning_OD_V=nominal,
                 at_3V_OD_V=at3,high_warning_V=upper,
                 low_spare_mV=(nominal-low-.008-worst)*1.e3,
                 low_3V_spare_mV=(at3-low-.008-worst)*1.e3,
                 high_spare_mV=(8.-upper-.008-high)*1.e3,
                 min_logic_V=3.+(low+.008+worst-at3)/slope)


def main(folder):
    corners=list(adverse())
    q=list(stationary(folder,corners))
    write(folder/'watch-thresholds-HOLD.csv',corners)
    write(folder/'watch-stationary-HOLD.csv',q)
    print(len(corners),len(q),'watch comparison')
    for a in q:
        if (a['network']=='candidate' and a['EN_floor']==1.25 and a['Vgs']==2.4 and
             a['KP']==0. and a['offset_mV']==5. and a['leg_age_ppm']==2000. and
             a['spread']in ('installed','fitted','selected178','selected43','selected43_8k','extra100','extra500','independent')and a['R125']!=18200):
            print(a['R125'],a['spread'],a['EN_pad_delta_mV'],a['driver'],a['low_spare_mV'],
                       a['high_spare_mV'],a['min_logic_V'])


if __name__=='__main__':main(Path(sys.argv[1]))
