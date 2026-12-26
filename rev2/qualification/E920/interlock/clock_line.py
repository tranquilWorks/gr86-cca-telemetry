"""Independent open-loop SI agitation, series resistor and pass-gate comparison."""
from pathlib import Path
import csv
from math import sqrt,exp
import os,re,subprocess,tempfile
from itertools import product
from check import BASE,require
from clock_route import previous
from hashlib import sha256

FREQ=20.1
PERIOD=1000./FREQ
V=3.46


def lines(rows):
    output=[]
    for net in ("SD_CLK_MCU","SD_CLK_LINK","SD_CLK"):
        d=next(r for r in rows if r["net"]==net and float(r["fringe_ratio"])==1)
        require(not int(d["opens"]),"open clock")
        mm=float(d["copper_mm"])
        c=float(d["track_pF"])
        output.append((mm,c,float(d["pad_plate_pF"]),int(d["via_count"])))
    return output


def deck(routes,series,ron,drive,Zdriver,goal,slew_ns,fringe,heavy,refine,old=False,smooth=False):
    # The two controlled transmission segments around each transition
    # together carry their actual route capacitance. Use lossless spans,
    # no IBIS clamps and no diode model to expose undershoot.
    switch=6. if old else 7.5
    sec=2.5 if heavy else .65
    via_c=1. if heavy else .6
    local=5.+switch+.5+sum((c+p)*fringe+via_c*n for _,c,p,n in routes)
    card=max(.05,goal-local)
    source=["SD clock isolated line challenge","* Host finite current, no rail-clamp credit",
            ".options method=trap reltol=0.00005 abstol=1e-11 vntol=1e-7",
            f"Vref ref 0 pulse(0 {V} 3n {slew_ns}n {slew_ns}n {PERIOD/2.-slew_ns}n {PERIOD}n)",
            f"Bdrv 0 out i=max(-{drive}m,min({drive}m,(v(ref)-v(out))/{Zdriver}))",
            "Cdrv out 0 3p","Rchip out die .2",f"Lchip die tx {sec}n","Csocket tx 0 2p",
            f"R807 a ar {series}",f"L807 ar b {sec*.6}n",
            f"Cmuxin c 0 {switch*.5}p",f"Rmux c mid {ron}",
            "Vprobe mid bridge 0",f"Lswitch bridge d {sec}n",f"Cmuxout d 0 {switch*.5}p",
            f"R818 e 0 {21274 if old else 22317.5}","Cesd e 0 .5p",f"Lsocket e contact {sec}n",
            "Rsocket contact j .2",f"Ccard j 0 {card}p"]
    if smooth:
        source[4]=f"Bdrv 0 out i={drive}m*tanh((v(ref)-v(out))/({Zdriver}*{drive}m))"
    for k,(u,w) in enumerate((("tx","a"),("b","c"),("d","e"))):
        mm,c,plate,count=routes[k]
        delay=6.3*mm
        z0=delay/(c*fringe)
        # Place each barrel and each via shunt in the middle to retain
        # the mode energy, with hot/cold span uncertainty independent.
        source.extend((f"Cp{k}a {u} 0 {plate*fringe*.5}p",f"Cp{k}b {w} 0 {plate*fringe*.5}p",
             f"T{k}a {u} 0 n{k} 0 z0={z0} td={delay*.5}p",
             f"R{k} n{k} m{k} {mm*.0025+.004*count}"))
        mid=f"m{k}"
        if count:
            source.extend((f"L{k} m{k} z{k} {count*(1.2 if heavy else .6)}n",
                           f"C{k} z{k} 0 {count*via_c}p"))
            mid=f"z{k}"
        source.append(f"T{k}b {mid} 0 {w} 0 z0={z0} td={delay*.5}p")
    end=3.+PERIOD*.95
    step=2.5 if refine else 5.
    source.append(f".tran {step}p {end}n 0 {step}p")
    for name,node in (("card","j"),("sink","e"),("host","tx"),("left","c"),("right","d")):
        source.extend((f".meas tran {name}_high max v({node})",f".meas tran {name}_low min v({node})"))
    source.extend((f".meas tran rise when v(j)={.625*V} rise=1",
                   f".meas tran fall when v(j)={.25*V} fall=1",
                   f".meas tran rise_start when v(j)={.25*V} rise=1",
                   f".meas tran fall_start when v(j)={.625*V} fall=1",
                   f".meas tran low_3 when v(j)={.30} fall=1",
                   ".meas tran iout max i(Vprobe)",".meas tran iin min i(Vprobe)",".end"))
    return "\n".join(source)+"\n",local,card


def simulate(text):
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/"clock.cir").write_text(text)
        job=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b","clock.cir"],
                   cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
    data={k:float(x) for k,x in re.findall(r"^(\w+)\s+=\s+([-+.0-9eE]+)",job.stdout,re.M)}
    expected={p+"_"+q for p in ("card","sink","host","left","right") for q in ("low","high")}
    expected.update(("rise","rise_start","fall","fall_start","low_3","iout","iin"))
    require(expected<=data.keys() and job.returncode==0,("clock SI",job.stdout[-650:]))
    return {k:data[k] for k in sorted(expected)}


def one(routes,series=47.,ron=3.,drive=20.,Zdriver=10.,goal=38.,slew_ns=1.25,fringe=1.,heavy=False,refine=False,old=False,smooth=False):
    cir,board,card=deck(routes,series,ron,drive,Zdriver,goal,slew_ns,fringe,heavy,refine,old,smooth)
    x=simulate(cir)
    return dict(series_ohm=series,Ron_ohm=ron,drive_mA=drive,source_ohm=Zdriver,
          target_pF=goal,fringe=fringe,slew_ns=slew_ns,high_L=heavy,
          board_pF=board,card_input_pF=card,actual_pF=board+card,halved=refine,prior=old,smooth=smooth,
          **x,valid_high_ns=1e9*(x["fall_start"]-x["rise"]),
          valid_low_ns=PERIOD+1e9*(x["rise_start"]-x["fall"]),
          slew_high_ns=1e9*(x["rise"]-x["rise_start"]),
          slew_low_ns=1e9*(x["fall"]-x["fall_start"]),
          release_ns=1e9*x["low_3"]-3.-PERIOD/2.,
          left_right_to_zero_mV=1000*min(x["left_low"],x["right_low"]),
          card_undershoot_mV=-1000*x["card_low"],
          card_above_local_mV=1000*(x["card_high"]-(V-.05)),
          channel_abs_mA=1.e3*max(x["iout"],-x["iin"]),deck_sha=sha256(cir.encode()).hexdigest())



def plan():
    # Density corners are independent. The current transient shape and
    # package reactances are hypotheses. Keep both smooth and abrupt
    # saturation, and a no-load control even when the required effective
    # total capacitance would be smaller than this board's nominal load.
    for tol,c,ron,heavy,current,smooth in product((.967,1.033),(16.,24.,38.,40.),
                            (3.,16.),(False,True),(20.,25.),(False,True)):
        yield "installed",47.*tol,ron,current,10.,c,1.25,1.,heavy,False,smooth
    for series,load,ron,i in product((4.7,10.,15.,22.,27.,33.,39.,56.,68.),
                                    (24.,38.,40.),(3.,16.),(20.,25.)):
        yield "damping",series,ron,i,10.,load,1.25,1.,True,False,False
    for front,fringe,ro,drive,c,ron in product((.25,3.),(.80,1.5),
                    (10.,50.),(20.,25.,40.),(24.,40.),(2.,16.)):
        yield "stress",47.*(.967 if ro==10. else 1.033),ron,drive,ro,c,front,fringe,True,False,False
    for c,ron,heavy,i in product((24.,40.),(2.,4.5),(True,False),(20.,25.)):
        yield "prior",22.,ron,i,10.,c,1.25,1.,heavy,True,False


def verify(emit,full,write):
    with (BASE/"copper-HOLD.csv").open() as f:
        new=lines(list(csv.DictReader(f)))
    old=lines(previous())
    # The additional clock damping can only be claimed with the H8
    # launch-phase change. Never silently score an earlier clock topology.
    with (BASE.parent/"parts.json").open() as f:
        import json
        parts=json.load(f)
        require(parts["R807"]["MPN"]=="CRCW060347R0FKEA" and
                parts["U806"]["MPN"]=="TS3USB221AQRSERQ1","clock pass gate and damping")
    def run(scenario,refine=False):
        name,series,ron,i,ro,goal,front,fringe,heavy,prior,smooth=scenario
        routes=old if prior else new
        return dict(case=name,**one(routes,series,ron,i,ro,goal,front,fringe,heavy,
                                     refine,prior,smooth))
    manifest=list(plan())
    sample=deck(new,47.*.967,3.,20.,10.,24.,1.25,1.,True,False)[0]
    path=BASE/"clock-line.cir"
    if write:
        path.write_text(sample)
    require(path.read_text()==sample,"clock line exemplar")
    if full:
        data=[run(x) for x in manifest]
        emit("clock-line",data)
    else:
        with open(BASE/"clock-line-HOLD.csv") as f:
            data=list(csv.DictReader(f))
    require(len(manifest)==len(data),"line sweep length")
    # Reconstruct the exact netlist for each result on quick readback.
    # Do not re-run a solver or use a previous row for a changed geometry.
    for case,row in zip(manifest,data,strict=True):
        k,series,ron,i,ro,cap,front,fringe,heavy,prior,smooth=case
        text=deck(old if prior else new,series,ron,i,ro,cap,front,fringe,heavy,False,prior,smooth)[0]
        require(k==row["case"] and sha256(text.encode()).hexdigest()==row["deck_sha"],"line input")
    metrics={"card_undershoot_mV":1,"card_above_local_mV":1,"channel_abs_mA":1,
             "slew_high_ns":1,"slew_low_ns":1,"valid_high_ns":-1,"valid_low_ns":-1,
             "left_right_to_zero_mV":-1}
    indexes=[j for j,x in enumerate(data) if x["case"]=="installed"]
    worst=lambda k:max(indexes,key=lambda j:float(data[j][k])*metrics[k])
    limits={k:float(data[worst(k)][k]) for k in metrics}
    require(max(limits["card_undershoot_mV"],limits["card_above_local_mV"])<300. and
            limits["channel_abs_mA"]<120. and max(limits["slew_low_ns"],limits["slew_high_ns"])<10. and
            min(limits["valid_high_ns"],limits["valid_low_ns"])>10. and
            limits["left_right_to_zero_mV"]<0. and
            any(float(d["card_above_local_mV"])>300. for d in data if d["case"]=="damping"),
            ("line and adverse controls",limits))
    if full:
        fine=[]
        for j in sorted(set(map(worst,metrics))):
            row=run(manifest[j],True)
            peak=max(abs(float(data[j][k])-row[k]) for k in ("card_undershoot_mV",
                     "card_above_local_mV","left_right_to_zero_mV"))
            fine.append(dict(trial=j,delta_mV=peak,**row))
        emit("clock-line-refined",fine)
    else:
        with open(BASE/"clock-line-refined-HOLD.csv") as f:
            fine=list(csv.DictReader(f))
    require(sorted(set(map(worst,metrics)))==[int(r["trial"]) for r in fine] and
            max(float(r["delta_mV"]) for r in fine)<2.,"line convergence")
    print("Clock line conditional peaks",limits,flush=True)
