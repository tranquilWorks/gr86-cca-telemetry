"""RUN sensing across the opposed EN controls and the U1402 reset input."""
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from itertools import product
from math import exp
from handoff import DIRECT240 as CONFIG,OLD238,BASELINE,actual,deck,one
from report import HERE,materialize,require,table

VERTICES=tuple(product((-1,1),repeat=4))
FIT=(987.5,1012.5)
PREV=(4473.375,4586.625)


def groups():
    # Full resistor design vertices. Independently vary R827, the raw
    # guard, the remote load, X-derived RUN and the retained gate supply.
    for near,far,rs,y in product((5.,30.),(25.,60.),FIT,(3.30,5.10)):
        yield "candidate",CONFIG,y,(rs,45000.,near,far,.0125)
    for y,rs in product((3.50,4.55),FIT):
        yield "candidate",CONFIG,y,(rs,90000.,30.,60.,.0125)
    for tag,p,pull,rs,tol in (
        ("loose",CONFIG,45000.,975.,.025),
        ("30k",CONFIG,30000.,FIT[0],.0125),
        ("30k-238",OLD238,30000.,PREV[0],.0125),
        ("190",BASELINE,45000.,4544.9,.033),
        ("low-gate",(1300.,680.,2700.,3900.),45000.,4473.375,.033),
    ):
        for y in (3.30,5.10):
            yield tag,p,y,(rs,pull,30.,60.,tol)


def record_spice(spice,write,jobs=2):
    def jobs_for_group(trial):
        tag,p,y,metadata=trial
        return [(tag,p,e,y,10.,3.001,metadata) for e in VERTICES]
    trials=list(groups())
    first=jobs_for_group(trials[0])[0]
    materialize("run-sensor.cir",deck(*first[1:])[0],write)
    summary=[]
    # Bind the admitted and rejected decks instead of just a row count.
    path=HERE/"run-sensor-HOLD.csv"
    if spice:
        with ThreadPoolExecutor(jobs) as pool:
            for no,trial in enumerate(trials):
                results=list(pool.map(one,jobs_for_group(trial)))
                for rows in results:
                    require(len(rows)==64,"incomplete RUN sweep")
                    bad=sum(not q["admitted"] for q in rows)
                    base={k:rows[0][k] for k in ("group","R164_nom","vertices","bias_V",
                          "R827_ohm","MR_pull_ohm","raw_added_pF","MR_pF","tolerance","netlist_sha256")}
                    base.update(group_no=no,cases=len(rows),misses=bad,
                        missing_MR=sum(q["to_MR_820mV_us"]=="" for q in rows),
                        missing_gate=sum(q["strong_us"]=="" for q in rows),
                        EN_lowest_V=min(q["EN_high"] for q in rows),
                        MR_floor_V=min(q["ready_V"] for q in rows),
                        gate_floor_V=min(q["tail_V"] for q in rows))
                    for key in ("rising_overlap_us","falling_overlap_us","to_EN_low_us",
                                "strong_us","to_MR_820mV_us"):
                        peak=max((q for q in rows if q[key]!=""),key=lambda q:q[key])
                        base[key]=peak[key]
                        base[key+"_index"]=rows.index(peak)
                    summary.append(base)
                print("RUN+MR",no+1,len(trials),trial,"misses",sum(x["misses"] for x in summary[-16:]),flush=True)
        table("run-sensor",summary,write)
    with path.open() as f:
        rows=list(csv.DictReader(f))
    inputs=(j for trial in trials for j in jobs_for_group(trial))
    for r,job in zip(rows,inputs,strict=True):
        require(r["group"]==job[0] and r["netlist_sha256"]==sha256(deck(*job[1:])[0].encode()).hexdigest()
                and int(r["cases"])==64,"RUN sensor binding")
    selected=[r for r in rows if r["group"]=="candidate"]
    require(len(selected)==320 and all(int(q["misses"])==0 and
            float(q["to_EN_low_us"])<15. and float(q["to_MR_820mV_us"])<35. and
            float(q["strong_us"])<150. and float(q["EN_lowest_V"])>1.65 and
            float(q["MR_floor_V"])>2.55 and max(float(q[k]) for k in
                   ("rising_overlap_us","falling_overlap_us"))<.1 for q in selected),
             "sensor and EN handoff")
    require(any(int(q["misses"])>0 for q in rows if q["group"]=="30k")
            and any(int(q["misses"])>0 for q in rows if q["group"]=="low-gate"),
            "MR leakage and low gate controls")
    print("RUN and MR aggregate cases",64*len(rows),
          "min high",min(float(q["EN_lowest_V"]) for q in selected),
          "MR flight",max(float(q["to_MR_820mV_us"]) for q in selected),
          "worst handoff",max(float(q["strong_us"]) for q in selected),flush=True)


def corners(parts,tol,pull,rs,v3):
    # The RESET output may source its entire 300 mV low limit, or it can
    # go high impedance. Do not assume the 40-ohm dynamic model reduces
    # that bound. Cross the signs at both high-impedance gates.
    for es,a,b,sg,dm in product(VERTICES,(-10e-6,10e-6),(-2e-6,2e-6),(-1,1),(-.5e-6,.5e-6)):
        p,q,r,g=actual(parts,es,tol)
        i=a*r+b*(q+r)
        flow=(v3+.080+dm*pull-i)/(pull+rs+p+q+r)
        passive=i+flow*(p+q+r)
        raw=max(.30,passive)
        far=raw-(raw-i)*p/(p+q+r)+sg*.05
        tr=2e-8+min(2.,250e-6/.4*exp((far-.4)/.035))
        required=2.5*(1.+g*tr)-sg*.05+11e-6*g
        # Low drive against the largest internal pull. Verify the
        # maximum external current at 300 mV in each independent sign.
        sink=max(0.,(v3+.08+dm*pull-.30)/(pull+rs) - (.3-i)/(p+q+r))
        pin=(raw+.08+dm*rs+rs*v3/pull)/(1.+rs/pull)
        def demand(source):
            return ((source-i)/(p+q+r)+max(0.,(source+.08-dm*pull-v3)/(pull+rs)))
        # Unlike the high-Z release, loaded high is set by X and VOUT.
        # Count the pull in both the DC demand and the pin drop.
        def mr(source):
            return (source-.08+dm*rs+rs*v3/pull)/(1.+rs/pull)
        en=(3.001+(p+q)*a+p*b)*r/(p+q+r)
        yield (raw,far,tr,required,sink,pin,demand(3.001),demand(3.34),
               mr(3.001),mr(3.34),en,g)


def summary(parts,tol,internal,r827,v):
    states=list(corners(parts,tol,internal,r827,v))
    largest=[max(q) for q in zip(*states,strict=True)]
    smallest=[min(q) for q in zip(*states,strict=True)]
    return dict(group="fitted" if parts==CONFIG else "238" if parts==OLD238 else "190",R164=parts[3],tol=tol,
          MR_pull_ohm=internal,series_ohm=r827,logic_V=v,signs=len(states),raw_V=largest[0],
          far_V=largest[1],max_uS=largest[2]*1e6,VY_gate_V=largest[3],
          sink_300mV_uA=largest[4]*1e6,sink_spare_uA=50.-largest[4]*1e6,
          MR_low_V=largest[5],MR_low_spare_mV=1000*(.3*v-largest[5]),
          loaded_3V001_uA=largest[6]*1.e6,loaded_3V34_uA=largest[7]*1.e6,
          MR_high_V=smallest[8],MR_high_spare_mV=1000*(smallest[8]-.70*v),
          MR_CORE_V=smallest[9],MR_CORE_draw_mV=1000*(v-smallest[9]),
          EN_high_V=smallest[10],EN_high_spare_mV=1000*(smallest[10]-1.65),
          draw_Y_mA=5100./smallest[11],heat_mW=5.10**2*1000./smallest[11])


def dc(emit):
    data=[summary(p,tol,k,r,v) for (p,tol),k,r,v in product(
         ((CONFIG,.0125),(CONFIG,.025),(OLD238,.0125),(BASELINE,.033)),
         (30000.,45000.,90000.,180000.,1.e12),
         (10.,4416.75,*PREV,*FIT,4643.25,4855.1,6800.),
         (0.,1.,1.7,2.376,2.7,3.,3.11605,3.46))]
    emit("run-sensor-dc",data)
    nominal=[r for r in data if r["group"]=="fitted" and r["tol"]==.0125 and
             r["MR_pull_ohm"]>=45000 and r["series_ohm"] in FIT]
    live=[r for r in nominal if r["logic_V"]>=3.]
    def lo(k,rows=nominal):
        return min(r[k] for r in rows)
    def hi(k,rows=nominal):
        return max(r[k] for r in rows)
    require(lo("MR_low_spare_mV",[r for r in nominal if r["logic_V"]>=1.70])>0 and
            lo("MR_high_spare_mV")>0 and lo("sink_spare_uA")>0 and lo("EN_high_spare_mV")>0 and
            hi("loaded_3V001_uA")<800. and hi("loaded_3V34_uA",live)<800. and
            hi("MR_CORE_draw_mV",live)<205. and lo("MR_CORE_V",live)>3.20 and
            hi("heat_mW")<7. and hi("draw_Y_mA")-5100./4544.9<.1,"RUN and MR charge")
    require(any(r["MR_low_spare_mV"]<0 for r in data if r["logic_V"]==1.7 and
                r["MR_pull_ohm"]==30000. and r["series_ohm"] in PREV and r["group"]=="238"),"30k MR control")
    print("near/far reset",lo("MR_low_spare_mV",[r for r in nominal if r["logic_V"]>=1.70]),
          "active",lo("MR_high_spare_mV"),"mV",hi("loaded_3V34_uA",live),
          "uA, active EN",lo("EN_high_spare_mV"),"mV, Y floor",hi("VY_gate_V"),flush=True)
    return data


def retained(emit,dc):
    # Independent envelope while RAW is tri-stated. A pulse cannot
    # count the full residual Q152 conductance forever if a separately
    # verified sag clears its own cause. Delay demagnetization by 145us
    # AFTER the allowed 150us shunt edge, overcharge the two capacitor
    # groups by including SD even with the bus physically disconnected.
    # Rectangular inflated upper bounds are checked at the *start* and
    # *end* of every interval, so the time grid does not earn margin.
    from limits import C_STRESS,LINK_MAX,SHUNT_HIGH
    from recovery import reserve
    cards=34.788
    reach=LINK_MAX+.044+.227
    total=SHUNT_HIGH+reach
    tau=total*(C_STRESS+cards)
    gain=total/SHUNT_HIGH
    # Exponential supersolution for any two buckets. At the same limiting
    # time constant use k = 1 / (1 - reach*Cremote/tau) <= gain. Then
    # -Cremote*k/tau >= (1-k)/reach and
    # -Clocal/tau >= (k-1)/reach - 1/SHUNT_HIGH. An extra leakage floor
    # covers even an SD reservoir at 3.46V through a 2.4175k path.
    def bound(t):
        return min(3.46,gain*3.46*exp(-max(0.,t-295.)/tau)+total*(.00145+.0000135))
    edges=sorted(set([0.,80.,150.,295.,4200.,*map(float,range(100,4200,100))]))
    base=reserve()
    charge=sum(base.values())
    early=sum(base[k] for k in ("R164_gate150us_mA","R164_MR600us_mA"))*4.2
    rows=[]
    for case,parts,tol,k,freeze in (
        ("238",OLD238,.0125,45000.,False),
        ("selected",CONFIG,.0125,45000.,False),("double",CONFIG,.025,45000.,False),
        ("prior",BASELINE,.033,45000.,False),("forced-high",CONFIG,.0125,45000.,True),
        ("30k",CONFIG,.0125,30000.,False)):
        for left,right in zip(edges[:-1],edges[1:],strict=True):
            v3=3.46 if freeze else bound(left)
            peak=summary(parts,tol,k,PREV[0] if case=="238" else FIT[0],v3)
            q0=.93*80.+.1*(5.+10.+1./.44)+3.78*7.332
            q=q0+early+right*(charge-early/4.2)*.001
            # At each interval pessimistically book the entire reverse
            # pulse, ESR, simultaneous initial loads and the backup fill.
            esr=.12*(.93+(.1 if left<80. else 0))
            y=4.25-.125-.100-esr-q/210.56
            lo_q=peak["VY_gate_V"]
            denom=1.+parts[3]*(1.+tol)*peak["max_uS"]*1e-6
            rows.append(dict(case=case,left_us=left,right_us=right,
                initial_R=SHUNT_HIGH,tail_R=reach,tau_us=tau,
                bound_V=v3,loaded_mA=charge,q_uC=q,Y_lower_V=y,
                required_V=lo_q,shutdown_spare_mV=1000.*(y-lo_q)/denom,
                shunt_G_uS=peak["max_uS"],gate_floor_V=2.5+(y-lo_q)/denom,
                reset_pin_V=peak["MR_low_V"]))
    emit("run-retention",rows)
    selected=[r for r in rows if r["case"]=="selected"]
    require(min(r["shutdown_spare_mV"] for r in selected)>0 and
            min(r["Y_lower_V"] for r in selected if r["left_us"]<150.)>3.30 and
            min(r["Y_lower_V"] for r in selected)>=2.738 and
            max(r["shunt_G_uS"] for r in selected)<=51. and
            max(r["shunt_G_uS"] for r in selected if r["left_us"]>=600.)<=20. and
            all(min(r["shutdown_spare_mV"] for r in rows if r["case"]==tag)<0
                for tag in ("prior","30k","forced-high")),"coupled RUN release")
    from support import challenge
    challenge(emit,selected,[r for r in rows if r['case']=='238'])
    import split
    split.test(emit,selected)
    print("independent loaded retention mV",min(r["shutdown_spare_mV"] for r in selected),
          "min Y",min(r["Y_lower_V"] for r in selected),flush=True)


def run(emit,spice,write):
    # Re-run old direct MR and hard gate stress unchanged. These
    # include a useful conservative Q152 load bound. They are not
    # the signal path between RUN and the sensor on this board.
    data=dc(emit)
    retained(emit,data)
    record_spice(spice,write)
    from mr_edge import challenge
    challenge(emit,spice,write)
    from run_monitor import monitor
    monitor(emit,spice,write)
