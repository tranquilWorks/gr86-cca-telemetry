"""Card latch asserting a separate open-drain inhibitor into the raw PG net.

Keep the U802 contact and its direct capacitive loading as a comparison.
DC current limits bound a *hypothesis* for PG sink after gate flight time.
The part's switching characterization only reaches 30 pF. This sweep cannot
turn those test conditions into guarantees for the 250 pF system node.
"""
from hashlib import sha256
from itertools import product
from math import log
from pathlib import Path
import os,re,subprocess,tempfile
from check import BASE,require
from card_trip import read,R5LO,R5HI
from veto import RMIN


def cases():
    for v,pg,mc,rate,i,delay in product((3.,3.11605,3.46),(135.,170.,250.,340.),
            (.1,40.),(.20,.05),(2.,2.7,4.),(12.,25.,80.)):
        yield dict(VDD=v,PG_pF=pg,MCU_pF=mc,tick_ns=rate,sink_mA=i,delay_ns=delay)


def deck(j):
    # R1405, MR and charger loads removed or reallocated. Keep both
    # formerly opposing pulls as a second stress, in the contact model.
    # A piecewise linear continuation under .36 V is an estimate only.
    # At .36 V allow 2.7 mA; at .50 V, 4 mA. Use linear onset over a ns.
    v=j["VDD"]+.020
    t=40.+j["delay_ns"]
    return f"""SD_BUS_ON fault at t=0; PG and MCU withdrawal
.options method=gear reltol=1e-6
Vdd hi 0 {v}
R508 hi pg 4544.9
R509 pg 0 {R5HI}
Iing 0 pg 19.60u
R510 pg mcu 1033
Cpg pg 0 {j["PG_pF"]}p IC={v}
Cmcu mcu 0 {j["MCU_pF"]}p IC={v}
Vtrip ctrl 0 PWL(0 0 {t}n 0 {t+1}n 1 1300n 1 1301n 0)
Bsink pg 0 I=v(ctrl)*min({j["sink_mA"]}m,min(max(0,v(pg))*7.5m,2.7m)+min(1.3m,max(0,v(pg)-.50)*1.3m/.001))
.meas tran clear WHEN v(pg)=.8 FALL=1
.meas tran logic WHEN v(pg)=.4 FALL=1
.meas tran status WHEN v(mcu)={.25*j["VDD"]-.01} FALL=1
.meas tran force max v(pg) from=1200n to=1300n
.meas tran rise WHEN v(pg)=2 RISE=1
.tran {j["tick_ns"]}n 5300n 0 {j["tick_ns"]}n uic
.end
"""


def one(case):
    text=deck(case)
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/"gate.cir").write_text(text)
        proc=subprocess.run([os.getenv("NGSPICE","ngspice"),"-n","-b","gate.cir"],cwd=d,
                            capture_output=True,text=True,timeout=20)
    result={k:float(a) for k,a in re.findall(r"^(clear|logic|status|force|rise)\s*=\s*([.eE+\-0-9]+)",proc.stdout,re.M)}
    require(len(result)==5 and proc.returncode==0,("direct gate",case,proc.stderr[-200:]))
    pg=result["clear"]*1e9
    dc=result["logic"]*1e9
    mcu=result["status"]*1e9
    q=pg+5.9+7.5
    final=.1+105.*(3.46/RMIN+9.01e-6)
    off=q+5.+105.*50.*.001*log((3.46-final)/(.35-final))
    return dict(**case,deck_sha=sha256(text.encode()).hexdigest(),
          PG_clear_ns=pg,PG_400mV_ns=dc,MCU_25pct_ns=mcu,PG_held_V=result["force"],
          PG_release_2V_ns=result["rise"]*1e9-1300.,latch_reset_ns=q,ON_low_ns=off,
          spare_400ns=400.-max(dc,pg,mcu),spare_500ns=500.-off)


def dynamic(emit,full,write):
    path=Path(BASE)/"direct-trip.cir"
    tests=list(cases())
    exemplar=next(c for c in tests if c["VDD"]==3.46 and c["PG_pF"]==250. and c["MCU_pF"]==40.
                  and c["tick_ns"]<.1 and c["sink_mA"]==4. and c["delay_ns"]==25.)
    if write:path.write_text(deck(exemplar))
    require(path.read_text()==deck(exemplar),"direct gate example")
    if full:
        emit("direct-trip",[one(c) for c in tests])
    rows=read("direct-trip")
    pairs={}
    for c,r in zip(tests,rows,strict=True):
        require(sha256(deck(c).encode()).hexdigest()==r["deck_sha"],"gate input readback")
        key=tuple(c[k] for k in c if k!="tick_ns")
        pairs.setdefault(key,[]).append(float(r["spare_400ns"]))
    require(all(len(a)==2 and max(a)-min(a)<1. for a in pairs.values()),"gate numerical convergence")
    selected=[r for r in rows if float(r["sink_mA"])>=4. and float(r["delay_ns"])<=25.
                 and float(r["PG_pF"])<=250.]
    a=min(float(r["spare_400ns"]) for r in selected)
    b=min(float(r["spare_500ns"]) for r in selected)
    require(min(a,b)>0 and max(float(r["PG_held_V"]) for r in selected)<.36
            and any(float(r["spare_400ns"])<0. for r in rows),"direct asynchronous shunt")
    print("U809 swept PG/MCU 400 and ON 500 spare ns",a,b)
