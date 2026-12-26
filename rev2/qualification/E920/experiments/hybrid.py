"""Exercise other sensor supplies without modifying the issued power tree."""
from pathlib import Path
import argparse
import csv
import io
import math
from itertools import product

HERE=Path(__file__).resolve().parent
E=HERE.parent
VIN=4.65
ALLOW=.085*5.10/(.8*VIN)
LO=4.905
HI=5.095


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def facts():
    selected=[r for r in read(E/'buck/sensor-oil-charge-HOLD.csv') if r['design']=='True']
    assert len(selected)==36 and all(r['within']=='True' for r in selected)
    load=max(float(r['sensor_A']) for r in selected)
    assert abs(load-.0818770987)<1.e-9
    for r in selected:
        assert abs(float(r['R128_equivalent_A'])+float(r['R128_spare_mA'])/1000.-ALLOW)<5.e-9
    table=[q for q in read(HERE/'direct/linear-HOLD.csv') if q['transfer']=='256 dynamic cost']
    assert len(table)==5
    drop=max(float(q['DC_min_V'])-float(q['outlet_min_V']) for q in table)
    lift=max(float(q['outlet_max_V'])-float(q['DC_max_V']) for q in table)
    assert abs(drop-.05317313)<1.e-7 and abs(lift-.010479)<1.e-7
    tracker,=[q for q in table if q['mode']=='tracker' and q['arm_ppm']=='2350']
    return load,drop,lift,tracker


def ratios():
    # Grant an arbitrary, exact positive gain. Exclude component
    # tolerance, leakage, ripple and controller error unless specified.
    load,drop,lift,track=facts()
    for network,down,up in (('ideal',0.,0.),('256 dynamic cost',drop,lift)):
        for vlow,vhigh,name,variable in ((1.151,1.199,'LTC3129',True),
                (5.*.985,5.*1.015,'TPS63900',False),(.8*.9925,.8*1.0075,'TPS7A52',True)):
            min_gain=(LO+down)/vlow
            max_gain=(HI-up)/vhigh
            target=(LO+HI+down-up)/(vlow+vhigh) if variable else 1.
            low=vlow*target-down
            high=vhigh*target+up
            yield dict(device=name,path=network,gain_min=min_gain,gain_max=max_gain,
                    ideal_gain=target,low_V=low,high_V=high,guard_mV=min(low-LO,HI-high)*1000.,
                    ideal_85mA_input_at_80_mA=1000*.085*high/(.8*VIN),status='HOLD')


def prereg(rt,bias,drift):
    # Oppose upper and lower legs, and retain both signs of the FB
    # input-current sensitivity even where only a one-sided test exists.
    d=drift*1.e-6
    a,b=[r*(1.+s*d) for r,s in ((rt,-1.),(10000.,1.))]
    c,e=[r*(1.+s*d) for r,s in ((rt,1.),(10000.,-1.))]
    return 1.151*(1.+a/b)-bias*a,1.199*(1.+c/e)+bias*c


def staged():
    load,down,up,track=facts()
    for reg in ('tracker','A52'):
        if reg=='tracker':
            postlo,posthi=float(track['DC_min_V']),float(track['DC_max_V'])
            feedback=float(track['FB_uA'])*1.e-6
            drop=.260
            extra=.00026
            # REF3425 powered directly on the upstream sensor branch.
            # 95 uA plus the 0.1 mA reference-load challenge.
            bypass=.000195
        else:
            # 5.35k / 1014.3 under ±850 ppm. Debits 100 nA
            # separately. At least 5 mA load for this accuracy column.
            a,b=5350.,1014.3
            d=.00085
            postlo=.8*.9925*(1+a*(1-d)/b/(1+d))-a*(1+d)*1.e-7
            posthi=.8*1.0075*(1+a*(1+d)/b/(1-d))+a*(1+d)*1.e-7
            feedback=posthi/(a+b)/(1-d)
            drop=.225
            extra=.004
            bypass=0.
        for rt,drift,ripple in product((36500.,37400.,37600.,38300.,39200.),(850,2350),(.025,.100)):
            low,high=prereg(rt,10.e-9,drift)
            tee=high/(rt+10000.)/(1-drift*1.e-6)
            for term,amp,preload in (('actual model envelope',load+feedback,0.),
                                ('guarded demand',.085,0.),
                                ('permanent 5mA load',load+feedback,.005)):
                # Keep the issued 85 mA load and the mapped 116.5 mA
                # simultaneous input budgets independent of the 480 mA
                # launch constraint.
                current=amp+preload
                support=current+extra+tee
                must=high*support/VIN/(ALLOW-bypass)
                ceiling=(ALLOW-bypass)*VIN/support
                for efficiency in (.80,.85,.90,.95):
                    reg_input=high*support/(VIN*efficiency)+bypass
                    yield dict(post=reg,load=term,rt_ohm=rt,d_ppm=drift,ripple_mV=ripple*1.e3,
                      pre_low_V=low,pre_high_V=high,eta=efficiency,pre_ceiling_V=ceiling*efficiency,
                      eta_floor=must,input_mA=reg_input*1.e3,input_guard_mA=(ALLOW-reg_input)*1.e3,
                      sensor_mA=current*1.e3,sensor_guard_mA=(.085-current)*1.e3,
                      hot_drop_guard_mV=(low-ripple-posthi-drop)*1000.,
                      PG_tenth_drop_guard_mV=(low*.90-ripple-posthi-drop)*1000.,
                      outlet_guard_mV=min(postlo-down-LO,HI-posthi-up)*1000.,
                      post_mW=((high-postlo)*current+high*extra)*1000.,
                      pre_mW=high*support*(1./efficiency-1.)*1000.,status='HOLD')


def optimized():
    # Direct inversion, then a monotonic bisection which retains the small
    # bias contribution in divider current. Check the best endpoints
    # independently. No credit for a preferred discrete resistor value.
    _,_,_,q=facts()
    post=float(q['DC_max_V'])
    for spread,undershoot,reserve,eff in product((850,2350),(.025,.1),(.0,.01,.05),(.80,.85,.90,.95)):
        d=spread*1.e-6
        minimum=post+.260+undershoot+reserve
        bottom=10000.
        bias=10.e-9
        lower=(minimum-1.151)/((1.-d)*(1.151/bottom/(1.+d)-bias))
        def usage(r):
            _,upper=prereg(r,bias,spread)
            return upper*(.085+.00026+upper/(r+bottom)/(1.-d))/VIN/eff+.000195
        a,b=10000.,60000.
        assert usage(a)<ALLOW<usage(b)
        for _ in range(60):
            mid=(a+b)/2.
            if usage(mid)<ALLOW:a=mid
            else:b=mid
        assert abs(usage(b)-ALLOW)<1.e-10 and abs(prereg(lower,bias,spread)[0]-minimum)<1.e-10
        upper=b
        assert (upper>=lower)==(usage(lower)<=ALLOW)
        yield dict(d_ppm=spread,ripple_mV=undershoot*1.e3,headroom_check_mV=reserve*1.e3,
                   pre_eta=eff,min_ohm=lower,max_ohm=upper,slack_ohm=upper-lower,
                   max_margin_at_min_mA=(ALLOW-usage(lower))*1.e3,status='HOLD')


def charge():
    # Time and power are separate necessary conditions. An average
    # ceiling on total energy is not a transient or duty-cycle bound.
    _,v=prereg(37400.,10.e-9,2350)
    for cin,co,lag,rr,steady,j in product((22.,34.32),(49.528,101.37,172.802),
            (2.,3.,4.),(0.,.35),(.00207,.085),(.150,.200)):
        ramp=10.-lag
        # tracker enabled after the preceding ramp, at nominal transfer
        # ceilings. Values in volts, mA, ms, uF and microcoulomb.
        q1=cin*v
        q2=co*(HI-rr)
        minimum=q2/ramp+steady*1000.
        need=q2/(1000.*(j-steady))
        cost=(v*minimum+v*.40)/(.70*VIN)+5.
        yield dict(pre_uF=cin,post_uF=co,initial_V=rr,pre_ms=lag,load_mA=steady*1000.,
                   post_capacity_mA=j*1000.,pre_uC=q1,post_uC=q2,pre_average_mA=q1/lag,
                   post_needed_mA=minimum,input_model_mA=cost,launch_guard_mA=480.-cost,
                   best_post_ms=need,time_guard_ms=10.-lag-need,status='HOLD')


def aperture():
    # Units A, us, V and uH. Assuming continuous nonnegative winding
    # current <= H with mean <= M in each period, the charge in a
    # prefix of length a is <= M*a + Vdown/L*a*(T-a)/2. A suffix
    # replaces Vdown by Vup. Integrate every complete cycle exactly.
    # The extreme Vdown includes the proposed output + opposing diode
    # and winding allowances, not a vendor guarantee.
    up=5.10
    down=7.50
    for length,freq,m,peak in product((4.7,8.,10.,12.6,14.4,17.6),(1.,1.2,1.4),
                                     (.200,.350),(.400,.680)):
        period=1./freq
        window=1.
        extra=(up+down)/length*period**2/(8.*window)
        bound=min(m+extra,peak)
        # Adversarial continuous two-cycle envelope. Use exactly
        # 1 MHz for the equality construction. Other rates test the
        # plateau with the same cross-boundary cut.
        slope=min(up/length,down/length,(peak-m)*2./period,m*2./period)
        high=m+slope*period/2.
        bottom=m-slope*period/2.
        local=high-slope*window/4.
        assert abs((high+bottom)/2.-m)<1.e-14
        assert (0.<=bottom+1.e-12 and high<=peak+1.e-10 and window<=2.*period)
        # Independent direct integration of a triangular trial and
        # exact scatter of slopes across window starts in both cells.
        def integral(a,b):
            cut=lambda t:high*t-.5*slope*t*abs(t)
            return cut(b)-cut(a)
        assert abs(integral(0.,period)-m*period)<1.e-12
        assert abs(integral(-period,0.)-m*period)<1.e-12
        exact=integral(-.5*window,.5*window)/window
        assert abs(local-exact)<1.e-12 and local<=bound+1.e-10
        for i in range(101):
            a=-period+(2.*period-window)*i/100.
            assert integral(a,a+window)<=local*window+1.e-12
        yield dict(L_uH=length,MHz=freq,mean_mA=m*1000.,peak_ceiling_A=peak,
            upper_mA=bound*1.e3+5.,upper_spare_nC=(.475-bound)*1000.,
            triangle_peak_A=high,triangle_floor_A=bottom,
            triangle_nC=local*1000.+5.,triangle_spare_nC=(.475-local)*1000.,
            limit_uH=(up+down)*period**2/(8.*window*(.475-m)),status='HOLD')


def make(fn):
    rows=list(fn())
    stream=io.StringIO()
    w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    for q in rows:
        assert all(math.isfinite(x) for x in q.values() if isinstance(x,float))
        w.writerow({k:format(x,'.11g') if isinstance(x,float) else x for k,x in q.items()})
    return rows,stream.getvalue().encode()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    opt=ap.parse_args()
    assert __debug__
    panels={}
    for fn,n in zip((ratios,staged,charge,aperture,optimized),(6,480,144,72,48),strict=True):
        rows,body=make(fn)
        assert len(rows)==n
        panels[fn.__name__]=rows
        dest=HERE/('hybrid-'+fn.__name__+'-HOLD.csv')
        if opt.write:
            dest.write_bytes(body)
        assert dest.read_bytes()==body
    assert all(r['guard_mV']<0 for r in panels['ratios'] if r['device']=='LTC3129')
    assert all(r['PG_tenth_drop_guard_mV']<0. for r in panels['staged'] if r['rt_ohm']==37400.)
    assert all(r['input_guard_mA']<0. for r in panels['staged'] if r['eta']==.8)
    assert any(r['input_guard_mA']>0. and r['hot_drop_guard_mV']>0. for r in panels['staged'])
    assert min(r['time_guard_ms'] for r in panels['charge'])<0.<max(r['time_guard_ms'] for r in panels['charge'])
    assert any(r['triangle_spare_nC']<0. for r in panels['aperture'])
    assert all(r['upper_spare_nC']>0. for r in panels['aperture'] if r['L_uH']>=14.4)
    f=[r for r in panels['optimized'] if r['d_ppm']==2350 and r['pre_eta']==.90 and r['ripple_mV']==100.]
    assert len(f)==3 and f[0]['slack_ohm']>0.>f[1]['slack_ohm']>f[2]['slack_ohm']
    print('750 direct and two-stage supply comparisons. No circuit change. HOLD.')


if __name__=='__main__':
    main()
