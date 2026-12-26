"""Independent RC, directed load and post-SNS bounds."""
from itertools import product
from math import log,log1p,expm1,exp
from panel import write,require

def static(out):
    rows=[]
    fixed=150.+10.+4.46642144*31.41125+1.006+560.+.500+14.78+5.+28.010+.020+10.
    for top,rt,rb in [(4990,.0025,.0025),(4990,.002725,.00345),(4990,.005,.005),
                      (4990,.0065,.0065),(4990,.0125,.0125),(5100,.0065,.0065),
                      (5100,.0125,.0065),(5110,.0065,.0065),(5230,.0125,.0065)]:
        for cap in (2200,1000,470,220):
            # Both signed extrema. Measure contact variation inside each
            # bracket. Negative displacement opposes pickup, positive extends on.
            for shift in (0.,.005,.020):
                for supply,extra in ((4.65,0.),(4.65,.65),(4.84,0.),(5.1,0.)):
                    cases=[]
                    for a,b,cf,pol,leak in product((-1.,1.),(-1.,1.),(.20,1.56),(-1.,1.),(-.1,.1)):
                        h=top*(1+a*rt)
                        l=1000*(1+b*rb)
                        k=1.+h/l
                        tau=(h/k)*cap*cf*.001
                        def node(X):
                            return (X-h*leak*1.e-6)/k+shift*pol
                        v=node(supply)
                        wait=-tau*log1p(-.750/v) if v>.750 else 1.e12
                        earliest=-tau*log1p(-.650/v) if v>.650 else 1.e12
                        # High endpoint immediately before X falls into
                        # the threshold region. Calculate both limits with
                        # no credit for the unavailable static decay of X.
                        initial=node(5.1)
                        point=node(3.953)
                        residual=lambda t:point+(initial-point)*exp(-t/tau)
                        rejoin=tau*log((initial-point)/(.650-point)) if point<.65 else 1.e12
                        deficit=lambda threshold: k*(threshold-shift*pol)+h*leak*1.e-6
                        cases.append((v,wait,earliest,rejoin,residual(2000.),residual(1000.),
                                      deficit(.75),deficit(.56),deficit(.65),tau,initial,
                                      cap*cf*.001*max(0.,initial-.56),h,k))
                    high=lambda i:max(t[i]for t in cases)
                    low=lambda i:min(t[i]for t in cases)
                    latest=high(1)
                    ready=fixed+latest*.001+extra
                    rows.append(dict(R162=top,tol_top=rt,tol_bottom=rb,C168_nF=cap,shift_mV=shift*1000.,
                          source=supply,uncertainty_ms=extra,DC_mV=1000.*(low(0)-.750),
                          pickup_V=high(6),fall_V=low(7),early_V=low(8),RC_us=high(9),
                          steady_EN_max_V=high(10),minimum_wait_us=low(2),latest_wait_us=latest,
                          sensor_ms=ready,spare_ms=930.-ready,
                          needs_us_at_3V953=high(3),spare2000_mV=1000.*(.65-high(4)),
                          spare1000_mV=1000.*(.65-high(5)),
                          clamp_8us_cap_mA=high(11)*125.,
                          pick_and_release=low(0)>=.750 and low(7)>=4.125,
                          controlled=ready<=930. and low(0)>=.750))
    require(not any(x['pick_and_release']for x in rows),'DC argument')
    write(out/'divider-HOLD.csv',rows)
    return rows

def terminal(out):
    rows=[]
    # Independent single bank hold threshold from a measured state. No
    # assertion that the pin, internal capacitor and terminal are identical.
    for start,source in [(4.025,'initial'),(3.953,'high_SNS'),(3.164,'low_SNS')]:
        for cap,offset,charge,load,tr in product((210.56,233.66,376.,564.),(.035,.065,.120),
                                      (0.,27.72),(10.,14.7,40.,64.106),(1.727273,5.,32.27)):
            reserve=cap*(start-offset-2.738)-charge-tr
            lag=1000.*reserve/load
            guard=reserve-4.2*load
            rows.append(dict(label=source,observed_internal_V=start,support_uF=cap,
                    overall_drop_V=offset,uncoupled_charge_uC=charge,current_mA=load,
                    reverse_after_uC=tr,available_for_current_uC=reserve,limit_us=lag,
                    minimum_delay_from_RUN_us=max(0.,4200.-lag),whole_interval_uC=guard,
                    whole_interval_margin_V=guard/cap,full=guard>=0.))
    write(out/'post-HOLD.csv',rows)
    return rows

def exchange(out):
    rows=[]
    # First-principles passive projection. Isolate the effect of constant
    # draws on joined tanks. X current is local to X, Y to Y. Start after
    # controller turnoff or prescribe a completely separate hard fault.
    for cx,cy,link in product((169.2,181.485,480.),(210.56,233.66,251.5,376.,564.,733.),
                              (.141,.211245768,.26,.40)):
        for ix,iy in product((.026,.055,.081,.102,.20),(.00704,.012,.040,.064106)):
            span=4200.
            tau=link*cx*cy/(cx+cy)
            equilibrium=(ix*cy-iy*cx)/(cx+cy)
            q=equilibrium*(span+tau*expm1(-span/tau))
            x=4.025-(ix*span-q)/cx
            y=4.025-(iy*span+q)/cy
            error=abs((4.025-x)*cx+(4.025-y)*cy-span*(ix+iy))
            require(error<1.e-7,'ideal conservation')
            rows.append(dict(Cx_uF=cx,Cy_uF=cy,ohm=link,X_mA=ix*1e3,Y_mA=iy*1e3,
                tau_us=tau,steady_reverse_mA=equilibrium*1e3,reverse_uC=q,
                X_V=x,Y_V=y,exits_low_SNS=(y<3.164),exits_bias=(x<2.50),
                extrapolated=(min(x,y)<0.)))
    write(out/'exchange-HOLD.csv',rows)
    return rows
