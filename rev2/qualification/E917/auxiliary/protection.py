"""Switch qualification and turnoff. Values in SI except where annotated."""
from itertools import product
import json
from math import exp, expm1, log, sqrt
from report import OLD, require, rows


def interlock(emit):
    variants(emit)
    data = rows("switch.csv")
    en = [r for r in data if r["pin"]=="U153.EN"]
    # The new FET is in series with the top resistor. Its channel is
    # incremental resistance here, rather than a source of logic voltage.
    hi, lo = [], []
    for s in en:
        rt = float(s["top_ohm"]) + .30
        rb = float(s["bot_ohm"])
        i = float(s["leak_nA"])*1e-9
        hi.append(.75*(1+rt/rb)+i*rt)
        lo.append(.65*(1+(rt-.30)/rb)+i*(rt-.30))
    # Worst opposing leakage, 50 mV of remote offset at RUN. 1 uA
    # gate allocation for each FET and 300 nA for U151 EN. Add a conditional 1 uA for U405 EN.
    rg, upper, lower = 1033., 6672.3, 7127.7
    require(abs(upper-6900*.967)<1e-6 and abs(lower-6900*1.033)<1e-6,"pull chain")
    voff = .350*lower/(967+lower) + 3.3e-6*967
    vlow = .450*lower/(967+lower) + 3.3e-6*967
    open_gate = .05+4.3e-6*lower
    gmin = (4.501-1.5-.05)*upper/(rg+upper) - 3.3e-6*rg
    gmax = (5.1+.05)*lower/(967+lower) + 3.3e-6*967
    max_en = max((3.46+1e-7*float(r["top_ohm"])) /
                 (1+float(r["top_ohm"])/float(r["bot_ohm"])) for r in en)
    ldo_min=gmin*(4700*.967)/(4700*.967+2200*1.033)-1.3e-6*2300
    ldo_max=vlow*(4700*1.033)/(4700*1.033+2200*.967)+1.3e-6*2300
    require(ldo_min>.9 and ldo_max<.4,"added U405 enable headroom")
    dc = 5.15/(upper+967) + 3.3e-6
    require(dc < .0008 and gmin-max_en>1.5 and max(hi)<3.10 and vlow<.56,"Q154")
    out = []
    for drive, nc, cutoff in product(("sink","lost-driver"),(1., 3., 6.),(10.,25.,55.)):
        # Until the gate is below 0.55 V credit no discharge of EN. Then
        # apply the 11 uA adverse leakage plus the EN input allocation.
        r = lower if drive=="lost-driver" else lower*rg/(lower+rg)
        end = open_gate if drive=="lost-driver" else vlow
        t = .001*r*nc*log((gmax-end)/(.55-end))
        e_rest = 11.1e-6*1002.5
        sense = 1.0025*log((max_en-e_rest)/(.56-e_rest))  # 1 nF EN budget
        spare = 50-t-sense-cutoff
        out.append(dict(drive=drive,combined_gate_nF=nc,reverse_delay_us=cutoff,
            gate_us=t,EN_us=sense,cutoff_margin_us=spare,dc_source_mA=dc*1e3,
            lost_gate_V=open_gate,gate_below_threshold_V=voff,gate_on_V=gmin,
            gate_hot_sink_V=vlow,U405_min_high=ldo_min,U405_max_low=ldo_max,max_bulk_EN_V=max_en,on_gate_margin_V=gmin-max_en-1.5,
            EN_off_V=e_rest,rise_early_V=min(lo),rise_late_V=max(hi),rise_margin_V=3.10-max(hi),
            result="within model" if spare>=0 else "miss"))
    require(any(r["result"]=="miss" for r in out)
            and all(r["cutoff_margin_us"]>0 for r in out if r["drive"]=="sink"
                    and r["combined_gate_nF"]<=3 and r["reverse_delay_us"]<=25),"gate controls")
    emit("enable",out)
    ok = [r["cutoff_margin_us"] for r in out if r["drive"]=="sink"
          and r["combined_gate_nF"]<=3 and r["reverse_delay_us"]<=25]
    print("Q154 conditional gate Vgs headroom %.4f V. Active sink cutoff spare %.3f us"
          % (gmin-max_en-1.5, min(ok)))


def pair(c,b,series,discharge,off):
    # Worst pre-cutoff backfeed with a still-conducting Q155. Omit both
    # bleeds pre-cutoff. Residual U153 reverse current follows turnoff.
    v = 3.46
    j, k, h = 1/(series*b), 1/(series*c), 1/(discharge*c)
    s = h+j+k
    delta = sqrt(s*s-4*h*j)
    slow = 2*j*h/(s+delta)
    fast = .5*(s+delta)
    a, d = v*(fast-h)/delta, v*(h-slow)/delta
    f, g = v*fast/delta, -v*slow/delta
    def value(t):
        m, n = exp(-slow*t), exp(-fast*t)
        return a*m+d*n, f*m+g*n
    def integral(x,y):
        return (-x*x*expm1(-2*slow*off)/(2*slow) - y*y*expm1(-2*fast*off)/(2*fast)
                -2*x*y*expm1(-s*off)/s)
    x,y = value(off)
    u,w = value(min(off,log(fast/slow)/delta))
    p = integral(a,d)/discharge
    q = integral(f-a,g-d)/series
    error = abs(.5*((c+b)*v*v-c*x*x-b*y*y) - p - q)
    require(error < 1e-12 and x<=y+1e-10,"shutdown energy balance")
    floor = 11e-6*discharge
    t = off+discharge*c*log((x-floor)/(.30-floor))
    # Include only the post-cutoff energy to 0.30 V plus the full
    # remaining local capacitor energy. Bound added injection by Vmax.
    total = p+.5*c*x*x+max(t-off,0)*11e-6*v
    return t,x,y,(u-w)/series,q,total,error


def shutdown(emit):
    cap = sum(float(r["maximum_uF"]) for r in rows("U151-capacitors.csv"))
    require(abs(cap-149.292)<1e-5 and cap+.156<150.,"C206 separate, add C169")
    legacy = json.loads((OLD/"CRM-screen.json").read_text())
    fw = max(float(r["freewheel_ms"]) for r in rows("CRM-release.csv")
             if float(r["Vin_upper_V"])<=5.1 and float(r["backfeed_uF"])==0)
    require(fw<4.2 and legacy["upper_bounds"]["isolated"]["above_300mV_ms"]>4.2,"CRM stress")
    out = []
    for bank,delay,bulk in product((40.,50.,95.7,150.,300.,312.),(0.,10.,50.,1000.),(304.64,544.,680.,816.,1432.08)):
        choices=[]
        for r165, qpath, rs in product((4.418,4.982),(.001,.75),(4.418,5.732)):
            t,x,y,back,q,e,err = pair(bank*1e-6,bulk*1e-6,rs,r165+qpath,delay*1e-6)
            choices.append((t,x,y,back,q,e*r165/(r165+qpath),e*qpath/(r165+qpath),err))
        high = max(choices)
        # Add the turnoff time even to the magnetic-energy-only envelope.
        # For a guaranteed reverse-blocked path the local bank may retain
        # its entire initial charge up to this instant.
        blind = (delay*1e-3 + .150 + 5.732*bank*.001*log((3.46-.000064)/(.30-.000064)))
        out.append(dict(local_uF=bank,C206_uF=bulk,cutoff_us=delay,rail_at_cut_V=high[1],
            C206_at_cut_V=high[2],reverse_peak_A=min(g[3] for g in choices),
            branch_mJ=1e3*max(g[4] for g in choices),R165_mJ=1e3*max(g[5] for g in choices),
            Q152_and_other_mJ=1e3*max(g[6] for g in choices),
            worst_residual_J=max(g[7] for g in choices),decay_ms=high[0]*1e3+.150,
            blind_ms=blind,blind_margin_ms=4.2-blind,reverse_floor_V=11e-6*1033,
            initial_816_or_less=544<=bulk<=816 and 50<=bank<=150,
            delay_ok=delay<=50,decay_ok=blind<=4.2))
    fitted=[r for r in out if r["initial_816_or_less"] and r["delay_ok"]]
    require(all(r["decay_ok"] for r in fitted) and any(not r["decay_ok"] for r in out),"decay challenge")
    emit("decay",out)
    restart=[]
    for c,t in product((304.64,544.,680.,816.,1432.08),(5.,50.,140.,560.,1000.)):
        for state,lim in (("Q155 on",.40),("Q155 open",340.89)):
            # Worst positive injection 11 uA. Allow one millisecond of
            # no bleed for reset and gate transition. Vc cannot exceed
            # initial 3.46 here without an unmodeled path.
            r=1002.5+lim
            v=r*11e-6 + (3.46-r*11e-6)*exp(-(t-1)*1e3/(r*c))
            restart.append(dict(C206_uF=c,off_ms=t,mode=state,remaining_V=v,
                earliest_trip_margin_V=2.583367804-v,connect_margin_V=3.20-v,
                reverse_if_early_A=max(v-2.583367804,0)/(lim+4.418),normal=t>=140 and 544<=c<=816))
    require(min(r["connect_margin_V"] for r in restart if r["normal"])>0 and
            min(r["earliest_trip_margin_V"] for r in restart if r["normal"])<0,"reconnect")
    emit("unshunted",restart)
    print("Fitted conditional decay max %.4f ms. Reverse %.4f A. CRM freewheel reference %.4f ms"
          % (max(r["blind_ms"] for r in fitted), min(r["reverse_peak_A"] for r in fitted),fw))
    print("No-shunt control rearm spare at 3.20 V %.4f V, earliest trip %.4f V" %
          tuple(min(r[k] for r in restart if r["normal"]) for k in ["connect_margin_V","earliest_trip_margin_V"]))

def variants(emit):
    # Lost-driver has no pull through R159. Compare combinations at
    # worst source loading, gate drive and open-RUN RC separately.
    opts=[]
    for series,upper,lower in ((1000,2200,4700),(910,2200,4700),(680,2200,4700),
                               (1000,2000,4300),(910,1910,4020),(910,1500,3300),
                               (680,1300,2700)):
        chain=upper+lower
        dmin=chain*.967
        dmax=chain*1.033
        dc=5.15/(.967*(series+chain))+3.3e-6
        edge=5.15/(series*.967)
        gate=2.951*dmin/(dmin+1.033*series)-3.3e-6*series*1.033
        start=5.15*dmax/(dmax+.967*series)+3.3e-6*series*.967
        # Include U154 open contamination and ground displacement.
        end=.05+4.3e-6*dmax
        endtime=3e-3*dmax*log((start-end)/(.55-end))
        opts.append(dict(R159=series,R166=upper,R167=lower,source_uA=dc*1e6,max_initial_mA=edge*1000,
                         gate_V=gate,gate_fall_us=endtime,after_EN_us=50-.45-endtime,
                         complete_25us_margin=50-.45-endtime-25,
                         dc_and_edge_ok=dc<=.00080 and edge<.006 and gate>=2.5))
    emit("retune",opts)
    require(opts[0]["dc_and_edge_ok"] and
            all(x["complete_25us_margin"]<0 for x in opts if x["dc_and_edge_ok"]),"divider challenge")
    # Physical bank mismatch against the former, nearly lossless leg.
    # Model nominal steady DC with the same signs as retry-HOLD.csv.
    mismatch=[]
    for bus,bleed,leak,r158,r171 in product((3.20,3.35,3.46),(990.,997.5),
                    (11.,428.4,439.4,500.),(4.448,5.332),(319.11,340.89)):
        i=leak*1e-6
        tap=(bus-i*r158)*bleed/(bleed+r158)
        cell=tap-i*r171
        mismatch.append(dict(bus_V=bus,R168=bleed,leak_uA=leak,R158_path=r158,
                            R171=r171,tap_V=tap,cell_V=cell,tap_to_cell_mV=1e3*(tap-cell),
                            bank_mV=1e3*(bus-cell),mismatch_margin_mV=2-1e3*(bus-cell),
                            support_mA_at_100mV=100/(r158+r171),legacy_2mV=bus-cell<.002))
    require(all(not r["legacy_2mV"] for r in mismatch),"bank mismatch blocker")
    emit("mismatch",mismatch)
    print("Mismatch mV",min(r["bank_mV"] for r in mismatch),max(r["bank_mV"] for r in mismatch),
          "all miss the former 2 mV readiness witness.")
