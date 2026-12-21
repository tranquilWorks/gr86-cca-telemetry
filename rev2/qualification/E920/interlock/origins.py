"""Keep the electrical trigger distinct from the start of source loss."""
from collections import defaultdict
from itertools import product
from math import floor
from check import require
from life import extended
from path import read


def origins(emit):
    points=defaultdict(list)
    for q in read("watch-ingress"):
        points[q["group"],q["row"]].append((float(q["time_after_source_edge_us"]),float(q["VIN5_V"])))
    edges=read("watch-ingress-edges")
    require(len(points)==len(edges)==12,"loaded ignition and F1 traces")
    rows=[]
    for q in edges:
        p=points[q["group"],q["row"]]
        event=float(q["event_us"])
        require(event==(0. if q["trigger"]=="IGN source edge" else float(q["first_F1_low_us"])),
                "source timebase")
        require(all(a[0]<b[0] for a,b in zip(p,p[1:])),"record ordering")
        def bracket(level):
            # Kept waveform samples bracket the event even when the earlier
            # solver used a finer step. Add 1 ns at both edges for rounding.
            j=next(i for i,(_,v) in enumerate(p) if v<=level)
            require(j>0 and p[j-1][1]>level,"crossing")
            return p[j-1][0]-event-.001,p[j][0]-event+.001
        early=extended(3.46)[2]+.008+.042
        late=extended(3.11605)[1]-.008-.040
        first=bracket(early)[0]
        final=bracket(late)[1]
        six,after=bracket(6.)
        require(six<=float(q["VIN5_6.0_us"])<=after and 0.<first<final<six,
                "loaded input timebase")
        for freq,delay in product((.320,10.,20.),(1.3,2.2,3.,10.)):
            last=final+delay
            for origin,when in (("source or F1",0.),("earliest permitted warning",first),("latest warning crossing",final)):
                window=last-when
                edges_max=1+floor(window*freq*1.005)
                rows.append(dict(group=q["group"],row=q["row"],event=q["trigger"],from_marker=origin,
                   origin_us=when,early_V=early,early_us=first,late_V=late,late_us=final,
                   inhibit_us=delay,latest_edge_us=last,upper_interval_us=window,
                   to6us_spare=six-last,freq_MHz=freq,edges_max=edges_max,
                   fresh_commands_max=edges_max//48,fresh_payloads_max=edges_max//4114))
    emit("warning-origin",rows)
    active=[r for r in rows if r["inhibit_us"]<=2.2]
    for origin in ("source or F1","earliest permitted warning","latest warning crossing"):
        group=[r for r in active if r["from_marker"]==origin]
        print(origin,"latest edge interval us",max(r["upper_interval_us"] for r in group),
              "possible complete 48-bit commands",max(r["fresh_commands_max"] for r in group))
    require(all(r["fresh_commands_max"]==0 and r["to6us_spare"]>0 for r in active
                   if r["from_marker"]=="latest warning crossing") and
            any(r["fresh_commands_max"]>0 for r in active if r["from_marker"]=="earliest permitted warning") and
            any(r["fresh_commands_max"]>0 for r in rows
                   if r["from_marker"]=="latest warning crossing" and r["inhibit_us"]==3.),
            "command aperture witnesses")


def reference_start(emit):
    # Step and ramp from an empty or partly retained reference. The
    # interval is measured from the end of the ramp, no qualification
    # credit from charging during a previous attempt.
    from levels import dividers
    from math import exp,expm1
    data=[]
    for tau,settled,before,rise,hold in product((.08,1.5,3.6,4.25,8.9),
            (3.11605,3.46),(0.,.30,1.70,3.11605),(0.,1.,100.,1000.,2200.,8597.),
            (0.,1.,10.,20.,50.,100.,20000.)):
        residual=1. if rise==0. else -expm1(-rise/tau)*tau/rise
        filtered=settled-(settled-before)*residual*exp(-hold/tau)
        late=extended(filtered)[1]
        nominal=extended(settled)[1]
        first=dividers(filtered,prec=.002)[3]
        data.append(dict(tau_us=tau,logic_V=settled,retained_equivalent_V=before,
                ramp_us=rise,dwell_us=hold,filtered_equivalent_V=filtered,
                input_lag_mV=(nominal-late)*1000.,card_earliest_V=max(0.,first),
                mismatch_spare_mV=1000.*(max(0.,first)+.30-settled),
                slow_supervisor_spare_mV=(late-6.689874-.048)*1.e3,
                permit_by_dwell=hold>=20000.))
    emit("reference-start",data)
    fit=[r for r in data if 3.6<=r["tau_us"]<=4.25]
    require(all(min(r["mismatch_spare_mV"],r["slow_supervisor_spare_mV"])>0
         and r["input_lag_mV"]<=.001 for r in fit if r["permit_by_dwell"]) and
            any(r["mismatch_spare_mV"]<0 and r["slow_supervisor_spare_mV"]<0 for r in fit
                if not r["permit_by_dwell"] and r["ramp_us"]>0),"premature request with empty reference")
