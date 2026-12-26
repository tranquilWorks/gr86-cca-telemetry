"""Settled Boolean model for U802, U803, U807 and both open-drain vetoes.

No model assertion applies before the powered logic and receiver thresholds
are established or during an ambiguous pulse. Test those separately on the
bench, including the first selector opening and the interrupted data tail.
"""
from collections import deque
from itertools import product
from check import require


def step(old, pins, mode):
    request, raw, good, tracking = pins
    prior, arm, trip, bus = old
    if not request:
        trip = False
    pg = good and (not trip or mode == "no-U809")
    arm = pg and (arm or (request and not prior))
    permit = request and (raw or mode == "S1-closed")
    power = arm and permit
    route = power and (tracking or mode == "no-card-gate")
    # CP rises when U808 inverts an established-to-lost selector.
    # At release MR dominates. An unresolved edge before MR may briefly
    # set the latch, in which case PG independently clears the arm.
    hit = request and bus and not route and mode != "no-U807"
    if hit:
        trip = True
        if mode != "no-U809":
            pg = arm = power = route = False
    return (request, arm, trip, route), (permit,pg,power,route,hit)


def graph(emit):
    levels = (False,True)
    modes = ("installed","no-U807","no-U809","S1-closed","no-card-gate")
    rows=[]
    for mode in modes:
        pending=deque([(False,False,False,False)])
        seen=set()
        while pending:
            old=pending.popleft()
            if old in seen:
                continue
            seen.add(old)
            for pins in product(levels,repeat=4):
                req,raw,good,sense=pins
                nxt,out=step(old,pins,mode)
                pending.append(nxt)
                permit,pg,power,bus,hit=out
                stable,second=step(nxt,pins,mode)
                require(stable==nxt and out[:4]==second[:4], "nonconvergent latch")
                required=(not power or req and good and raw and pg and not nxt[2]) and (
                     not bus or power and sense) and (
                     not (old[3] and req and not (raw and good and sense)) or
                     nxt[2] and not pg and not power) and (
                     not (old[2] and req) or not power and not pg) and (
                     req or not nxt[2] and not power)
                rows.append(dict(mode=mode,before=''.join(str(int(q)) for q in old),
                        request=req,raw=raw,core=good,tracking=sense,permission=permit,
                        arm=nxt[1],trip=nxt[2],pg=pg,power=power,bus=bus,card_edge=hit,
                        required=required))
    for mode in modes:
        require(all(r["required"] for r in rows if r["mode"]==mode)==(mode=="installed"),
                "settled fault injection "+mode)
    emit("veto-graph",rows)
    # A supervisor reset is asynchronous to socket teardown. A CPU forced
    # to continue HIGH despite reset is a control. Before the first valid
    # selector there is no falling edge for U807 to remember. After the
    # first connection a held request cannot automatically re-arm.
    records=[]
    for category,connected,forced,initial in product(("PG","card","reset"),levels,levels,
                                                       product(levels,repeat=4)):
        state=initial
        released=not forced and category=="reset"
        trial=(
            ("initial-clear",0,0,0,0),
            ("boot",0,1,1,0),
            ("arm",1,1,1,0),
            ("card-state",1,1,1,connected),
            ("cut",1,category!="reset",category!="PG",category!="card" and connected),
            ("CPU-pin-pull",not released,category!="reset",category!="PG",False),
            ("recovery",not released,1,1,1),
            ("bounce",not released,1,1,0),
            ("settled",not released,1,1,1),
            ("retry-low",0,1,1,0),
            ("fresh",1,1,1,0),
            ("loaded",1,1,1,1))
        for i,(event,*inputs) in enumerate(trial):
            state,out=step(state,tuple(map(bool,inputs)),"installed")
            permitted,pg,pwr,bus,edge=out
            armed_case=connected or category=="PG" or released
            if event in ("initial-clear","boot","retry-low"):
                require(not pwr and not bus and not state[2],"clear failed")
            if 4<=i<=8 and armed_case:
                require(not pwr and not bus,"unexpected rebound")
            if event=="loaded":
                require(pwr and bus and pg,"retry failed")
            records.append(dict(fault=category,valid_before=connected,
                forced_held=forced,initial=''.join(str(int(q)) for q in initial),
                phase=event,request=inputs[0],raw=inputs[1],other_PG=inputs[2],
                tracking=inputs[3],Q803=state[1],Q807=state[2],pg=pg,
                U801=pwr,bus=bus,trip_event=edge,reassertion=bool(4<=i<=8 and pwr)))
    emit("veto-lifecycle",records)
    adverse=[row for row in records if row["phase"]=="recovery" and row["reassertion"]]
    require(len(adverse)==48 and all(not q["valid_before"] and q["fault"]!="PG" for q in adverse),
            "missing initial-crossing controls")
    print("Settled logic",len(rows),"edges;",len(records),"transitions incl",
          len(adverse),"pre-valid pressure cases")
