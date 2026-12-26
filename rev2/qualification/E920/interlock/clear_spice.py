"""Independent ngspice RC and current-limited warning simulations."""
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
from check import require,BASE
from veto import RMAX
from levels import dividers
from timing import fall


def cases():
    for v,rate,(r,tol),active,precision in product((3.11605,3.46),(.00025,.001,.005,.02,.10,.25),((6800,.033),(7500,.010),(7500,.0125),(7680,.0125),(7680,.025),(10000,.033)),(False,True),(False,True)):
        if not precision and rate<.02 or precision and not active:continue
        for mode,pg,mcu,bus,cap,current,delay,q in (
            ("low",100,.01,15,10,4,.5,0),
            ("nominal-set",250,.01,25,25,4,.5,0),
            ("injection",250,.01,25,25,4,.5,2),
            ("orderly",140,20,20,20,4,.5,2),
            ("probe",185,35,25,25,4,.5,2),
            ("split",210,40,25,25,4,.5,2),
            ("rise-edge",210,40,30,30,4,.5,2),
            ("added-scope",250,40,25,25,4,.5,2),
            ("loaded-select",250,40,35,35,4,.5,2),
            ("light-sink",250,40,25,25,1,.5,0),
            ("long-delay",250,40,25,25,4,10.,0),
            ("high-load",500,100,50,50,4,1.,10)):
            yield dict(mid_pF=1.5,extra_monitor_pF=0.,mode=mode,sensor_delay=active,precision=precision,R810=r,upper_fraction=tol,logic_V=v,rate_V_us=rate,monitor_and_ON_pF=cap,
                        bus_pF=bus,PG_pF=pg,MCU_pF=mcu,PG_sink_mA=current,comp_us=delay,kick_pC=q)


def models(d,j):
    v=d["logic_V"]
    if d["precision"]:
        w=dividers(v,prec=.002)[1]
        a,b,c,e=100000*.99765-.15,10000*1.00235+.05,33200*1.003125+.15,10000*.99765-.05
    else:
        w=dividers(v,network="legacy182")[1]
        a,b,c,e=182000*(1-.010125)-.05,10000*(1+.00135)+.05,36500*(1+.010125)+.05,4700*(1-.00135)-.05
    rate=d["rate_V_us"]
    cap=d["monitor_and_ON_pF"]
    pg=d["PG_pF"]
    bus=d["bus_pF"]
    sink=d["PG_sink_mA"]
    kick=d["kick_pC"]
    r=d["R810"]*(1+d["upper_fraction"])
    # Use local time origins. The measured PG delay starts at the local
    # overdrive crossing. The two RC models each start at Q release.
    # During a fall hold EN charged at the high rail and stress the
    # typical-only 90k MR at half scale. Both currents oppose the discharge.
    supervisor=(f"R1405x{j} rail{j} pg{j} 173700\nRMRx{j} rail{j} pg{j} 45000"
                if d["sensor_delay"] else "")
    # Bound the pull by its supported sink. The unmodified 105-ohm
    # model is deliberately retained for the prior comparisons.
    if "driver_mA" in d:
        vq=f"v(qa{j},drive{j})/105"
        current=f"{d['driver_mA']}m"
        if d["driver_mA"]==4.:
            current=f"2.7m+1.3m*(v(qa{j})>.52)"
        driver=f"Bdriver{j} qa{j} 0 I=min({current},{vq})"
    else:
        driver=f"Rdriver{j} drive{j} qa{j} 105"
    top=(f"R812x{j} vin{j} w{j} {a}\nR819x{j} w{j} mon{j} {e}\n"
         f"R814x{j} rail{j} s{j} {c}\nR820x{j} s{j} ref{j} {b}\n"
         f"Cwarning{j} w{j} 0 {d['mid_pF']}p\nCservo{j} s{j} 0 {d['mid_pF']}p\n"
         f"R813x{j} mon{j} g{j} {b}\nR821x{j} g{j} 0 {14.3*1.0125+.05}\nCfoot{j} g{j} 0 1.5p"
         if d["precision"] else f"R812x{j} vin{j} mon{j} {a}\nR814x{j} rail{j} ref{j} {c}\nR813x{j} mon{j} 0 {b}")
    return f"""
Vrail{j} rail{j} 0 {v}
Vfall{j} vin{j} 0 PWL(0 {w+rate*5:.14g} 10u {w-rate*5:.14g})
{top}
R815x{j} ref{j} 0 {e}
C810x{j} ref{j} 0 {518.5 if d["precision"] else 5.}p
Cinput{j} mon{j} 0 {cap+d["extra_monitor_pF"]}p
Bcmp{j} dif{j} 0 V=v(mon{j},ref{j})+.015
R508x{j} rail{j} pg{j} 4544.9
R509x{j} pg{j} 0 22882.5
{supervisor}
Ihigh{j} 0 pg{j} {d.get("leak_uA",18.85 if d["sensor_delay"] else 16.55)}u
Cpg{j} pg{j} 0 {pg}p
R510x{j} pg{j} mcu{j} 1033
Cmcu{j} mcu{j} 0 {d["MCU_pF"]}p
Btrip{j} pg{j} 0 I=(v(dif{j})<0)*min({sink}m,max(0,v(pg{j}))/43.75)
* Continuing request. U803 drives both nodes through the fourth switch.
Cactive{j} qa{j} 0 {cap}p
Cbus{j} sa{j} 0 {bus}p
R810a{j} qa{j} 0 {r}
R811a{j} qa{j} sa{j} {d.get('R811_ohm',RMAX)}
Iona{j} 0 qa{j} 2.01u
Isela{j} 0 sa{j} 7u
Vclear{j} drive{j} 0 PWL(0 {v} 5u {v} 5.005u .1)
{driver}
* Release race. Channel 4 opens ahead of U803 clearing, no Q sink.
Vtime{j} before{j} 0 PWL(0 1 5u 1 5.0001u 0)
Vq{j} full{j} 0 3.46
Sopen{j} full{j} qo{j} before{j} 0 hi
Con{j} qo{j} 0 {cap}p
Coff{j} so{j} 0 {bus}p
R810b{j} qo{j} 0 {r}
R811b{j} qo{j} so{j} {d.get('R811_ohm',RMAX)}
Ionb{j} 0 qo{j} 2.01u
Iselb{j} 0 so{j} 7u
Ikick{j} 0 qo{j} PULSE(0 {kick/2}m 5.0002u .1n .1n 1.9n 20u)
.meas tran m{j} WHEN v(dif{j})=0 FALL=1
.meas tran u{j} WHEN v(mcu{j})={v*.25} FALL=1
.meas tran p{j} WHEN v(pg{j})={d.get("PG_edge",.8)} FALL=1
.meas tran a{j} WHEN v(sa{j})=.45 FALL=1
.meas tran b{j} WHEN v(so{j})=.45 FALL=1
.meas tran c{j} WHEN v(qa{j})=.35 FALL=1
.meas tran d{j} WHEN v(qo{j})=.35 FALL=1
.meas tran y{j} MAX v(qo{j}) FROM=5u TO=5.1u
.meas tran z{j} MAX v(so{j}) FROM=5u TO=5.1u
"""


def solve(records):
    base=["E920 PG and dual RC release models",".options method=gear reltol=1e-6 abstol=1e-12",
          ".model hi SW(Ron=.001 Roff=1e13 Vt=.5 Vh=.05)"]
    deck="\n".join(base+[models(d,j) for j,d in enumerate(records)]+[".tran 1n 15u 0 1n",".end",""])
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"gates.cir"
        path.write_text(deck)
        run=subprocess.run([os.getenv("NGSPICE","ngspice"),"-n","-b",str(path)],cwd=tmp,
                           capture_output=True,text=True,timeout=90,check=True)
        values=dict(re.findall(r"^([a-z][0-9]+)\s*=\s*([0-9eE.+-]+)",run.stdout,re.M))
        require(len(values)==len(records)*9,("measurements",run.stdout[-500:],run.stderr[-500:]))
    for j,d in enumerate(records):
        def read(k):
            return 1e6*float(values[k+str(j)])-5.
        monitor=read("m")
        pg=read("p")-monitor
        normal=read("a")
        floating=read("b")
        theory=fall(d["monitor_and_ON_pF"],d["bus_pF"],d["R810"]*(1+d["upper_fraction"]),d.get("R811_ohm",RMAX))*.001
        q_delay=monitor+d["comp_us"]+pg+.0059+.0075
        normal_total=q_delay+normal+.080
        floating_total=q_delay+.080+floating+.080
        d.update(monitor_us=monitor,MCU_to_low_us=read("u")+d["comp_us"],PG_to_CLEAR_in_us=pg,ON_low_us=read("c"),ON_floating_low_us=read("d"),
                 SEL_clear_us=normal,SEL_float_us=floating,analytic_no_kick_us=theory,
                 deviation_ns=1000*(floating-theory),ON_peak_V=float(values["y"+str(j)]),
                 SEL_peak_V=float(values["z"+str(j)]),requested_us=normal_total,race_us=floating_total,
                 fresh_CMD_spare_us=47/(20*1.005)-floating_total,
                 requested1p3_spare_ns=1000*(1.3-normal_total),race2p2_spare_ns=1000*(2.2-floating_total),
                 race3_spare_ns=1000*(3-floating_total))
    return records


def test(emit,full=False):
    import csv
    records=list(cases())
    if full:
        rows=[]
        for i in range(0,len(records),6):
            rows.extend(solve(records[i:i+6]))
        emit("inhibit-spice",rows)
    with (BASE/"inhibit-spice-HOLD.csv").open() as f:
        rows=list(csv.DictReader(f))
    require(len(records)==len(rows) and
            all(str(a[k])==b[k] if isinstance(a[k],(str,bool)) else float(a[k])==float(b[k])
                for a,b in zip(cases(),rows,strict=True) for k in a) and
            max(abs(float(d["deviation_ns"])) for d in rows if d["kick_pC"]=="0")<1.,
            "RC agreement")
    require(any(float(r["race_us"])>2.4 for r in rows if int(r["R810"])==10000
                and r["mode"] in ("nominal-set","injection")),"old pulldown")
    require(all(float(r["fresh_CMD_spare_us"])>0 for r in rows if int(r["R810"]) in (6800,7500,7680)
                 and r["mode"] in ("nominal-set","injection","split","probe","orderly"))
            and any(float(r["fresh_CMD_spare_us"])<0 for r in rows if r["mode"]=="loaded-select"),
            "updated fresh command timing")
    for state in ("requested_us","race_us"):
        peak=max(float(r[state]) for r in rows if int(r["R810"]) in (6800,7500,7680) and r["mode"] in ("nominal-set","injection","low","split","probe","orderly"))
        require(peak<(1.3 if state=="requested_us" else 2.2) and max(float(r[state]) for r in rows)>3,"history and stress")
        print("Current-limited",state,peak)
    selected=[r for r in rows if r["mode"] in ("nominal-set","injection","low","split","probe","orderly")
              and int(r["R810"])==7680 and r["precision"]=="True"]
    require(len(selected)==144 and max(float(r["race_us"]) for r in selected)<2.20,
            "fitted 2.2 us release guard")
    print("Fitted worst release vs 2.20us",max(float(r["race_us"]) for r in selected))
    monitor_envelope(emit,full)
    require(all(float(x["PG_to_CLEAR_in_us"])>0 for x in rows) and
            sum(x["sensor_delay"]=="True" for x in rows)==1296 and
            sum(x["precision"]=="True" for x in rows)==864,"PG supervisor branch")


def monitor_envelope(emit,full):
    """Decouple C811 and the extra midpoint pole from the ON and SEL nets."""
    import csv
    varied=[]
    for env in cases():
        if (env["logic_V"]!=3.46 or env["mode"]!="injection" or not env["precision"]
              or env["rate_V_us"] not in (.00025,.02,.25) or
              env["R810"]!=7680 or env["upper_fraction"]!=.0125):
            continue
        for mid,mon in product((.1,.3,.7,1.,1.5,2.,3.,5.),
                                 (2.,5.,10.,16.,18.,20.,23.,25.,25.5,26.,28.,30.)):
            varied.append(dict(env,mid_pF=mid,extra_monitor_pF=mon-25.,
                      total_MON_pF=mon,selected=16.<=mon<=25. and .3<=mid<=1.5))
    if full:
        rows=[]
        for i in range(0,len(varied),6):
            rows.extend(solve([dict(row) for row in varied[i:i+6]]))
        emit("monitor-spice",rows)
    with (BASE/"monitor-spice-HOLD.csv").open() as stream:
        rows=list(csv.DictReader(stream))
    require(len(rows)==288 and len(varied)==len(rows) and
            all(str(v)==r[k] if isinstance(v,(str,bool)) else float(v)==float(r[k])
                for a,r in zip(varied,rows,strict=True) for k,v in a.items()),
            "monitor sensitivity coordinates")
    fitted=[r for r in rows if r["selected"]=="True"]
    require(len(fitted)==60 and max(float(r["requested_us"]) for r in fitted)<1.30 and
            max(float(r["race_us"]) for r in fitted)<2.20 and
            max(float(r["requested_us"]) for r in rows)>1.30,
            "monitor and mid-point lag")
    print("MON with midpoints, worst request and race",
          max(float(r["requested_us"]) for r in fitted),max(float(r["race_us"]) for r in fitted))
