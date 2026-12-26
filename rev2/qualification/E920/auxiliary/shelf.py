"""MAX811M output line anchored at the measured 4.125 V supply event.

Do not apply an arbitrary 50 us offset after the internal supervisor
decision. Time the lead and slope of X, burden, orphaning and output
crossings together at resistor/capacitance, leakage and return corners.
"""
import csv,os,re,subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from itertools import product
from report import HERE,require,materialize
from run_monitor import LOW,VERTICES,make
from run_line import VERSIONS,CONFIG
from handoff import DIRECT240


@lru_cache(maxsize=None)
def body(parts,signs,d,y):
    return make(("source",signs,y,31600. if parts==DIRECT240 else LOW,50.,d,1.,50.,2.,.0125,.025),parts)


def source(slope,delay):
    # 5.10 V precharge. X reaches 4.125 V at t=85 us. For slow
    # ramps compress the earlier part of the ramp into 25 us so as
    # not to credit long passive discharge before the capture.
    if isinstance(slope,str):
        return imported(slope,delay)
    orphan=3.125/slope
    if slope>=9.:
        return "85u 5.10",orphan
    points=[(85.,4.125)]
    if delay:
        if orphan<delay:points.append((85.+orphan,1.))
        points.append((85.+delay,max(1.,4.125-delay*slope)))
    return "60u 5.10 "+" ".join(f"{a}u {b}" for a,b in points),orphan


def deck(trial):
    label,parts,signs,d,y,cgs,cgd,r,sink,slope,delay=trial
    # Current-limiter experiment. The 31 ohm intercept reproduces
    # .300 V at 50 uA and .39765 V at 3.2 mA, the latter a specified
    # load ONLY at VTH(min). Neither constitutes an I/V curve. Retain
    # 40 ohm with the whole .30 V intercept as additional pressure.
    drive=.29845 if r==31 else .30
    points,crossing=source(slope,delay)
    off=85.+crossing
    text,cases=body(parts,signs,d,y)
    lines=[]
    for line in text.splitlines():
        if not line or line.startswith((".tran",".end")):continue
        if line.startswith(("E920","Vbias",".options")):
            lines.append(line)
            continue
        token=line.split()[2 if line.startswith(".meas") else 0]
        j=int(re.search(r"\d+$",token).group())
        z,sg,vt,c,voh,load=cases[j]
        if z or load!=2800 or voh!=5.10:continue
        if line.startswith("Vraw"):
            lines+=[f"Vraw{j} src{j} 0 PWL(0 .300 10u .300 10.02u 5.10 {points} {85.002+delay}u {drive})",
                    f".meas tran rw{j} FIND v(raw{j}) AT=85u"]
            for vector in ("gate","vb"):
                for idx,time in (("ini",59.99),("cut",85.),("end",299.)):
                    lines.append(f".meas tran {vector}{idx}{j} FIND v({vector}{j}) AT={time}u")
        elif line.startswith("Vctl"):
            lines+=[f"Vctl{j} ctrl{j} 0 PWL(0 1 {off}u 1 {off+.002}u 1e-6)",
                    f"Iraw{j} 0 raw{j} PWL(0 0 {off}u 0 {off+.002}u 50u)"]
        elif line.startswith("Bo"):
            lines.append(line.replace("max(-50u",f"max(-{sink}m").replace("/40)",f"/{r})"))
        elif line.startswith("Igate") and label.startswith("3300"):
            # The 12 V leakage limit only bounds a device swap by
            # monotonic extrapolation. Use the full magnitude both ways.
            lines.append(line.replace("2u","10u"))
        elif line.startswith("Cgs"):lines.append(line.replace("2800p",f"{cgs}p"))
        elif line.startswith("Cgd"):lines.append(line.replace("100p",f"{cgd}p"))
        else:lines.append(line)
    lines.extend((".tran 50n 300u 0 50n",".end"))
    return "\n".join(lines)+"\n"


def evaluate(trial):
    text=deck(trial)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"trial.cir"
        p.write_text(text)
        sim=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b",str(p)],cwd=tmp,
                    capture_output=True,text=True,timeout=90,check=True)
    nums={k:float(x) for k,x in re.findall(r"^([a-z]+[0-9]+)\s*=\s*([0-9eE.+-]+)",sim.stdout,re.M)}
    def get(k):
        group={int(name[len(k):]):val for name,val in nums.items() if name.rstrip("0123456789")==k}
        require(len(group)==8,(trial,k,len(group)))
        return group
    label,parts,signs,d,y,cgs,cgd,r,sink,slope,delay=trial
    initial,gate,diode,tail=(get(k) for k in ("gateini","gateend","vbini","vbend"))
    charge=max((cgs+cgd)*(initial[j]-gate[j])+cgd*(tail[j]-diode[j]) for j in initial)*.001
    latest=max(get("rl").values())*1.e6-85.
    return dict(group=label,R159=parts[0],R166=parts[1],R167=parts[2],vertex=" ".join(map(str,signs)),
        sign=d,Y_V=y,Cgs_pF=cgs,Cgd_pF=cgd,output_ohm=r,sink_mA=sink,
        X_slope_V_us=slope,lag_us=delay,rise_5V1_mA=2.,orphan_source_uA=50.,
        gate_precharge_V=max(initial.values()),gate_at_trigger_V=max(get("gatecut").values()),
        upper_Q_nC=charge,charge_vs_typ=charge/4.3,off_peak_V=max(diode.values()),
        raw_at_trigger_V=max(get("rw").values()),RUN300_us=latest,EN_off_us=max(get("stop").values())*1.e6-85.,
        shunt_strong_us=max(get("strong").values())*1.e6-85.,spare_us=50.-latest,
        digest=sha256(text.encode()).hexdigest(),cases=8)


def slopes():
    for parts,r,sink,rate,delay in product(VERSIONS,(31,40),(.05,.50,1.,3.2),
                                          (.0001,.005,.010,.155,10.),(20.,40.)):
        yield "opposed",parts,(1,1,1,1),1,5.1,2800.,100.,r,sink,rate,delay
    for c,g,sink,lag in product((339.,955.56,1200.,1800.,2800.),(34.,100.,157.),(.05,1.,3.2),(30.,40.,50.)):
        yield "gate",CONFIG,(1,1,1,1),1,5.1,c,g,31,sink,.005,lag


def execute(name,trials,emit,spice,write):
    jobs=list(trials)
    materialize(name+".cir",deck(jobs[-1]),write)
    if spice:
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows=[]
            for i,witness in enumerate(pool.map(evaluate,jobs),1):
                rows.append(witness)
                if not i%150:print(name,i,"/",len(jobs),flush=True)
            emit(name,rows)
    with (HERE/(name+"-HOLD.csv")).open() as f:
        result=list(csv.DictReader(f))
    for r,job in zip(result,jobs,strict=True):
        require(r["digest"]==sha256(deck(job).encode()).hexdigest() and r["group"]==job[0] and
                float(r["R159"])==job[1][0] and r["cases"]=="8" and
                abs(float(r["spare_us"])+float(r["RUN300_us"])-50.)<2e-6,"loaded edge witness")
    return result


@lru_cache(maxsize=1)
def pressure():
    base=HERE.parent/"buck"
    with (base/"watch-shelf-HOLD.csv").open() as f:
        numbers=list(csv.DictReader(f))
    with (base/"watch-shelf-wave-HOLD.csv").open() as f:
        waves=list(csv.DictReader(f))
    require(len(numbers)==124 and len(waves)==124*151,("X shape",len(waves)))
    result={}
    for i,r in enumerate(numbers):
        require(int(r["case"])==i and (r["kind"]=="bounded")== (i<96),"X labels")
        times=[(float(q["t_us"]),float(q["supply_V"])) for q in waves if int(q["case"])==i]
        d=dict(times)
        require(d[0.]==float(r["initial_V"]) and d[40.]==float(r["after40_V"]) and
                d[50.]==float(r["after50_V"]) and len(d)==151 and
                all(a<b and h>=l for (a,h),(b,l) in zip(times,times[1:])),"X wave")
        crossing=float(r["to100_us"])
        if i<96:
            require(float(r["min100_us"])>465. and float(r["floor50_V"])>3.526
                   and d[50.]>3.55 and (crossing>465. or crossing<0.),"X charge bound")
        result[str(i)]=(times,crossing if crossing>0. else 99999.)
    return result


def imported(identifier,delay):
    # Eliminate all credit for earlier assertion or PG blanking. Begin
    # the imposed internal delay exactly at the 4.125 V event, hold a
    # full 5.10 V precharge until 25 us earlier and force source tracking
    # of the measured RC shape while the output is still released.
    waves,crossing=pressure()[identifier]
    grid=[(t,v) for t,v in waves if t<=delay]
    require(grid[-1][0]==delay,"X event")
    points="60u 5.10 "+" ".join(f"{85.+t}u {max(v,1.)}" for t,v in grid)
    return points,crossing


def loaded():
    # Every source waveform with the disputed 40 us hold, including all
    # negative controls. Check opposite loads, Cgd, resistor spreads and
    # timing independently against the fastest and slowest loaded decays.
    for key,drive in product(pressure(),(.05,1.,3.2)):
        yield "shelf",CONFIG,(1,1,1,1),1,5.10,2800.,100.,31,drive,key,40.
    for signs,d,y,key,drive in product(VERTICES,(-1,1),(3.30,5.10),("0","95"),(.05,1.,3.2)):
        yield "extreme",CONFIG,signs,d,y,2800.,100.,31,drive,key,40.
    for key,c,g,sink,lag in product(("0","95"),(339.,955.56,1800.,2800.),(34.,100.,157.),
                                     (.05,1.,3.2),(30.,40.,50.)):
        yield "charge",CONFIG,(1,1,1,1),1,5.10,c,g,31,sink,key,lag


def boundaries():
    # Draw the transition independently of the selected 1 mA model.
    # The second family is an unfitted alternative. Keep the lower
    # 0.40 V channel vertex and the lifetime pressure even on that part.
    for key,drive,g in product(("0","95"),(.05,.25,.5,.55,.60,.65,.70,.75,.80,.90,1.,3.2),
                              (34.,100.,157.)):
        yield "sink",CONFIG,(1,1,1,1),1,5.10,2800.,g,31,drive,key,40.
    for key,drive,c,g in product(("0","95"),(.05,.5,1.,3.2),(193.,600.,1200.,2800.),
                                  (23.,100.,157.)):
        yield "3300-pressure",CONFIG,(1,1,1,1),1,5.10,c,g,31,drive,key,40.
    for key,t,c,g in product(("0","95"),(30.,40.),(339.,955.56,1200.,1800.,2800.),(34.,100.,157.)):
        yield "charge-limit",CONFIG,(1,1,1,1),1,5.10,c,g,31,.05,key,t


def challenge(emit,spice,write):
    values=execute("RUN-boundary",boundaries(),emit,spice,write)
    require(len(values)==228,"drive variation")
    pts=[]
    key=lambda v:(v["group"],float(v["Cgs_pF"]),float(v["Cgd_pF"]),float(v["lag_us"]))
    for mode,c,g,t in sorted(set(map(key,values))):
        rows=[q for q in values if key(q)==(mode,c,g,t)]
        drives=sorted(set(float(q["sink_mA"]) for q in rows))
        edge=[min(float(q["spare_us"]) for q in rows if float(q["sink_mA"])==i) for i in drives]
        require(len(rows)==len(drives)*2 and edge==sorted(edge),"drive sweep sign")
        good=next((i for i,m in zip(drives,edge,strict=True) if m>0.),None)
        pts.append(dict(group=mode,Cgs_pF=c,Cgd_pF=g,lag_us=t,
                   gate_pressure_uA=10. if mode.startswith("3300") else 2.,
                   ceiling_nC=max(float(r["upper_Q_nC"]) for r in rows),
                   first_passing_tested_mA=good if good else "",
                   weak_50uA_us=edge[0],strongest_mA=drives[-1],strongest_us=edge[-1]))
    emit("RUN-limits",pts)
    original=[x for x in pts if x["group"]=="sink"]
    require(len(original)==3 and all(0.<x["first_passing_tested_mA"]<=1. and x["weak_50uA_us"]<0.
        for x in original),"sink boundary controls")
    print("RUN first tested passing mA (34, 100, 157 pF)",
          *(x["first_passing_tested_mA"] for x in original))


def study(emit,spice,write):
    legacy=execute("RUN-pressure",slopes(),emit,spice,write)
    rows=execute("RUN-shelves",loaded(),emit,spice,write)
    def low(seq):
        return min(float(q["spare_us"]) for q in seq)
    def group(i):
        if i<96:return "loaded"
        return "lost" if pressure()[str(i)][1]<50. else "additional"
    summary=[]
    for schema,sink in product(("loaded","lost","additional"),(.05,1.,3.2)):
        block=[q for q in rows if q["group"]=="shelf" and
                group(int(q["X_slope_V_us"]))==schema and float(q["sink_mA"])==sink]
        summary.append(dict(group=schema,sink_mA=sink,rows=len(block),trajectories=len(block)*8,
                    min_spare_us=low(block),late=sum(float(q["spare_us"])<=0. for q in block),
                    peak_nC=max(float(q["upper_Q_nC"]) for q in block),
                    worst_id=min(block,key=lambda q:float(q["spare_us"]))["X_slope_V_us"]))
    emit("RUN-compare",summary)
    require(len(legacy)==535 and len(rows)==972 and
            any(q["output_ohm"]=="40" and q["R159"]==str(int(CONFIG[0])) and
            q["sink_mA"]=="0.05" and float(q["spare_us"])<0. for q in legacy) and
            any(q["X_slope_V_us"]=="0.155" and q["R159"]==str(int(CONFIG[0])) and
            float(q["spare_us"])<0. for q in legacy),
            "arbitrary delay and slope controls")
    challenge(emit,spice,write)
    # Installed result is explicitly conditional on sink and delay.
    # Identical board with only the minimum .30V tested current is a
    # failure at 40us with high effective gate C and must remain visible.
    normals=[q for q in rows if group(int(q["X_slope_V_us"]))=="loaded"
        and q["group"]!="charge"]
    weak=[q for q in normals if float(q["sink_mA"])<1.]
    strong=[q for q in normals if float(q["sink_mA"])>=1.]
    require(len(strong)==448 and len(weak)==224 and low(weak)<0.<low(strong) and
            all(float(q["off_peak_V"])<.30 and float(q["shunt_strong_us"])<150. for q in normals),
            "loaded controls")
    print("X collapse 4.125 to .30 margins us by supervisor sink",
           *(low([q for q in normals if float(q["sink_mA"])==i]) for i in (.05,1.,3.2)),
           "strong misses",sum(float(q["spare_us"])<=0 for q in strong))
