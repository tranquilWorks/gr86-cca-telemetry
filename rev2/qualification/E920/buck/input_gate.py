"""Independent U1402 level and sequencing limits. No timing assumptions waived."""
from itertools import product
from math import log
from pathlib import Path
import sys
from inlet import write,require

FALL=3.07*1.015
ENTER=FALL*1.025
LEAK=16.85e-6
LEG=180000.
RETURN=180000.
# Independent component, contact and temperature spread.
UP=LEG*1.035
DOWN=RETURN*.965
SKEW=.030
TAU0=1./(1./UP+1./(RETURN*1.035))


def levels():
    # Independent signs for the rising decision, worst low on each open
    # drain and full MCU series loss, also when the monitor is clamping.
    for supply,mr,leak,bias in product((3.,3.11605,3.25,3.46),(45000.,90000.,180000.,1e15),
                                  (LEAK,40.e-6,100.e-6),(-.030,0.,.030)):
        up=1/(4700*1.033)
        down=1/(22000*.967)
        source=supply*up+(supply+bias)/mr-leak
        v=source/(up+down+1/mr+1/(LEG*.965))
        # A shorted branch is the worst loading on CORE. Bound EN with
        # that same PG value even after RESET has become high impedance.
        high=(source-.5e-6)/(up+down+1/mr+1/((LEG+RETURN)*.965))
        sensor=((v-SKEW)/UP-.5e-6)/(1/UP+1/DOWN)-SKEW
        sink=supply/(4700*.967)+(supply+bias)/mr+leak
        low=sink/(1/150+1/(4700*.967)+1/mr+1/(22000*1.033))
        off=((low+SKEW)/(LEG*.965)+.5e-6)/(1/(LEG*.965)+1/(RETURN*1.035))+SKEW
        # No low result relies on the 90k nominal value.
        mcu=v-.75*(supply+.030)-1033*leak
        activate=v-.7*(supply+.030)
        present=(leak==LEAK)
        checks=[mcu,activate,sensor-.83,.3*(supply-.03)-low,.55-low,
                .67-off,.001-sink,.67-.4-SKEW]
        yield dict(VCC=supply,MR_ohm=mr,offset_V=bias,leak_uA=leak*1e6,
            held_PG=v,high_PG=high,PG_MCU_spare_mV=mcu*1.e3,MR_spare_mV=activate*1.e3,
            EN_high=sensor,EN_rise_spare=sensor-.83,PG_sink_mA=1e3*sink,PG_low=low,
            PG_LOW_room_mV=1e3*(.55-low),passive_off=off,EN_low_room=.67-off,
            RESET_sink_uA=((supply+.030)/(LEG*.965)+.2e-6)*1.e6,
            settled_uA=((supply+.030)/((LEG+RETURN)*.965)+.2e-6)*1.e6,
            MR_low_spare=.30*(supply-.030)-low,EN_hold_spare=.67-.4-SKEW,
            design=present,within=min(checks)>0.)


def milestones():
    data=list(levels())
    normal=[r for r in data if r['design']]
    high=min(r['EN_high']for r in normal)
    low=max(r['passive_off']for r in normal)
    for ramp,runwait,c,td,od,sd in product((1.,2.2),(0.,1.),(1.,5.,25.,50.,100.),
                    (0.,8.,12.,28.,80.),(2.,5.),(0.,.30)):
        # CPU earliest held/reset over the monitored trip. The two
        # samples of the PG and timer must both qualify for the full tD.
        sense=runwait+ramp*ENTER/3.46
        core=runwait+ramp*.93+od
        discharge_us=TAU0*c*1.e-6*log((3.46-low)/(.67-low))
        rise_us=TAU0*c*1.e-6*log(high/(high-.83))
        on=max(sense,core)+td+sd+rise_us*.001
        earliest=max(sense,core)+td
        boot=runwait+ramp*(3.07*.985)/3.46+180.
        sample=boot-on-2.3
        yield dict(ramp_ms=ramp,delay_ms=runwait,pg_assert_after_93pct_ms=od,
          C_pF=c,CT_open_ms=td,tSD_ms=sd,
          SENSE_enter=ENTER,SENSE_hold=FALL,SENSE_valid_ms=sense,CORE_ms=core,
          EN_static=high,EN_rise_us=rise_us,passive_off_us=discharge_us,
          earliest_enable_ms=earliest,enable_ms=on,spare_after_11ms_ms=earliest-11.,
          reset_earliest_ms=boot,through_2p3ms_excitation=sample,
          design=(td in (12.,28.) and c<=50.),timing_ok=earliest>11. and sample>0.)


def drops():
    # These are explicit pulse families, not characterized minima of
    # glitch rejection. A pulse is acted on if it persists for the entire
    # chosen aperture and delay. A propagation-time miss is labelled.
    hi=3.46
    lo=max(r['passive_off']for r in levels()if r['design'])
    for trigger,aperture,prop in [('MR',.05,.5),('MR-long',.25,1.),('MR-missed',.5,50.),
                                  ('SENSE',5.,50.),('SENSE-slow',10.,100.)]:
        for c,td,duration,gap in product((1.,5.,25.,50.,100.),(12.,28.),
                 (.01,.05,.10,.50,1.,5.,50.,100.,1000.),(10.,500.,11000.,30000.)):
            response=max(aperture,prop)
            active=duration>=response
            tc=TAU0*c*1.e-6
            natural=tc*log((hi-lo)/(.67-lo)) if trigger.startswith('MR') else 1e12
            off=min(natural,response if active else 1e12)
            # Hysteresis release and a second disturbance. A fresh timer
            # is required after the last accepted low. An unrecognized
            # pulse provides no reset-extension credit.
            first=duration+td*1.e3
            second=duration+gap
            release=second+duration+td*1.e3
            yield dict(trigger=trigger,aperture_us=aperture,prop_us=prop,duration_us=duration,
                C_pF=c,CT_ms=td,gap_us=gap,reset=active,
                passive_us=natural if natural<1e10 else '',
                EN_off_us=off if off<=duration else '',
                unextended_cut=(not active and natural<=duration),
                first_enable_us=first if active and first<second else '',
                next_permitted_us=release if active else '',
                extension_us=release-(second+duration)if active else 0.,
                full_delay=active and release-second-duration>=td*1.e3-1.e-8)


def por():
    # Include externally driven MCU-side current in the PG leakage,
    # and direct injection from the 5 V regulator in EN leakage. Below
    # 1 V give the supervisor no pull-down credit. PG high impedance is
    # the critical control during residual logic power.
    for v,pg,leak,r in product((0.,.30,.67,.77,.85,.99,.999999,1.,1.2,1.69,1.70,3.46),
                             ('sinking','open'),(.2e-6,.5e-6,1.e-6,1.5e-6,3.e-6,5.e-6),
                             (137.e3,180.e3,267.e3,1.e15)):
        src=v/(4700*.967)+(v+SKEW)/45000.+LEAK+leak
        a=src/(1/(4700*.967)+1/(22000*1.033)+1/45000.+(1/150. if pg=='sinking'else 0.))
        # Allow two independent ground offsets. The high impedance
        # threshold current is the signed sum injected into SENSOR_ENABLE.
        top=LEG*.965
        bottom=r*1.035
        den=1/top+1/bottom
        forecast=((a+SKEW)/top+leak)/den+SKEW
        sink=(a+SKEW)/top+leak
        threshold=(.67-SKEW)*den-(a+SKEW)/top
        lim=0. if v<1. else 15.e-6 if v<1.7 else .001
        controlled=lim>0. and sink<=lim
        volt=min(forecast,(.25 if v<1.7 else .4)+SKEW) if controlled else forecast
        yield dict(VDD=v,PG=pg,R1406=r,positive_uA=leak*1e6,raw=forecast,source_uA=sink*1.e6,
               all_OD_absent_off_mV=(.67-forecast)*1.e3,all_OD_absent_rise_mV=(.77-forecast)*1.e3,
               specified_uA=lim*1.e6,clamped=controlled,upper_V=volt,critical_uA=threshold*1.e6,
               off_spare_mV=1e3*(.67-volt),inhibited=volt<.67,can_start=volt>=.77,
               design=(r==RETURN and leak<=.5e-6))


def prebias():
    # Bound a high-impedance or unpowered EN input. Treat the listed
    # currents as hypotheses when either IC is outside its normal range.
    for v,reverse,lmt,top,ret in product((0.,.50,.99,1.7,3.,3.46),
              (-.5e-6,.2e-6,.5e-6,1.5e-6,5.e-6),(0.,16.85e-6),
              (LEG*.965,LEG*1.035),(RETURN*.965,RETURN*1.035)):
        up=4700*1.033
        dn=22000*1.033
        conduct=1./up+1./dn
        # Independent two-node solve. No credit for protective diode
        # clipping. R508 can back-feed an unpowered 3.3 V rail.
        g=1./top
        num=1./ret+g
        en=(reverse+g*(v/up+lmt)/(conduct+g))/(num-g*g/(conduct+g))
        pg=(v/up+lmt+g*en)/(conduct+g)
        err=abs((v-pg)/up+lmt+reverse-pg/dn-en/ret)
        yield dict(VCC=v,injected_uA=reverse*1.e6,shared_uA=lmt*1.e6,
            top=top,bottom=ret,EN=en,PG=pg,to_rail_uA=(pg-v)*1.e6/up,
            low_guard_mV=(.67-en)*1.e3,high_guard_mV=(en-.83)*1.e3,
            abs_low_V=en+.30,below_vdd_plus300mV=v+.3-en,conservation_pA=err*1.e12)


def run(dest):
    for name,fun in [('gate',levels),('delay',milestones),('interrupt',drops),('por',por),('preload',prebias)]:
        q=list(fun())
        write(dest/('pwm-'+name+'-HOLD.csv'),q)
        print(name,len(q))


if __name__=='__main__':run(Path(sys.argv[1]))
