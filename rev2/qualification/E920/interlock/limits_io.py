"""Current-limited edge comparison. Actual driver and receiver timing remain unqualified."""
from itertools import product
from math import log,sqrt
from check import require


def charge_ns(voltage, fraction, cap, resistance, current):
    # Rise from zero into CL. An ideal limited source changes to a
    # resistance as the remaining headroom decreases to Imax * R.
    target=voltage*fraction
    cut=max(0.,voltage-current*resistance*.001)
    linear=min(target,cut)*cap/current
    if cut>=target:
        return linear
    return linear+resistance*cap*.001*log((voltage-cut)/(voltage-target))


def run(emit):
    rows=[]
    for (khz,host_div,card_div),v,c,r,clock,data in product(
           ((320,2,125),(10000,2,4),(10001,16,0),(20000,8,0)),
           (3.11605,3.46),(25.,32.,40.),(10.,50.),
           (5.,10.,15.,20.,25.,40.),(5.,10.,15.,20.,25.,40.)):
        hz=160./host_div/(2*card_div or 1)
        period=1000./hz
        def edge(frac,is_clk=True):
            drive=clock if is_clk else data
            return charge_ns(v,frac,c,r+(16.+47*1.033 if is_clk else 4.5),drive)
        # Identical load and output resistance here, but independent source
        # current ceilings to challenge CLK-vs-DAT hold. Use adverse skew.
        ce=min(edge(.25),edge(.375))
        cl=max(edge(.625),edge(.75))
        de=min(edge(.25,False),edge(.375,False))
        dl=max(edge(.625,False),edge(.75,False))
        clock_rise=edge(.625)-edge(.25)
        clock_fall=edge(.75)-edge(.375)
        quarter_host=1000./160*host_div*.25
        hold=period*.25+de-cl-7.
        setup=period*.75+ce-dl-7.
        host_hold=quarter_host+de-cl-7.
        # |i| <= Imax and integral |i| <= 2*C*V per period. This bounds
        # channel RMS under the explicit current ceiling and no DC bias.
        average=2*c*v/period
        rms=sqrt(average*max(clock,data))
        rows.append(dict(request_kHz=khz,actual_MHz=hz,high_V=v,cap_pF=c,
            output_ohm=r,CLK_limit_mA=clock,DAT_limit_mA=data,
            clock_rise_ns=clock_rise,clock_fall_ns=clock_fall,clock_high_low_spare_ns=period*.5-cl+ce-12.,
            edge_spare_ns=10-max(clock_rise,clock_fall),quarter_card_hold_ns=hold,
            quarter_card_setup_ns=setup,quarter_host_hold_ns=host_hold,
            average_cap_only_mA=average,upper_RMS_mA=rms,
            continuous_headroom_mA=25-rms,edge_within25mA=max(clock,data)<=25))
    emit("limited-drive",rows)
    require(any(r["quarter_host_hold_ns"]<0 for r in rows if r["request_kHz"]==10000 and
               r["CLK_limit_mA"]==r["DAT_limit_mA"]==25.) and
            any(r["quarter_card_hold_ns"]<0 for r in rows if r["CLK_limit_mA"]==5.)
            and any(r["quarter_card_hold_ns"]>0 and r["quarter_card_setup_ns"]>0
                  and r["edge_spare_ns"]>0 and r["edge_within25mA"]
                  for r in rows if r["request_kHz"]==20000 and r["cap_pF"]==40.),
            "current versus aperture")
    chosen=[r for r in rows if r["CLK_limit_mA"]==r["DAT_limit_mA"]==25. and r["request_kHz"]==20000]
    for key in ("quarter_card_setup_ns","quarter_card_hold_ns","continuous_headroom_mA"):
        print("25 mA ideal limit",key,min(r[key] for r in chosen))
