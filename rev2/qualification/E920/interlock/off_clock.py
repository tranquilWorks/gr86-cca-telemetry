"""Independent phase challenge on an open SD clock, including a high start."""
from itertools import product
from math import ceil,exp,log,pi,sqrt
from check import require

V=3.46
BUS_MIN=2.7
PULL=22000*1.033
LIMIT_NS=10000.


def equivalent(db,hz):
    # If all measured feedthrough were from a series C driving 50 ohms,
    # invert |jwRC/(1+jwRC)|. Do not claim this as a part specification.
    k=10.**(db/20.)
    return 1.e12*k/(2*pi*hz*50.*sqrt(1.-k*k))


def bound(ohm,cl,cx,q,leak,rail):
    # Each completed low/high pair contributes no more than one rising
    # step. A negative term between two positive terms weighs at least as
    # much as the earlier positive one. This holds with arbitrary spacing.
    cap=cl+cx
    kick=q/cap
    step=V*cx/cap
    bias=ohm*leak*1.e-6
    tau=ohm*cap*.001
    def time(limit):
        gap=limit-step-bias
        return max(0.,tau*log((V+kick-bias)/gap)) if gap>0. else None
    return dict(pull_hi_ohm=ohm,card_load_pF=cl,cross_pF=cx,open_pC=q,positive_leak_uA=leak,
           card_rail_V=rail,steady_bias_V=bias,step_V=step,kick_V=kick,tau_ns=tau,
           high_open_plus_kick_V=V+kick,finite_VIL_bound=bias+step<.25*rail,
           guaranteed_VIL_ns=time(.25*rail),leak_and_step_to_300mV_V=.30-bias-step,
           low_to_high_gap_V=.375*rail-step-kick,steady_VIL_spare_V=.25*rail-step-bias)


def crossings(f,duty,fraction,initial,cl,cx,ohm,leak,q,rail):
    # The receiver may have a threshold anywhere in the uncertain band.
    # A crossing interval [pre,post] at each positive edge is a possible
    # new clock. Sweep a single, fixed threshold across all such intervals.
    period=1000./f
    high=period*duty
    low=period-high
    cap=cl+cx
    step=V*cx/cap
    bias=ohm*leak*1.e-6
    tau=ohm*cap*.001
    initial_v=V if initial=="high" else .1*V
    start=initial_v+q/cap
    a=exp(-high/tau)
    b=exp(-low/tau)
    if initial=="high":
        first=low+high*fraction
        level=bias+(start-bias)*exp(-first/tau)-step*b
    else:
        first=low*fraction
        level=bias+(start-bias)*exp(-first/tau)
    lo=.25*rail
    hi=.625*rail
    intervals=[]
    hit=-1.
    count=0
    # Tail cutoff is exact for the stationary monotone sequence. Never
    # discard a rising sequence or one with an uncertain limiting crest.
    equilibrium=bias-step*b*(1.-a)/(1.-a*b)
    for j in range(1+ceil(LIMIT_NS/period)):
        t=first+j*period
        if t>LIMIT_NS:break
        expected=equilibrium+(bias+(start-bias)*exp(-first/tau)-
                 (step*b if initial=="high" else 0.)-equilibrium)*exp(-j*period/tau)
        require(abs(level-expected)<1.e-10,"clock recurrence")
        left=max(level,lo)
        right=min(level+step,hi)
        if left<right:
            hit=t
            count+=1
            intervals.extend(((left,1),(right,-1)))
        if level+step<lo and level>=equilibrium:break
        level=bias+((level+step-bias)*a-step)*b
    depth=worst=0
    threshold=0.
    for v,s in sorted(intervals): # do not count two intervals just touching
        depth+=s
        if depth>worst:
            worst=depth
            threshold=v
    return dict(host_MHz=f,high_fraction=duty,remaining_fraction=fraction,initial=initial,
                card_rail_V=rail,first_positive_ns=first,steady_peak_V=equilibrium+step,
                ambiguous_edges=count,latest_possible_ns=hit,maximum_same_threshold=worst,
                threshold_above_V=threshold)


def verify(emit):
    measured=[]
    for name,hz,db in (("TMUX1511",1.e5,-90.),("TMUX1511",1.e6,-75.),
                       ("TS3USB221A-Q1",250.e6,-41.),("TS3USB221A-Q1",250.e6,-40.)):
        measured.append(dict(device=name,fixture_ohm=50.,Hz=hz,dB=db,series_equivalent_pF=equivalent(db,hz)))
    emit("clock-inference",measured)
    require(.56<measured[1]["series_equivalent_pF"]<.57 and
            1.<measured[0]["series_equivalent_pF"]<1.01,"clock transfer hypothesis")
    rows=[]
    # Use the original R818 candidate against lower resistance trials.
    for ohm,cl,cx,q,leak,rail in product((4700*1.033,18000*1.033,21000*1.033,PULL),
              (5.,8.5677,11.55,16.,25.,40.),(.01,.13,.30,.57,1.01,4.),
              (0.,2.,10.),(2.5,12.5),(2.7,3.,3.46)):
        x=bound(ohm,cl,cx,q,leak,rail)
        cost=V*1.e6*(1/(ohm*.967/1.033)-1/(22000*.967))
        x.update(extra_CLK_high_uA=cost,extra_CLK_mean55_uA=.55*cost)
        rows.append(x)
    emit("clock-tail",rows)
    subset=[x for x in rows if x["pull_hi_ohm"]==PULL and x["card_load_pF"]>=8.5677 and
            x["cross_pF"]<=1.01 and x["open_pC"]<=2.]
    require(all(x["finite_VIL_bound"] and x["guaranteed_VIL_ns"]<LIMIT_NS and
                x["low_to_high_gap_V"]>0 for x in subset) and
            any(not x["finite_VIL_bound"] for x in rows if x["pull_hi_ohm"]==PULL and
                x["card_load_pF"]==5. and x["cross_pF"]==1.01),"arbitrary host toggle envelope")
    # Independently oppose the cap extrema for a continuous envelope.
    step_max=V*1.01/(8.5677+1.01)
    bias_max=PULL*12.5e-6
    bound_ns=PULL*(40.+1.01)*.001*log((V+2./8.5677)/(BUS_MIN*.25-bias_max-step_max))
    require(0<bound_ns<LIMIT_NS,"open clock envelope")
    samples=[]
    for ohm,cl,cx,leak,f,initial in product((21000*1.033,PULL),(8.5677,16.,25.,40.),
                            (.13,.57,1.01),(2.5,12.5),(.3216,10.05,20.10),("low","high")):
        trials=[]
        for phase,duty,q in product(range(17),(.45,.50,.55),(-2.,0.,2.)):
            z=crossings(f,duty,phase/16.,initial,cl,cx,ohm,leak,q,BUS_MIN)
            z["kick_pC"]=q
            trials.append(z)
        for metric in ("latest_possible_ns","maximum_same_threshold"):
            w=max(trials,key=lambda t:t[metric])
            samples.append(dict(pull_hi_ohm=ohm,card_load_pF=cl,cross_pF=cx,positive_leak_uA=leak,
                         trial_count=len(trials),criterion=metric,**w))
    emit("clock-recross",samples)
    true=[x for x in samples if x["pull_hi_ohm"]==PULL and x["initial"]=="high"]
    require(len(samples)==576 and all(x["latest_possible_ns"]<bound_ns for x in samples) and
            all(any(x["maximum_same_threshold"]>=3 for x in true if x["host_MHz"]==f and
                    x["cross_pF"]==1.01) for f in (10.05,20.10)) and
            any(x["maximum_same_threshold"]>=3 for x in samples if x["pull_hi_ohm"]<PULL),
            "threshold ambiguity must remain observable")
    print("Passive high-tail bound ns, possible recross ns/count",bound_ns,
          max(x["latest_possible_ns"] for x in true),max(x["maximum_same_threshold"] for x in true))
