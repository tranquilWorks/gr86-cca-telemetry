"""Conditional limits of a private TPS3840DL42 attempt to keep ISO_EN low."""
from itertools import product
from math import log,log1p,expm1
from panel import require,write

def check(out):
    cells=[]
    overhead=150.+10.+4.46642144*31.41125+1.006+560.+.5+14.78+5.+28.010+.020+10.
    for target,gate,cap,head,slope,rb in product((4.2,4.4),(499.,1000.),
                        (4.7,220.,470.,2200.),(0.,.005,.020),(.0025,.0065),(1000.,1050.)):
        config=[]
        # Oppose DC pin leakage, local grounds and resistor error. At the
        # output use a fixed clamp between zero and VOL, then add displacement.
        for a,b,g,l,e,source in product((-1.,1.),repeat=6):
            top=4990.*(1.+a*slope)
            bottom=rb*(1.+b*(.0125 if rb>1000. else slope))
            series=gate*(1.+g*.035)
            vdd=4.65
            leak=l*.19e-6
            go=1./top+1./bottom
            gc=go+1./series
            high=lambda x:(x/top+leak)/go
            init=high(5.10)
            # head on supervisor output and separate head on EN receiver.
            shunt=.1+source*.1+e*head
            final=(5.10/top+leak+shunt/series)/gc
            low=(.560-head)
            high_in=.750+head
            latest=high(vdd)
            C=cap*(1.02 if cap==4.7 else 1.56)+.020
            cmin=cap*(.98 if cap==4.7 else .20)+.020
            t_pick=1.e12 if latest<=high_in else -C*.001/go*log1p(-high_in/latest)
            t_fall=1.e12 if final>=low else C*.001/gc*log((init-final)/(low-final))
            config.append(dict(spare_on_mV=1000.*(latest-high_in),spare_off_mV=1000.*(low-final),
                min_trip_V=(.65-head)*go*top-leak*top,off_mA=1.e3*(final-shunt)/series,
                peak_OD_mA=1.e3*(init-shunt)/series,
                peak_feed_mA=1000.*(5.1-min(0.,shunt))/top,off_dc_mV=1000.*final,
                pickup_us=t_pick,t_clamp_us=t_fall,open_min_tau_us=1000.*cmin*1.e-6/go,
                t_hold_us=C*.001/go,off_tau_us=C*.001/gc))
        def low(k):return min(r[k]for r in config)
        def high(k):return max(r[k]for r in config)
        x1=target*.985-head;x2=target*1.015+head
        for t_release in (50.,350.,650.,2000.):
            # Only a delay bracket. Any time beyond the previously allocated
            # 150 ms through X validity is counted again in full.
            total=overhead+.001*(t_release+high('pickup_us'))
            cells.append(dict(v_trip=target,C168_nF=cap,series=gate,ground_mV=head*1.e3,
                R163=rb,top_tolerance=slope,bottom_tolerance=(.0125 if rb>1000. else slope),fall_min_V=x1,fall_max_V=x2,
                fall_10pct_V=target*.985*.90-head,rise_min_V=x1+.175,rise_max_V=x2+.225,
                X_head_mV=1000.*(4.65-x2-.225),EN_earliest_X_V=low('min_trip_V'),
                EN_spare_mV=low('spare_on_mV'),clamp_spare_mV=low('spare_off_mV'),
                RESET_mA=high('off_mA'),peak_mA=high('peak_OD_mA'),RX_mA=high('peak_feed_mA'),
                off_dc_mV=high('off_dc_mV'),off_tau_us=high('off_tau_us'),
                low_remaining_us=high('t_clamp_us'),high_tau_us=high('t_hold_us'),low_tau_us=low('open_min_tau_us'),
                assumed_delay_us=t_release,worst_addition_us=high('pickup_us'),
                sensor_ms=total,sensor_spare_ms=930.-total,
                meets_charge=(high('peak_OD_mA')<=2. and low('spare_off_mV')>0. and
                        x2+.225<=4.65 and total<=930.)))
    write(out/'clamp-HOLD.csv',cells)
    return cells

def incomplete_fall(out,rows):
    """Separated X and Y between an SNS opening and a hypothetical restart.

    Condition on no successful earlier inhibit and on the chosen monitor
    waiting for 10 percent overdrive. A counterexample to inference from
    that timing test alone is not a prediction of RESET output behavior.
    """
    import csv
    with (out/'monitor-prebias-HOLD.csv').open() as file:
        actual=list(csv.DictReader(file))[81]
    require(0.19<float(actual['rejoin_initial_delta_V'])<.21 and
            float(actual['assert_us'])>float(actual['first_rejoin']),'early retry witness')
    # Use fixed, rounded initial terminal levels from the neighborhood
    # of that event. The +50 mV variant allows separate ESR rebound.
    X0=3.990
    C=.0047*1.02+.000020
    top=4990.*.9935
    bottom=1050.*1.0125
    k=1.+top/bottom
    tau=(top/k)*C
    cells=[]
    for target in (4.2,4.3,4.4):
        # Use the adverse constant output endpoint independently. 4.3V
        # is a threshold sensitivity, with the same VOL fixture as 4.2.
        clamp,=[r for r in rows if r['v_trip']==(4.2 if target==4.3 else target) and
               r['series']==499. and r['R163']==1050. and r['ground_mV']==20. and
               r['C168_nF']==4.7 and r['top_tolerance']==.0065 and r['assumed_delay_us']==350.]
        release=target*1.015+.225+.020
        ordinary=target*.985-.020
        driven=target*.985*.9-.020
        for (cx,cy),bump,ix,iy,t in product(((181.485,251.462575),(181.485,695.117),(480.,695.117)),
                     (.0,.050),(.019,.040,.055,.080,.105),(.00704,.0147),(500.,1000.,2000.,3500.)):
            Y0=3.940+bump
            x=X0-ix*t/cx
            y=Y0-iy*t/cy
            delta=y-x
            before=max(0.,(X0-driven)*cx/ix)
            # Charge remaining in the open branch, with a matched DC
            # initial voltage. Explicitly add the independent EN offset.
            en=(x+ix*tau/cx*(-expm1(-t/tau))+.19e-6*top)/k+.020
            lead=t-before-30.-clamp['low_remaining_us']-5.-2./.44
            eligible=x>=2.5 and en>.650 and delta>0.
            cells.append(dict(target_V=target,fall_min_V=ordinary,rise_max_V=release,
                cold_margin_mV=(4.65-release)*1000.,test_voltage_V=driven,
                X_initial_V=X0,Y_initial_V=Y0,storage_X_uF=cx,storage_Y_uF=cy,
                X_load_mA=ix*1e3,Y_load_mA=iy*1e3,wait_us=t,
                X_V=x,Y_V=y,Y_minus_X_V=delta,open_EN_V=en,OD_time_us=before,
                delay_spare_us=lead,reach_overdrive=(before<=t),bias_valid=x>=2.5,
                permits_rejoin=eligible,prior_clamp_unproven=eligible and lead<0.,
                prospective_141_A=max(0.,delta)/.141,prospective_211_A=max(0.,delta)/.211245768))
    require(len(cells)==720 and any(c['target_V']==4.2 and c['wait_us']==2000. and
        c['prior_clamp_unproven'] and not c['reach_overdrive'] and c['prospective_211_A']>.93
        for c in cells),'monitor pressure range')
    write(out/'slow-HOLD.csv',cells)
    return cells
