"""Complement the coupled RUN handoff with absolute detector and pad limits.

RUN and MR no longer share a conductor. The fast-feed assumption in
divider() starts AFTER a source step. Do not use it for a slow
undervoltage excursion, an unpowered MAX811 or the Q153 discharge.
"""
from math import log
from itertools import product
from inlet import require


def divider():
    # Retain the original unfiltered diagnostic at every signed input.
    # run_filter.py handles the populated C1415 and issued resistor set.
    # kOhm, uA, pF, us. Oppose line offsets, supply and the comparator
    # input error. R827 and R829 are in series, hence each endpoint
    # includes the corresponding ±1.25% on both. Sweep lower and
    # weak-bias arms independently. Stress 5 uA, ±5%, 50 pF as well.
    for v,h,group in product((0.,1.,1.70,1.80,2.376,3.,3.11605,3.46),
                             (.30,3.001,3.34,5.10),
                             ('installed','fast','heavy','leak','resistors','previous','previous-heavy')):
        line=1. if group=='fast' else 50. if 'heavy'in group else 25.
        drift=.05 if group=='resistors' else .0125
        weak=.05 if group=='resistors' else .025
        leaky=5. if group=='leak' else 1.
        for a,b,c,offset,err,bias in product((-1.,1.),repeat=6):
            rt=111.*(1.+a*drift)
            rb=(33.2 if group.startswith('previous')else 31.6)*(1.+b*drift)
            rw=750.*(1.+c*weak)
            vd=max(0.,v+.03*offset)
            hi=h+.080*err
            io=bias*leaky
            z=1./(1./rt+1./rb+1./rw)
            d=z*(hi/rt+vd/rw+.001*io)
            ix=(hi-d)*1000./rt
            i3=(vd-d)*1000./rw
            bot=d*1000./rb
            require(abs(ix+i3+io-bot)<1.e-9,'RUN_DIV current')
            upper=h>1.
            end=.610 if upper else .3704
            margin=(d-end if upper else end-d)
            # Initial 1.5 V or 0 V is the opposite precharged side
            # beyond any installed steady-state value. Do not clip a
            # never-crossing adversary into a valid zero delay.
            time=-1.
            initial=0. if upper else 1.5
            if margin>0.:
                time=.001*line*z*log((initial-d)/(end-d))
            # Keep the 1.75 us sensitivity even below the 1.8 V
            # electrical-characteristics range. At 1.70 V the upward
            # transition cannot release U1402: SENSE is below 3.024 V.
            # The downward test remains applicable at every rail.
            required=(v>=1.70 and (not upper or v>=1.80) and group in ('installed','fast'))
            yield dict(population="unfiltered_244",group=group,VDD=v,RUN=h,rail_V=vd,source_V=hi,RT_k=rt,RB_k=rb,RW_k=rw,
                   Cin_pF=line,IO_uA=io,eq_k=z,pin_V=d,load_uA=ix,weak_uA=i3,lower_uA=bot,
                   overdrive_reserve_mV=1000.*margin,ideal_step_us=time,
                   startup_injection_uA=max(0.,-i3),
                   design=required,within=0.<d<1.5 and 0.<=time<1.75 and
                   abs(ix)<50. and abs(i3)<5. and abs(bot)<50. and margin>0.)


def buffer():
    # Installed rail span and output under maximum retained load.
    # At 200 uA use the specified 5 V swing only conditionally on an
    # independent ≤.10 V installed result at the actual lower supply.
    # Repeat the weaker drive and opposing offsets without crediting
    # any pullup on release. A held-low MR consumes pull-up current.
    for v,offset,rail,error,rpu,load,c in product(
            (1.50,1.70,1.80,2.376,3.,3.11605,3.46),
            (.01,.03,.08),(.0,.01,.02,.04),(.10,.20,.30,.40),
            (30.,45.,90.,180.,1.e6),(.5,2.),(10.,30.,60.)):
        mr=max(0.,v-rail)
        low=offset+error
        high=mr-low
        vl=.3*(v-rail)-low
        vh=high-.7*(v+rail)
        isc=1000.*(v+rail+offset)/rpu+load
        # Require a measured 200 uA dynamic floor through the 30%
        # decision. This is a condition, not a guaranteed edge speed.
        # Start beyond the high supply. Account for available low
        # swing, full pull-up, load and pin charge.
        available=200.-isc
        target=.3*(v-rail)-offset
        fall=c*(v+rail+offset-target)/available if available>0. else -1.
        delta=.205-2.*rail-low
        # Preserve the 205 mV no-extra-current criterion at the
        # receiver. Check the 400 mV weaker-output controls separately.
        design=(v>=1.70 and 2.*rail+offset<=.100001 and error==.10 and
                rpu>=45. and load==.5 and c<=60.)
        yield dict(VDD=v,offset_V=offset,rail_V=rail,swing_V=error,pull_k=rpu,
                 leak_uA=load,Cout_pF=c,low_V=low,high_V=high,hold_uA=isc,
                 down_mV=vl*1000.,up_mV=vh*1000.,nonrail_mV=delta*1000.,
                 flight_us=fall,propagation_left_us=2.-fall,design=design,
                 within=min(vl,vh,delta)>0. and 0.<fall<2. and isc<200.)
