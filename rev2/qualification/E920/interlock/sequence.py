"""Control of only the U802, U803 and U804 subcircuit. See veto_state for the full system.
Do not extrapolate Boolean behavior through undefined supply levels or pulses.
"""
from itertools import product
from check import require


def edge(q,old,req,good,card,defeat=""):
    allow=good or defeat=="clear-open"
    if not allow:
        q=False
    elif req and not old:
        q=True
    if defeat=="level-only":
        q=good
    power=q and (req or defeat=="short-S4")
    io=power and (card or defeat=="no-card-veto")
    return q,power,io


def sequence(emit):
    table=[]
    variants=("pre-latch","clear-open","level-only","short-S4","no-card-veto")
    for mode in variants:
        for q,old,req,good,card in product((False,True),repeat=5):
            mem,power,bus=edge(q,old,req,good,card,mode)
            expected=good and (q or (req and not old))
            right=(mem==expected and power==(expected and req) and
                   bus==(expected and req and card))
            table.append(dict(mode=mode,priorQ=q,prior_request=old,request=req,rail_valid=good,
                             socket_tracks=card,Q=mem,ON=power,signals=bus,expected=right))
    for mode in variants:
        require(all(d["expected"] for d in table if d["mode"]==mode)==(mode=="pre-latch"),
                "gate defeat "+mode)
    emit("gates",table)
    # Explicit unknown initial latch state. Do not require it to power up low.
    wave=[]
    events=(
       # label, request, PG, card, seated, expected ON, bus
       ("first-valid-clear",0,0,0,0,0,0),
       ("boot-no-request",0,1,0,1,0,0),
       ("awake-PG-low",0,0,0,1,0,0),
       ("early-request",1,0,0,1,0,0),
       ("no-edge-on-PG",1,1,0,1,0,0),
       ("drive-low",0,1,0,1,0,0),
       ("qualified-fresh-edge",1,1,0,1,1,0),
       ("ramp-early",1,1,0,1,1,0),
       ("socket-tracks",1,1,1,1,1,1),
       ("loss-mid-command",1,0,1,1,0,0),
       ("chatter-high",1,1,1,1,0,0),
       ("chatter-low",1,0,1,1,0,0),
       ("bad-return",1,1,1,1,0,0),
       ("low-retry",0,1,1,1,0,0),
       ("discharged",0,1,0,1,0,0),
       ("new-dwell-and-arm",1,1,0,1,1,0),
       ("retry-established",1,1,1,1,1,1),
       ("contact-lost-host-late",1,1,1,0,1,1),
       ("firmware-disable",0,1,1,0,0,0),
       ("seated-discharge",0,1,0,1,0,0),
       ("reinsertion-fresh-edge",1,1,0,1,1,0),
       ("established",1,1,1,1,1,1),
       ("card-only-sag",1,1,0,1,1,0),
       ("card-only-rebound",1,1,1,1,1,1),
       ("shut-down-low",0,1,1,1,0,0),
       ("hard-reset",0,0,1,1,0,0),
       ("prebiased-restart",0,1,1,1,0,0),
       ("erroneous-early-arm",1,1,1,1,1,1))
    for initial in (False,True):
        q=initial
        old=False
        for i,(label,raw,pg,sd,contact,expected,visible) in enumerate(events):
            q,power,io=edge(q,old,bool(raw),bool(pg),bool(sd))
            require(power==expected and io==visible,label)
            old=bool(raw)
            wave.append(dict(initial_Q=initial,event=i,label=label,request=raw,PG=pg,
                        tracking=sd,contact=contact,Q=q,U801=power,connected=io,
                        needs_independent_guard=label in ("contact-lost-host-late",
                               "card-only-rebound","erroneous-early-arm")))
    emit("restart",wave)

    data=[]
    # A comparator clear preceding a request cannot enforce firmware dwell.
    # Bracket clearing asserted just after an in-flight ON request. Confirm
    # the new request cannot slew C803 to a useful operating voltage.
    for width,delta,inrush,precharge in product((.002,.01,.05,.10,.5,1.3,2.2,3.,5.,10.),
                                         (-20.,-1.,-.001,0.,.001,.1,.5,1.,3.),
                                         (.010,.244,1.),(.0,.30,1.5,3.)):
        # Maximum plateau before clear. Negative offset starts before
        # invalidation, positive after. Current clamp is a sensitivity only.
        aperture=max(0.,3.-delta)
        peak=precharge+inrush*aperture/8.
        data.append(dict(pulse_us=width,request_offset_us=delta,inrush_A=inrush,
                     prebias_V=precharge,possible_pulse_us=aperture,
                     linear_peak_V=peak,already_charged=precharge>.30,
                     may_power_card=peak>=2.7,thin_clear_ambiguous=width<3.,
                     recovery_violation=abs(width-delta)<=.0012))
    require(any(r["may_power_card"] for r in data) and
            all(not r["may_power_card"] for r in data if not r["already_charged"]
                and r["request_offset_us"]>=0 and r["inrush_A"]<=.244),"preemptive race")
    emit("preemption",data)
