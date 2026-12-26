"""SD power timing at J801, separately from the enable-to-90% parameter.

TPS22917 SLVSDW8B §7.6 (25 C, 1 uF/10 ohm), SD Part 1 §6.4.1.
Slope, end-of-ramp and timing uncertainty remain qualification inputs.
"""
from itertools import product
from pathlib import Path
import sys
from inlet import require,write
import recorder


def scenario(kind,ct,voltage,factor,t90,tr,rate,wait,tail=0.,clock=320,cycles=80,card=34.632):
    enable90_ms=ct*t90*factor*.001
    rise_ms=ct*tr*factor*.001
    endtoend=rise_ms/.8
    zero_ms=enable90_ms-.90*endtoend
    start_ms=zero_ms+.5/voltage*endtoend
    stable_ms=enable90_ms+.10*endtoend+tail
    host_ms=stable_ms-start_ms
    # Max-slope challenge independent of integrated rise. Units mV/us = V/ms.
    charge_mA=card*rate/(ct*factor)
    # Cross the timing from the lower-voltage row independently against
    # actual socket voltage. Its secant can exceed the slew extrapolation.
    # Use the greater of the two and replay the 0.75 us/pF bound separately.
    secant_mA=card*voltage/endtoend
    worst=max(charge_mA,secant_mA)
    return dict(case=kind,CT_pF=ct,supply_V=voltage,factor=factor,ton_us_pF=t90,
                rise_us_pF=tr,slew_mV_per_us_pF=rate,wait_ms=wait,tail_ms=tail,
                on90_ms=enable90_ms,ten_to_ninety_ms=rise_ms,extrapolated_zero_ms=zero_ms,
                half_volt_ms=start_ms,stable_ms=stable_ms,host_ramp_ms=host_ms,
                ramp_low_spare_ms=host_ms-.100,ramp_high_spare_ms=35-host_ms,
                t90_spare_ms=75.7264-enable90_ms,stable_guard_spare_ms=wait-stable_ms-20,
                max_slope_charge_mA=charge_mA,secant_charge_mA=secant_mA,
                max_charge_mA=worst,rush_spare_mA=34.632*3.46/(.8*9400*.94*.001)-charge_mA,
                secant_spare_mA=34.632*3.46/(.75*9400*.94*.001)-worst,
                clock_kHz=clock,preamble=cycles,min74_ms=74/clock,preamble_ms=cycles/clock,
                clock_spare=cycles-74)


def passes(r):
    return (all(float(r[k])>=-1e-10 for k in ('ramp_low_spare_ms','ramp_high_spare_ms','stable_guard_spare_ms',
                't90_spare_ms','extrapolated_zero_ms','clock_spare','rush_spare_mA','secant_spare_mA'))
            and float(r['clock_kHz'])<=400 and float(r['wait_ms'])>=recorder.WAIT)


def trials():
    gate=recorder.SOURCE.with_name('media_gate.h').read_text()
    recorder.timing()
    for key in ('constexpr int khz=320;', 'actual!=khz', 'idle.opcode=MMC_GO_IDLE_STATE;'):
        require(key in gate,'initial clock '+key)
    for ct,v,f,table in product((8836.,9400.,9964.),(3.11605,3.28,3.46),(.5,1.,2.),
                         ((3.6,1.2,1100),(3.8,1.6,1900))):
        yield scenario('fitted sensitivity',ct,v,f,*table,recorder.WAIT)
    yield scenario('former wait',9964,3.46,2.,3.8,1.6,1900,90)
    yield scenario('slow 5 V coefficient',9964,3.46,2.,4.,1.8,2300,110)
    yield scenario('nonlinear tail',9964,3.46,2.,3.8,1.6,1900,110,tail=1.)
    yield scenario('faster slew',8836,3.46,.4,3.8,1.6,1900,110)
    yield scenario('short preamble',9400,3.46,1.,3.8,1.6,1900,110,cycles=73)
    yield scenario('clock error',9400,3.46,1.,3.8,1.6,1900,110,clock=401)


def run(dest):
    rows=[dict(within=passes(r),**r)for r in trials()]
    require(all(r['within']==(r['case']=='fitted sensitivity') for r in rows),'SD limits')
    write(dest/'sd-ramp-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]))
