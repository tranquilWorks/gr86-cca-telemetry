"""Electrical warning, command launch, mask latency and interrupted write screens."""
from itertools import product
from math import exp, log
from check import require
from veto import RMAX
from levels import dividers


def timing(emit):
    sweep=[]
    for cmp_ns,control,pg,bus,mode in product((100,500,1000,3000,10000),
            (10,25,50,100),(50,250,500),(15,25,50,100),("requested","release-race")):
        # Ramp-delay upper estimate from the divider time constant, after a
        # separate 10 mV overdrive allocation. Fast steps need their own test.
        monitor=(9550*control+17000*1.5)*.001
        trip=150*pg*.001*log((3.46-.175)/(.8-.175))
        latch=5.9+7.5
        # Q drives ON through S4. If GPIO42 also falls, channel 4 can
        # open before Q falls. Charge then has to leave through R810.
        if mode=="requested":
            discharge=20+(RMAX+105)*bus*.001*log((3.46-.15)/(.45-.15))
        else:
            # Treat both loads as a single downstream load and include
            # the S4 release. Compare separately with an actual two-pole RC.
            discharge=80+(7680*1.0125+RMAX)*(bus+control)*.001*log((3.46-.15)/(.45-.15))
        total=monitor+cmp_ns+trip+latch+discharge+80
        exact=total if mode=="requested" else total-discharge+80+fall(control,bus)
        fitted=cmp_ns<=500 and pg<=250 and bus<=25 and control<=25
        sweep.append(dict(case=mode,allocation=fitted,monitor_ON_pF=control,PG_pF=pg,SEL_pF=bus,
                divider_ns=monitor,comparator_ns=cmp_ns,PG_sink_ns=trip,latch_ns=latch,
                SEL_discharge_ns=discharge,two_pole_us=exact*.001,TMUX_break_ns=80,total_us=total*.001,
                active_limit_us=1.3 if mode=="requested" else 2.2,
                active_two_pole_spare_ns=(1300 if mode=="requested" else 2200)-exact,
                assumed_us=1.3 if mode=="requested" else 3.0,
                spare_ns=(1300 if mode=="requested" else 3000)-total))
    emit("delay",sweep)
    for state in ("requested","release-race"):
        values=[r for r in sweep if r["case"]==state]
        require(min(r["spare_ns"] for r in values if r["allocation"])>0
                and min(r["spare_ns"] for r in values)<0,"inhibit delay")
        require(max(r["two_pole_us"] for r in values if r["allocation"])<=2.45 and
                min(r["active_two_pole_spare_ns"] for r in values if r["allocation"])>0,"two-pole")
        print(state,"worst two-pole delay us",max(r["two_pole_us"] for r in values if r["allocation"]))
        print(state,"worst delay under assumed loads us",
              max(r["total_us"] for r in values if r["allocation"]))

    data=[]
    for trip,exit_v,slew,delay in product((dividers(3.)[1],dividers(3.11605)[1],dividers(3.11605)[0],dividers(3.46)[0]),
                    (5.90786,6.,6.25,6.5),(.02,.1,.25,1.),(1.3,2.2,2.5,3.,10.)):
        # Compare a forced inlet slew with capacitor-only constant-power fall.
        # They are alternative disturbances, never additive hold-up time.
        energy=.5*7.805*(trip**2-exit_v**2)
        available=(trip-exit_v)/slew
        data.append(dict(warn_V=trip,first_departure_V=exit_v,slew_V_us=slew,
                   inhibit_us=delay,ramp_us=available,ramp_spare_us=available-delay,
                   inlet_C_uF=7.805,energy_uJ=energy,power_W=6.02875,
                   discharge_us=energy/6.02875,discharge_spare_us=energy/6.02875-delay))
    emit("slack",data)
    require(any(r["ramp_spare_us"]<0 for r in data) and
            any(r["discharge_spare_us"]<0 for r in data),"negative hold-up controls")

    transfers=[]
    for freq,checks,mask,busy,gate in product((.32,10.,20.),(0.,.1,1.,20.),(0.,1.,20.,100.,1000.),
                                              (0.,5000.,250000.),(1.3,2.2,2.5,3.,10.)):
        # A coincident first sampling edge consumes no full clock period.
        # Include the adverse oscillator sign independently of the delay.
        command=48/freq
        fast=freq*1.005
        edges=1+int(gate*fast)
        earliest=47/fast
        block=(1+4096+16+1)/freq
        cpu=checks+mask
        # A stale foreground check at t=0 can coincide with a controller
        # launch. Already-clocked command/data may need only one more bit.
        transfers.append(dict(clock_MHz=freq,check_to_launch_us=checks,mask_us=mask,busy_us=busy,
            software_last_launch_us=cpu,command_us=command,data512_us=block,
            software_last_block_end_us=cpu+command+block,software_busy_end_us=cpu+command+block+busy,
            hardware_last_edge_us=gate,fast_clock_MHz=fast,earliest_new_CMD_end_us=earliest,
            possible_clock_edges=edges,fresh_CMD_can_finish=edges>=48,pending_can_finish=True,
            CPU_spare_after_inhibit_us=gate-cpu,
            complete_transfer_spare_us=gate-cpu-command-block-busy,commit_credit=False))
    emit("race",transfers)
    require(all(r["complete_transfer_spare_us"]<0 for r in transfers)
            and any(r["fresh_CMD_can_finish"] for r in transfers)
            and all(not r["fresh_CMD_can_finish"] for r in transfers if r["hardware_last_edge_us"]<=2.2),
            "hardware command aperture")

    decay=[]
    for rev,steered,injection,high in product(("190","191"),(0.,.156),(0.,11.,13.,100.,300.),(-1,1)):
      active=rev=="191"
      r=1050.*(1+.0125*high) if active else 1000*(1.+.033*high)
      for nominal in (8.,12.,(34.632 if active else 34.476),(54.632 if active else 54.476)):
        c=nominal+steered
        equilibrium=r*injection/1e6
        def rail(ms):
            return equilibrium+(3.46-equilibrium)*exp(-ms*1000/(r*c))
        decay.append(dict(stage=rev,socket_uF=nominal,C806_uF=steered,effective_uF=c,
                 R809_ohm=r,backfeed_uA=injection,at4p2_V=rail(4.2),at140_V=rail(140),
                 at150_V=rail(150),at560_V=rail(560),final_V=equilibrium,
                 margin140_mV=(.3-rail(140))*1000))
    emit("decay",decay)
    require(min(r["margin140_mV"] for r in decay if r["stage"]=="190" and r["socket_uF"]<=34.476
                and r["backfeed_uA"]==0)>230 and
            min(r["margin140_mV"] for r in decay if r["stage"]=="190" and r["socket_uF"]<=34.476
                and r["backfeed_uA"]<=11)>219 and min(r["margin140_mV"] for r in decay)<0,
                "additional steered charge")
    require(max(r["at140_V"] for r in decay if r["stage"]=="191"
                and r["socket_uF"]<=34.632 and r["backfeed_uA"]<=13)<.10,
            "including driven clamp")


def fall(on_pF=25.,bus_pF=25.,r810=7680*1.0125,r811=RMAX):
    """Upper solution for both floating nodes after S4 opens. R in Ω, t in ns.
    Inject 7 uA into SEL and an additional 2.01 uA into ON. The initial
    potential is the largest supply on ON plus R811 leakage on SEL. No comparator sink credit.
    """
    from math import sqrt
    i,j=2.01e-6,7e-6
    on=on_pF*.001
    bus=bus_pF*.001
    trace=1/r810/on+1/r811/on+1/r811/bus
    determinant=1/r810/r811/on/bus
    gap=sqrt(trace*trace-4*determinant)
    slow,fast=(trace-gap)*.5,(trace+gap)*.5
    final=(i+j)*r810+j*r811
    v0=3.46+j*r811
    a=fast*(v0-final)/(fast-slow)
    b=v0-final-a
    def sense(t):
        return final+a*exp(-t*slow)+b*exp(-t*fast)
    # The last falling threshold crossing is bracketed after the lone peak.
    lo,hi=0.,1e6
    require(sense(lo)>.45 and sense(hi)<.45,"selector discharge")
    for k in range(60):
        mid=(lo+hi)*.5
        if sense(mid)>.45:
            lo=mid
        else:
            hi=mid
    return hi
