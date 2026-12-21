"""Voltage-dependent charge and differential bank screens. Units µF, ms, V and A."""
from itertools import product
from math import exp, log
from limits import C_PHYSICAL,C_MAX, C_STRESS, CT_PF,CT_TOL,CFF_PF,V5_FIXED,V5_FULL,WAIT_MS,PROTECTION_A,EXTRA_CAP
from report import require


def integrated(emit):
    # Rated 22 uF and 10 uF capped at 1.10 tolerance × 1.15 thermal.
    # High small cap factor is deliberately larger. Bias factor may be
    # above unity, so challenge it separately from the initial tolerance.
    large=6.*22.*1.265
    adjacent=10.*1.265
    small=(6.5+EXTRA_CAP+(CFF_PF+CT_PF)*1.e-6)*1.56
    require(abs(large+adjacent+small-C_PHYSICAL)<1.e-9,"bank charge")
    top=3.46
    def area(points):
        return sum((x1-x0)*(y0+y1)*.5 for (x0,y0),(x1,y1) in zip(points,points[1:]))/top
    rows=[]
    for shape,definition,afactor in (
            ("flat",((0.,1.),(top,1.)),1.),
            ("hump",((0.,1.),(1.,1.07),(top,.85)),1.),
            ("hump-stretched",((0.,1.),(1.,1.07),(3.,1.07),(top,1.)),1.),
            ("seven-22u",((0.,1.07),(top,1.07)),1.),
            ("seven-all",((0.,1.07),(top,1.07)),1.07),
            ("ten-all",((0.,1.1),(top,1.1)),1.10),
            ("all-1.56",((0.,1.56/1.265),(top,1.56/1.265)),1.56/1.265)):
        mean=area(definition)
        differential=max(x[1] for x in definition)
        for rise in (1.,1.50,1.6,2.2,2.475,4.,8.597):
            c=large*mean+adjacent*afactor+small
            peak=large*differential+adjacent*afactor+small
            ich=c*top*.001/rise
            instant=peak*top*.001/rise
            avg=V5_FIXED+.0005+(.250+PROTECTION_A+ich)*top/(.8*4.55)
            worst=V5_FIXED+.0005+(.250+PROTECTION_A+instant)*top/(.8*4.55)
            rows.append(dict(profile=shape,t_rise_ms=rise,
                 integral_factor22=mean,peak_factor22=differential,C801_factor=afactor,
                 avg_C_uF=c,max_slope_C_uF=peak,charge_uC=c*top,
                 mean_charge_A=ich,peak_charge_A=instant,average_5V_A=avg,
                 peak_5V_A=worst,average_reserve_mA=(.93-avg)*1e3,
                 peak_reserve_mA=(.93-worst)*1e3))
    require(abs(rows[-1]["avg_C_uF"]-C_STRESS)<1.e-9 and
            min(x["peak_reserve_mA"] for x in rows if x["t_rise_ms"]>=1.5)>0 and any(x["average_reserve_mA"]<0 for x in rows),
            "integrated charge sensitivities")
    emit("charge-integral",rows)
    # A separate card can spend a nonzero fraction of the 34.476 uF
    # total. Do not add a separately charged medium unconditionally.
    media=[]
    for factor,extra,start,rate in product((.5,1.,1.265,1.265*1.07,1.56),
                             (0.,4.,6.49,10.,20.,25.),(0.,.3,1.5,3.),(.5,1.,2.)):
        c=22.*factor+.156+extra
        rise=1.6*CT_PF*(1-CT_TOL)*rate
        slow=3.8*CT_PF*(1+CT_TOL)*rate
        charge=c*(top-start)
        # Early-start current bound assumes no prebias relief. U801 may
        # wait to cross into regulation before delivering exactly this
        # linear charge. CT limits are typical and must be verified.
        upper=c*top/rise
        sec=WAIT_MS*1000-slow
        settle=sec/(.2065*c)
        load=V5_FULL+(.475+PROTECTION_A+.0036+.180+upper)*top/(.8*4.55)
        r=1033.
        eq=r*11.e-6
        off=eq+(top-eq)*exp(-140.e3/(r*c))
        required=r*c*.001*log((top-eq)/(.30-eq))
        media.append(dict(board_C803_factor=factor,card_extra_uF=extra,
             bank_uF=c,start_V=start,scale=rate,remaining_uC=charge,
             t10_90_fast_us=rise,source_step_mA=upper*1e3,
             t90_slow_us=slow,remaining_ms=sec/1000,settle_constants=settle,
             all_in_mA=1e3*load,margin930_mA=(.930-load)*1.e3,
             at140_V=off,off_needed_ms=required,integral_allowance_uF=34.476-c,
             valid_before_on=start<=.30,in_studied_envelope=c<=34.476+1.e-9 and start<=.30))
    fitted=[d for d in media if d["in_studied_envelope"]]
    require(all(r["at140_V"]<.30 and r["margin930_mA"]>0 and r["settle_constants"]>5.
                for r in fitted) and any(r["at140_V"]>.30 for r in media),"inrush and residual")
    emit("card-partial",media)
    print("Card additive headroom uF",34.476-22*1.265-.156,"after positive gain",
          34.476-22*1.265*1.07-.156)
