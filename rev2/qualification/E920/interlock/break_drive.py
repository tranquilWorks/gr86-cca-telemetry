"""Direct sensor-good handoff, monitored PG and possible Q current clipping."""
from check import require
from clear_spice import cases,solve
from choice import read,margins
from itertools import product


def stimuli():
    start=next(d for d in cases() if d["mode"]=="injection" and
               d["logic_V"]==3.46 and d["R810"]==7680 and d["precision"])
    for (delay,leak),limit,threshold,tol,ton,rate in product(
            ((False,18.85),(True,18.85),(False,19.6)),(24.,4.,2.7,1.2),(.8,.85,.88),(.0125,.025),(23.,25.),(.00025,.02,.25)):
        yield dict(start,sensor_delay=delay,driver_mA=limit,PG_edge=threshold,
            upper_fraction=tol,R811_ohm=4530.*(1+tol),rate_V_us=rate,leak_uA=leak,
            monitor_and_ON_pF=ton,extra_monitor_pF=25.-ton)


def study(emit,full):
    records=list(stimuli())
    if full:
        data=[]
        for i in range(0,len(records),6):
            data.extend(solve([dict(d) for d in records[i:i+6]]))
        emit("drive-limit",data)
    raw=read("drive-limit")
    require(len(raw)==len(records) and
            all(str(v)==r[k] if isinstance(v,(str,bool)) else abs(float(v)-float(r[k]))<1e-8
                for m,r in zip(records,raw,strict=True) for k,v in m.items()),"drive limit readback")
    summary=[]
    for key in product(((False,18.85),(True,18.85),(False,19.6)),(24.,4.,2.7,1.2),(.8,.85,.88),(.0125,.025)):
        (delay,leak),limit,edge,tol=key
        rows=[{k:float(v) for k,v in r.items() if k not in ("mode","precision","sensor_delay")}
              for r in raw if r["sensor_delay"]==str(delay) and float(r["leak_uA"])==leak and float(r["driver_mA"])==limit
              and float(r["PG_edge"])==edge and float(r["upper_fraction"])==tol]
        require(len(rows)==6,"driver cross")
        held,race=margins(rows)
        summary.append(dict(sensor_control=delay,PG_uA=leak,sink_mA=limit,PG_threshold_V=edge,RT_fraction=tol,
                            count=len(rows),held_spare_ns=held,race_spare_ns=race))
    emit("drive-limit-summary",summary)
    for r in summary:
        if r["RT_fraction"]==.025 and r["PG_threshold_V"]==.8:
            print("U803",r["sensor_control"],r["sink_mA"],"mA, ns",
                  r["held_spare_ns"],r["race_spare_ns"])
    active=[r for r in summary if r["PG_uA"]==19.6 and r["PG_threshold_V"]==.88 and r["sink_mA"]>=2.7]
    require(len(active)==6 and min(min(q["held_spare_ns"],q["race_spare_ns"]) for q in active)>0.,
            "new charger receiver or actual 2.7mA drive")
    print("U406 + U805 19.6 uA, .88 V, 2.7mA minimum U803 margins",
             min(q["held_spare_ns"] for q in active),min(q["race_spare_ns"] for q in active))
    require(min(min(d["held_spare_ns"],d["race_spare_ns"]) for d in summary if
                d["sink_mA"]==24.)>0 and min(r["held_spare_ns"] for r in summary)<0,
            "direct reset budget and low drive comparison")
