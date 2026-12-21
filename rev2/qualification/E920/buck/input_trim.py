"""Compare series R812 options and the voltage-equivalent cost of parasitic delay.

The 6 V observation is an energy diagnostic. The first regulated-state loss
remains an independent acceptance. Reuse only thresholds and tap budgets
from the actual issued design. Do not imply unchanged routing for a new part.
"""
from pathlib import Path
from itertools import product
import sys
from inlet import require,write
from input_check import get


def trials(stationary):
    rows=[r for r in stationary if r['network']=='candidate'and r['spread']=='selected43'and
          r['leg_age_ppm']=='2000'and r['R125']=='19100'and r['Vgs']=='2.4'and
          r['EN_floor']=='1.25'and r['KP']=='0'and r['EN_pad_delta_mV']=='30'and r['offset_mV']=='5']
    require(len(rows)==1,'issued trip')
    row=rows[0]
    n=lambda k:float(row[k])
    # Explicit sum of the two high elements and the low element.
    h=100000.*(.0001+125.*.000002+.002)+.15
    d=10000.*(.0001+125.*.000002+.002)+.05
    low=120014.3-h-d+d+14.3*.0125+.05
    high=120014.3+h+d-d-14.3*.0125-.05
    for r,pct,delay in product((0.,33.,56.,82.,100.,150.,330.,470.,560.,680.),(.035,.06),(0.,5.,15.,30.)):
        lo=max(0.,r*(1.-pct)-.05)
        hi=r*(1.+pct)+(.05 if r else 0.)
        dl=n('warning_OD_V')*lo/low
        dh=n('high_warning_V')*hi/high
        u=n('warning_OD_V')-.001*(n('PWM_lag_mV')+n('DC_tap_mV'))+dl
        cost=.25*.001*delay
        yield dict(extra_ohm=r,tolerance=pct,extra_delay_ns=delay,low_ohm=lo,high_ohm=hi,
            OD_gain_mV=dl*1000.,high_penalty_mV=dh*1000.,OD_after_tap_V=u,
            rise_spare_mV=n('high_spare_mV')-dh*1000.,
            fall_spare_mV=n('low_spare_mV')+(dl-cost)*1000.,
            low3_spare_mV=n('low_3V_spare_mV')+(n('at_3V_OD_V')*lo/low-cost)*1000.,
            to6V_22_ns=1000.*(u-6.-cost)/.25-2200.,to6V_3_ns=1000.*(u-6.-cost)/.25-3000.,
            installed=r==0.,credit='none')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    write(folder/'watch-trim-HOLD.csv',list(trials(get('stationary',folder,'watch-'))))
