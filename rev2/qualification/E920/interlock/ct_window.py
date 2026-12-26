"""Independent duration checks for the MR/SENSE cascade and floated request."""
from itertools import product
from math import exp, log
from check import require
from permission import TOP, RAW, FRACTION


def delay(emit):
    # TI datasheet TPS3890-Q1 §8.3.1. RCT=200 ohms and the
    # no-capacitor increment are typical. Test 5x, 50x and 100x pull-down
    # resistance, ordered SENSE/MR releases and an independently loaded
    # CT probe with nonlinear current. Include the timing capacitors once.
    data=[]
    for case,c,v,i,board,probe in product(
        (("normal",12.,0.,200.),("late",28.,11.,1000.),("50x",12.,0.,10000.),("residual",12.,0.,20000.),
         ("slow-rise",28.,50.,200.),("slow-timer",28.,11.,200.)),
        (241.08,250.92),(1.17,1.29),(.90,1.35),(-.025,.025,.050,.100),(0.,10.,100.,1000.)):
        label,sensor,ramp,ohm=case
        cap=c+(.100 if label=="slow-timer" else 0.)
        initial=3.49*exp(-sensor*1.e6/(ohm*cap))+max(-board,0.)*1.e-6*ohm
        if initial>v:
            release=0.
        elif not probe:
            release=cap*(v-initial)/(i-board)
        else:
            asymptote=(i-board)*probe
            release=(cap*probe*log((asymptote-initial)/(asymptote-v))
                     if asymptote>v else 1.e6)
        # Guard both ends. Debit no fixed delay at the fast edge,
        # 25 us nominal, propagation, startup and pin release at slow.
        extra=.500 if label=="slow-timer" else .050
        upper=release+sensor+ramp+extra
        data.append(dict(mode=label,C_nF=cap,VCT=v,ICT_uA=i,board_nA=board*1000,
             CT_probe_Mohm=probe,discharge_ohm=ohm,initial_CT_V=initial,
             gap_SENSE_to_primary_ms=ramp,primary_ms=sensor,extra_ms=extra,
             delay_MR_ms=release,delay_SENSE_ms=upper,
             slow_mV_per_ms=1000.*(i-board-v/probe if probe else i-board)/cap,
             early_spare_ms=release-180.,late_spare_ms=420.-upper,
             max_extra_ramp_ms=420.-upper+ramp))
    emit("timer-cascade",data)
    active=[r for r in data if r["mode"] in ("normal","late","slow-timer")
            and r["board_nA"]<=25. and not r["CT_probe_Mohm"]]
    require(min(r["early_spare_ms"] for r in active)>0. and min(r["late_spare_ms"] for r in active)>0.
            and max(r["initial_CT_V"] for r in active)<.006
            and any(r["early_spare_ms"]<0 for r in data if r["mode"]=="residual")
            and any(r["late_spare_ms"]<0 for r in data if r["mode"]=="late" and r["CT_probe_Mohm"]==10.)
            and any(r["late_spare_ms"]<0 for r in data if r["mode"]=="slow-rise"),
           "reset window, charged restarts and instrument loading")
    print("Reset window earliest from MR and latest from SENSE, ms",
           min(r["delay_MR_ms"] for r in active),max(r["delay_SENSE_ms"] for r in active))
    # U802.1 is already open on RAW low. With no MCU output the rising
    # reroute must see a low clock, even when permission was previously
    # driven. This is a pulldown, not a guarantee against a debug fixture.
    rows=[]
    for cap,bias,pull,v0 in product((25.,35.,80.,250.),(7.05,13.,13.5,15.,25.),
            (0.,45000.,100000.,1.e6),(TOP,TOP+.30)):
        g=1./(RAW*(1.+FRACTION))
        gp=1./pull if pull else 0.
        end=(bias*1.e-6+TOP*gp)/(g+gp)
        trigger=.80-.03
        settle=cap*1.e-6/(g+gp)*log((v0-end)/(trigger-end)) if end<trigger else 1.e9
        rows.append(dict(start_V=v0,load_pF=cap,source_uA=bias,pullup_ohm=pull,
                        final_V=end,threshold_V=trigger,fall_after_hi_Z_us=settle,
                        raw_hold_spare_ms=180.-settle*.001))
    emit("request-reset",rows)
    require(max(r["fall_after_hi_Z_us"] for r in rows if not r["pullup_ohm"] and
            r["source_uA"]<=13.5 and r["load_pF"]<=35.)<10. and
            any(r["raw_hold_spare_ms"]<0 for r in rows if r["pullup_ohm"]==45000.),
            "passive default and pullup fault")
