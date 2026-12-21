"""Recomputed RUN and discharge handoff, based on E912/tools/gates.py."""
from itertools import product
from storage import integration
from report import require
from math import exp, log


def generate():
    lines=["E917 R164 and opposed RUN handoff",
           ".options method=gear reltol=.0002",
           "Vbias hold 0 3.5"]
    names=[]
    cases=[]
    for j,(hi,sign,vg,cap,vhi,load) in enumerate(product((False,True),(-1,1),(.4,1.),(2100,4200),(3.001,5.10),(1000,2800))):
        cases.append((hi,sign,vg,cap,vhi,load))
        # Opposing high levels and 100 pF combined enable loading.
        # Usual weak RUN and opposing leakage. Allow 10 uA at Q152 plus
        # 1 uA at Q156 and 2 uA total on Q153 + Q154.
        lines += [f"Vraw{j} src{j} 0 PWL(0 .30 10u .30 10.02u {vhi} 85u {vhi} 85.02u .30)",
          f"Vctl{j} ctrl{j} 0 PWL(0 1 85u 1 85.02u {1e-6 if hi else 1})",
          f"Vg{j} r{j} 0 {-sign*.05}",
          f"Bo{j} 0 raw{j} I=v(ctrl{j})*max(-50u,min(800u,(v(src{j})-v(raw{j}))/40))",
          f"Cout{j} raw{j} 0 20p",
          f"R159x{j} raw{j} far{j} 1034",
          f"R166x{j} far{j} en{j} 2272.6",
          f"R167x{j} en{j} 0 4544.9",
          f"Cen{j} en{j} 0 100p",
          f"Ien{j} en{j} 0 {-1.1 if sign>0 else 1.3}u",
          f"Igate{j} r{j} far{j} {sign*2}u",
          f"Cgs{j} far{j} r{j} {load}p",
          f"Cgd{j} far{j} ds{j} 100p",
          f"Bchannel{j} ds{j} r{j} I=v(ds{j},r{j})*(2e-8+min(2,250u/{vg}*exp(min(12,(v(far{j},r{j})-{vg})/.035))))",
          f"R164x{j} hold ds{j} 7024.4",
          f"Cd{j} ds{j} r{j} {cap}p",
          f"Id{j} ds{j} r{j} {11*sign}u",
          f"Bdiff{j} vb{j} 0 V=v(ds{j},r{j})",
          f"Bgate{j} gate{j} 0 V=v(far{j},r{j})",
          f".meas tran high{j} FIND v(en{j}) AT=84u",
          f".meas tran en{j} WHEN v(en{j})=1.425 RISE=1",
          f".meas tran stop{j} WHEN v(en{j})=.90 FALL=1",
          f".meas tran inhibit{j} WHEN v(vb{j})=.3 FALL=1",
          f".meas tran release{j} WHEN v(vb{j})=.3 RISE=1",
          f".meas tran gate{j} WHEN v(gate{j})=.55 FALL=1",
          f".meas tran strong{j} WHEN v(vb{j})=2.5 RISE=1"]
        names.extend(k+str(j) for k in ("high","en","stop","inhibit","release","gate","strong"))
    return "\n".join(lines+[".tran 50n 300u 0 50n",".end",""]),names,cases

def check_gates(spice, write):
    deck,names,cases=generate()
    vals=integration("run",deck,names,spice,write)
    if not vals:
        return
    records=[]
    for j,(hi,sign,vg,cap,vhi,load) in enumerate(cases):
        def get(field):
            return vals[field+str(j)]
        overlap=max(get("inhibit")-get("en"),get("stop")-get("release"))*1e6
        gate=get("gate")*1e6-85
        en=get("stop")*1e6-85
        strong=get("strong")*1e6-85
        records.append(dict(open=hi,sign=sign,threshold=vg,shared_pF=cap,VOH=vhi,
            Cgate_pF=load,EN_high=get("high"),overlap_us=overlap,gate_us=gate,
            to_EN_low_us=en,strong_us=strong,remaining_RCB_us=50-gate-.450))
    for cap,load in product((2100,4200),(1000,2800)):
        for highz in (False,True):
            grp=[x for x in records if x["shared_pF"]==cap and x["Cgate_pF"]==load and x["open"]==highz]
            print("Gate shared pF / logic pF / Z",cap,load,highz,"max us",
                *(round(max(x[k] for x in grp),3) for k in ("overlap_us","to_EN_low_us","gate_us","strong_us")),
                "min RCB window us",round(min(x["remaining_RCB_us"] for x in grp),3))
    require(all(r["overlap_us"]<.1 and r["EN_high"]>1.65 for r in records),"handoff")
    require(max(x["strong_us"] for x in records)<150,"shunt latency")
    require(min(r["remaining_RCB_us"] for r in records)<25,
            "weak RUN control")
    require(min(r["remaining_RCB_us"] for r in records if r["Cgate_pF"]==1000 and not r["open"])>25,
            "weak driver allocation")


def headroom(emit):
    # Gate support during complete loss of the upstream supply.
    # 210.56 uF is a historical C162 stress, 376 uF initial minimum.
    # Reserve the entire sense and cutoff budget at 930 mA before
    # crediting the lower post-cutoff draw. Use the same ESR drop.
    out=[]
    for c,t,post in product((210.56,376.,470.),(30.,40.,60.),(.010,.025,.040,.060,.10)):
        start=4.25-.125-.100
        turn=start-.93*(.12+(50+t)/c)
        # Post-cutoff includes U151 shutdown, U405, R164, R160 and
        # gate charge. No credit for input ceramics or ESR recovery.
        end=turn-post*4200/c
        gate=end-.05-11e-6*7024.4
        out.append(dict(C162_uF=c,EN_us=t,net_post_mA=post*1000,at_cutoff_V=turn,
                        cutoff_reserve_mV=1000*(turn-3.5),at_4200us_V=end,
                        gate_floor_V=gate,gate_reserve_mV=1000*(gate-2.5),
                        both_ok=gate>=2.5 and turn>=3.5))
    emit("retained",out)
    fit=[r for r in out if r["EN_us"]<=30 and r["net_post_mA"]<=40]
    require(all(r["both_ok"] for r in fit) and any(not r["both_ok"] for r in out),"retained gate")
    print("C162 retained minima mV",min(r["cutoff_reserve_mV"] for r in fit),
          min(r["gate_reserve_mV"] for r in fit))


def drain(emit):
    # Initial capacitor flushed via separate switched resistance.
    # Keep full 3.46 V until 150 us. Charge 11 uA at all times.
    # Ignore R168 during the first ms and retain the maximum off
    # resistance until restart. Failure when supply collapses early
    # is deliberately visible. The alternate 10/15/22 ohm options
    # are exploratory, unselected and have no assigned MPN.
    out=[]
    for c,nom,t,initial in product((304.64,544.,680.,816.,1432.08),
             (4.7,10.,15.,22.),(0.,1.,2.,4.05),(0.,1.5,2.9,3.46)):
        r=nom*1.06+.75
        rlo=nom*.94
        rest=1343.39
        j=11e-6
        initial=max(min(initial+.15*1000*j/c,3.46),0.)
        t_req=0. if initial<2.583367804 else .001*r*c*log((initial-j*r)/(2.583367804-j*r))
        v=j*r+(initial-j*r)*exp(-1000*t/(r*c))
        def at(d):
            hold=max(d-max(1.,t+.15),0)
            return j*rest+(v-j*rest)*exp(-hold*1e3/(c*rest))+max(1.-t-.15,0)*1000*j/c
        # Attribute all capacitor energy to R173 plus the full
        # 50 us of overlap at the limiting peak and reverse injection.
        e=.5*c*1e-3*initial**2+3.46**2/rlo*.05+3.46*j*4.2
        dc=3.46/(4.418+rlo)
        out.append(dict(C206_uF=c,R173_nom_ohm=nom,v0_V=initial,strong_ms=t,
              min_strong_ms=t_req,end_V=v,at5_V=at(5.),at140_V=at(140.),
              spare_at5_V=2.583367804-at(5.),spare_at140_V=2.583367804-at(140.),
              peak_A=3.46/rlo,peak_W=3.46**2/rlo,R173_total_energy_mJ=e,
              avg_140_mW=e/.14,Q156_peak_in_transition_W=3.46**2/(4*rlo),
              Q156_channel_energy_mJ=e*.75/(rlo+.75),stuck_fast_mA=dc*1000,
              stuck_R173_W=dc**2*rlo,stuck_R158_W=dc**2*4.418,
              stuck_metered_mA=3.46/(4.418+rlo+319.11)*1000))
    emit("shunt",[x for x in out if x["R173_nom_ohm"]==4.7 and
        (x["strong_ms"]==4.05 or x["v0_V"]==3.46)
        or x["v0_V"]==3.46 and x["C206_uF"]>=816 and x["strong_ms"]==4.05])
    chosen=[x for x in out if x["R173_nom_ohm"]==4.7 and x["strong_ms"]==4.05]
    fitted=[x for x in chosen if x["C206_uF"]<=816]
    require(all(x["spare_at5_V"]>0 and x["stuck_metered_mA"]>5 for x in chosen),
            "shunt discharge and stuck controls")
    require(any(x["spare_at140_V"]<0 and x["C206_uF"]==816 for x in out),"dead drive")
    print("Shunt spare at 5 ms, 140 ms and pulse bound mJ",
          min(r["spare_at5_V"] for r in fitted),min(r["spare_at140_V"] for r in fitted),
          max(r["R173_total_energy_mJ"] for r in fitted))


def shunt(emit,spice,write):
    check_gates(spice,write)
    headroom(emit)
    drain(emit)
