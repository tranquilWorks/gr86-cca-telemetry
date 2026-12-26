"""Independent anti-rearm challenge. Supply and contact bounds are conditional.

A qualified falling selector must be caught even if the request is stuck.
The AC switch does not guarantee contact overlap, propagation at a slow
threshold or behavior below the recommended supply. Keep those controls.
"""
from itertools import product
from math import exp,log
from check import BASE,require
from veto import RMIN,RMAX
import csv

R5LO,R5HI=22317.5,22882.5
POWER=2*1.4+3*.75+2*2
COLD=.00001885
EXTRA_V=3.48

def read(name):
    with (BASE/(name+"-HOLD.csv")).open() as stream:return list(csv.DictReader(stream))


def ratio(emit):
    table=[]
    # Rejected use of U806 D- powered by the card itself. A switch with
    # VCC in (0,2.3) can connect its live data rail while uncontrolled.
    # An attenuator cannot guarantee BOTH no latch before 2.3 V and a
    # good clock at the 94 percent selector threshold.
    for v,k,act,tol,ileak in product((3.,3.11605,3.46),
            (.78,.79,.80,.81,1.88/2.30,2.32/(.94*3.),1.),(.94,.95,.98,1.),
            (0.,.0125,.033),(0.,.75,2.75)):
        rl=100000.
        rs=rl*(1./k-1.)
        low=rl*(1-tol)
        high=rl*(1+tol)
        release=low/(low+rs*(1+tol)+16.)
        inhibit=high/(high+rs*(1-tol))
        guard=ileak*1.e-6*.25*(high+rs*(1+tol))
        partial=1.88*v/3.-2.3*inhibit-guard
        valid=v*act*release-guard-2.32*v/3.
        table.append(dict(VCC=v,divider=k,valid_fraction=act,tol=tol,current_uA=ileak,
              low_fraction=release,high_fraction=inhibit,pin_error_V=guard,
              partial_unwanted_mV=1000*partial,valid_mV=1000*valid,both=partial>0 and valid>0))
    emit("trip-divider",table)
    require(1.88/2.3<2.32/(.94*3.) and not any(r["both"] for r in table if
            r["VCC"]==3. and r["valid_fraction"]==.94),"partial activation trade")


def static(emit):
    # VI of the active inverter approaches the rail only after U804B
    # releases. A current-free high and a heavily loaded VOH spec are
    # deliberately distinct from a load-line hypothesis.
    total=[]
    for v,drv,r,loss,thresh in product((3.,3.11605,3.46),(0.,105.,200.,400.,1000.),
                          (RMIN,RMAX),(0.,.020,.050),("AUP14","scaled","stress","AUP1T14")):
        drop=loss+v*.0
        load=v/7406.25+10e-6
        running=2.0-4.5*load if drv==0 else v-drv*load
        high=running-r*7.e-6-drop
        low=(9.01e-6*7593.75+7.e-6*r+drop)
        max_sink=.175+drop
        # VT at VCC=3.0 V applies only at that point. The normalized
        # envelope and stress rows are separate measurement requirements.
        low_threshold,high_threshold={
            "AUP14":(.88*v/3.,2.32*v/3.),"scaled":(.25*v,.80*v),
            "stress":(.2*v,.85*v),"AUP1T14":(.46,1.19)}[thresh]
        up=high-high_threshold
        lo=low_threshold-max(low,max_sink,.45)
        clear=.45-.1-loss
        normal=thresh=="scaled" and drv>0. and drv<=200. and loss<=.02
        total.append(dict(admitted=normal,threshold=thresh,VCC=v,Rsource_ohm=drv,
            rail_error_V=drop,R811_ohm=r,active_V=high,off_V=low,sink_V=max_sink,
            VTplus=high_threshold,VTminus=low_threshold,
            trigger_positive_spare_mV=1000*up,trigger_negative_spare_mV=1000*lo,
            SEL1_off_spare_mV=1000*clear,SEL1_high_spare_mV=1000*(v-.1-1.2-loss),
            CP_high_spare_mV=1000*(v-.11-2.-loss),CP_low_spare_mV=1000*(.9-.11-loss),
            MR_high_spare_mV=1000*(v-.2-2.-loss),MR_low_spare_mV=1000*(.9-.2-loss),
            high_input_gap_mV=1000*(v-high),
            max_driver_for_threshold_ohm=(v-r*7e-6-drop-high_threshold)/load))
    emit("trip-static",total)
    active=[r for r in total if r["admitted"]]
    require(all(min(x for k,x in r.items() if k.endswith("spare_mV"))>0. for r in active)
            and any(r["trigger_positive_spare_mV"]<0 for r in total if
                    not r["Rsource_ohm"] and r["VCC"]==3. and r["threshold"]=="AUP14"),
            "dedicated detector does not have a TTL-guaranteed high")
    print("Trip conditional VT+/VT- margin mV",
           min(r["trigger_positive_spare_mV"] for r in active),
           min(r["trigger_negative_spare_mV"] for r in active))


def static_hold(emit):
    # Oppose formerly independent pull-up and release assumptions. An
    # open S1 sees up to 2 uA allowance, not the 25C typical. While on,
    # source the entire sense load into R825 and the pin. No second
    # comparator or inactive PG assistance. Use the larger PG terminal.
    rows=[]
    for v,tol,a,b,mr,leak in product((3.,3.11605,3.46),(.033,.05,.10),
                  (0.,4.5,12.,30.),(0.,.05,.15,.50),(30000.,45000.,90000.),
                  (16.85,18.85,21.85,40.)):
        high=v+.02
        low=v-.02
        r=150.*(1+tol)+a+b
        eq=1/4544.9+1/mr+1/173700
        i=high*eq+leak*1.e-6
        on=i/(eq+1/R5HI+1/r)
        off=(low/4855.1-leak*1e-6)/(1/4855.1+1/R5LO+1/173700)
        cap=high/(150.*(1.-tol))
        rows.append(dict(accepted=tol<=.033 and mr>=45000 and leak<=18.85 and a<=4.5 and b<=.15,
              VCC=v,error=tol,Rpath_ohm=b,Rsw_ohm=a,Rmr_ohm=mr,leak_uA=leak,
              forced_high_source_uA=i*1.e6,trip_hold_V=on,clear_gpio_V=off,
              switched_spare_mV=(.40-on-.010)*1e3,low_margin_mV=(.80-on-.010)*1e3,
              PG_release_mV=(off-.010-.75*high-leak*1033.e-6)*1000.,
              residual_load_mW=on*on/r*1000.,permanent_short_mW=high*cap*1000.,
              stored_initial_mA=cap*1e3,DC_25mA_spare_mA=(.025-cap)*1e3,
              input_supply_spare_uA=(.001-i)*1.e6))
    emit("trip-force",rows)
    fit=[r for r in rows if r["accepted"]]
    require(all(min(r[k] for r in fit)>0. for k in ("DC_25mA_spare_mA",
        "switched_spare_mV","PG_release_mV","input_supply_spare_uA")) and
        min(r["DC_25mA_spare_mA"] for r in rows)<0. and min(r["PG_release_mV"] for r in rows)<0.,
        "forced short stress and PG integrity")
    print("Trip initial pad mA, GPIO48 and regulator inhibit spare mV",
           min(r["DC_25mA_spare_mA"] for r in fit),min(r["PG_release_mV"] for r in fit),
           min(r["switched_spare_mV"] for r in fit))


def profile():
    for temp,voltage,cp,cm,cf,rate,current,flight in product((-1,1),(3.,3.11605,3.46),
            (135.,170.,250.),(.1,40.),(10.,25.),(.20,.05),(2.,4.,8.,25.),(55.,80.)):
        yield dict(VDD=voltage,tolerance_sign=temp,PG_pF=cp,MCU_pF=cm,S1_pF=cf,
              tick_ns=rate,current_mA=current,gate_ns=flight)


def netlist(row):
    # At PG the U1402 pull-up is kept while the U1401 branch remains at
    # the high rail. Reset detection uses .8 V as for the original path.
    # Add MCU and fault-branch storage even to the full 250 pF case.
    v=row["VDD"]+.020
    start=40.+row["gate_ns"]
    return f"""PG asynchronous trip and reset current
.options method=gear reltol=1e-6
Vdd hi 0 {v}
R508 hi pg 4544.9
R509 pg 0 {R5HI}
R1405 hi pg 173700
Rmr hi pg 45000
Iing 0 pg 18.85u
R510 pg mcu 1033
Cpg pg 0 {row["PG_pF"]}p IC={v}
Cmcu mcu 0 {row["MCU_pF"]}p IC={v}
R825 pg s1 {150*(1+row["tolerance_sign"]*.033)+.15}
Cf s1 0 {row["S1_pF"]}p IC={v}
Vtrip ctrl 0 PWL(0 0 {start}n 0 {start+.2}n 1 800n 1 800.2n 0)
Btrip s1 0 I=v(ctrl)*min({row["current_mA"]}m,max(0,v(s1))/4.5)
.meas tran clear WHEN v(pg)=.8 FALL=1
.meas tran logic WHEN v(pg)=.45 FALL=1
.meas tran status WHEN v(mcu)={.25*row["VDD"]-.01} FALL=1
.meas tran force max v(pg) from=700n to=800n
.meas tran rise WHEN v(pg)=2 RISE=1
.meas tran pg_i max par('(v(pg)-v(s1))/{150*(1+row["tolerance_sign"]*.033)+.15}')
.tran {row['tick_ns']}n 7u 0 {row['tick_ns']}n uic
.end
"""


def transient(row):
    import os,re,subprocess,tempfile
    from pathlib import Path
    from hashlib import sha256
    deck=netlist(row)
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/"detector.cir").write_text(deck)
        job=subprocess.run([os.getenv("NGSPICE","ngspice"),"-n","-b","detector.cir"],
                cwd=d,capture_output=True,text=True,timeout=20)
        data={k:float(s) for k,s in re.findall(r"^(clear|logic|status|force|rise|pg_i)\s*=\s*([0-9eE.+-]+)",job.stdout,re.M)}
    require(len(data)==6 and job.returncode==0,("trip slew",row,job.stdout[-470:],job.stderr[-300:]))
    pg=data["clear"]*1.e9
    q=pg+5.9+7.5
    # Prior ON high at full rail, Rdriver=105 and ON/SEL charge sharing.
    # Count all 50 pF at ON and allow the previous BUS voltage to force
    # a sustained opposing current through R811, even after fault veto.
    final=.1+105*(3.46/RMIN+9.01e-6)
    release=q+5.+105.*50.*.001*log((3.46-final)/(.35-final))
    return dict(**row,deck_sha=sha256(deck.encode()).hexdigest(),PG_clear_ns=pg,
           PG_450mV_ns=data["logic"]*1.e9,MCU_25pct_ns=data["status"]*1.e9,
           PG_held_V=data["force"],PG_release_2V_ns=data["rise"]*1.e9-800.,
           R825_peak_mA=data["pg_i"]*1.e3,former_latch_Q_clear_ns=q,
           ON_low_ns=release,spare_PG_ns=400.-pg,spare_ON_ns=500.-release)


def timing(emit,full,write):
    from hashlib import sha256
    from pathlib import Path
    path=Path(BASE)/"card-trip.cir"
    tests=list(profile())
    representative=next(r for r in tests if r["current_mA"]==8. and r["PG_pF"]==250
            and r["S1_pF"]==25 and r["MCU_pF"]==40 and r["VDD"]==3.46 and
            r["tolerance_sign"]==1 and r["gate_ns"]==80 and r["tick_ns"]<.1)
    if write:path.write_text(netlist(representative))
    require(path.read_text()==netlist(representative),"card-trip exemplar")
    if full:
        # Finer step on directed worst endpoints. Preserve both signs
        # of the resistance and both transition-time bands.
        rows=[transient(case) for case in tests]
        emit("trip-timing",rows)
    data=read("trip-timing")
    for case,r in zip(tests,data,strict=True):
        require(sha256(netlist(case).encode()).hexdigest()==r["deck_sha"],"trip timing inputs")
    pick=[r for r in data if float(r["current_mA"])>=8.]
    result=[float(r["spare_PG_ns"]) for r in pick]
    on=min(float(r["spare_ON_ns"]) for r in pick)
    require(min(result)>0 and on>0 and max(float(r["PG_held_V"]) for r in pick)<.175 and
            min(float(r["spare_PG_ns"]) for r in data)<0.,"latched PG and reduced sink pressure")
    grouped={}
    for r in data:
        key=tuple(r[a] for a in representative if a!="tick_ns")
        grouped.setdefault(key,[]).append(float(r["PG_clear_ns"]))
    require(all(len(a)==2 and max(a)-min(a)<1. for a in grouped.values()),"trip numerical convergence")
    print("Asynchronous anti-rearm margins 400/500 ns",min(result),on)
