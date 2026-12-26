"""C409 re-enable current for short and sustained PG withdrawals."""
from math import exp,log
from itertools import product
from report import require


def warm(emit):
    # Measure unsupported time to the first new current, NOT merely the
    # PG low pulse. There is no guaranteed pulse shape or minimum tSTR
    # on the TPS70936. Pin measurements are required. Assume a grounded
    # pack, the fastest passive loss. The receiver is on its other side.
    rows=[]
    for ov,cap,load,off in product((0.,2.05,3.42,3.60,3.78),(1.50,7.332),
             (10.,1000.,20000.),(.4,1.,5.,10.,25.,50.,100.,250.,500.,1000.,1500.,2500.,5000.,1.e4)):
        # Worst C409 internal voltage at load removal. A preceding .20
        # ohm ESR displacement at 3.78/171 A separately costs 4.43 mV.
        r=171.
        leakage=load*1.e-6
        prev=max(0.,ov-.20*(3.78/r+leakage))
        bias=r*leakage
        end=max(0.,(prev+bias)*exp(-off/(cap*r))-bias)
        q=cap*(3.78-end)
        # No reliance on constant capacitance or the exponential in
        # the upper bound. Charge restoration is the load lost plus
        # the charge between initial and final VREG. Bound the latter
        # by the maximum differential capacitance over the interval.
        upper=min(cap*3.78,(prev/r+leakage)*off+cap*(3.78-prev))
        base=1.e3*(3.78/r+.0005+.000004)
        rows.append(dict(before_V=ov,C409_uF=cap,discharge_uA=load,unsupported_us=off,
            initial_after_ESR_V=prev,passive_floor_V=end,passive_recovery_uC=q,
            upper_uC=upper,full_uC=cap*3.78,static_mA=base,
            mean100us_mA=base+10.*upper,minimum_500mA_us=upper/(.5-base*.001),
            maximum_off_for_3p20_us=(3.20-cap*(3.78-prev))/(prev/r+leakage),
            maximum_off_for_3p25_us=(3.25-cap*(3.78-prev))/(prev/r+leakage)))
    emit("C409-restart",rows)
    short=[r for r in rows if r["before_V"]>=3.42 and r["discharge_uA"]<=10. and
                          r["unsupported_us"]<=25.]
    require(all(r["passive_recovery_uC"]<=r["upper_uC"]+1.e-10 for r in rows) and
            max(r["upper_uC"] for r in short)<=3.20 and
            max(r["upper_uC"] for r in rows)>27.7 and
            any(r["upper_uC"]>3.20 for r in rows if r["before_V"]>=3.42 and r["unsupported_us"]<=25.),
            "GNSS charger restart debit")
    print("Charged C409 re-enable bound 25 us, uC",max(r["upper_uC"] for r in short))
    # Discarded candidate. A remote RC from the U805 Schmitt output
    # to a divided TPS709 EN delays the prompt restart. It must sink
    # even with the Schmitt output floating. This is not fitted.
    screen=[]
    for d,cd,v,leak,up,pdn in product((.0125,.033),(.05,.20),(3.,3.46),(.3,1.,2.),
                    (-1.,1.),(-1.,1.)):
        a=270.e3*(1.+d*up)
        b=330.e3*(1.+d*pdn)
        eq=a*b/(a+b)
        hi=(v-.03-.11)*b/(a+b)-leak*1.e-6*eq-.03
        high=(v+.03)*b/(a+b)+leak*1.e-6*eq+.03
        lo=(.11+.03)*b/(a+b)+leak*1.e-6*eq+.03
        released=b*leak*1.e-6+.03
        rise=2.2e-3*(1.-cd)*eq
        fall=2.2e-3*(1.+cd)*eq
        bypass=2.2e-3*(1.+cd)*b
        screen.append(dict(tol=d,C_fraction=cd,v_V=v,leak_uA=leak,top_ohm=a,bottom_ohm=b,
                high_V=hi,low_V=lo,float_V=released,
                high_from_zero_us=rise*log(high/(high-.90)) if high>.90 else 1.e6,
                high_after25us_V=(hi+.03)*exp(-25./rise)-.03,
                low_us=fall*log((high-lo)/(.4-lo)) if lo<.4 else 1.e6,
                passive_off_us=bypass*log((high-released)/(.4-released)) if released<.4 else 1.e6,
                drive_spare_uA=20.-5.-.5-1.e6*3.49/a))
    emit("C409-alt",screen)
    base=[x for x in screen if x["leak_uA"]<=.3]
    require(min(q["high_after25us_V"] for q in base)>.90 and
            max(q["passive_off_us"] for q in base)<10000. and
            max(q["passive_off_us"] for q in screen)>10000., "guard alternative")
