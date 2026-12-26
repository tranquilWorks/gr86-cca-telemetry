"""Bound opposed EN transitions, Q153 subthreshold loss and U154 high drive."""
import os
import re
import subprocess
import tempfile
from itertools import product
from pathlib import Path
from hashlib import sha256
from math import exp
from concurrent.futures import ThreadPoolExecutor
from report import require,table,materialize,HERE

OLD238=(1300.,680.,2700.,4420.)
DIRECT240=(1240.,681.,2550.,4420.)
CONFIG=(1130.,619.,2320.,4420.)
TRADE=(CONFIG,(1270.,681.,2550.,4420.),(1270.,698.,2610.,4420.),
       (1500.,220.,2800.,4420.),(1540.,150.,2800.,4420.),(1600.,200.,2700.,4420.),
       *((float(a),float(4500-a-c),float(c),4420.) for a in range(1320,1571,50)
             for c in (2520,2550,2580)))
PRECISION=(DIRECT240,*TRADE,(1100.,604.,2260.,4420.),(1150.,634.,2370.,4420.),(1180.,649.,2430.,4420.))
BASELINE=(1300.,680.,2700.,4700.)
PRIOR=(1000.,2200.,4700.,6800.)
SWAP=(2200.,1000.,4700.,6800.)

def actual(parts,errors,tol=.0125):
    return [v*(1+(tol if (parts in PRECISION or parts==OLD238 and i in (0,3)) else .033)*sign)
            for i,(v,sign) in enumerate(zip(parts,errors,strict=True))]


def deck(parts,errors,voltage=3.50,leak=10.,voh=3.001,mr=None):
    r1,r2,r3,rg=actual(parts,errors,mr[-1] if mr else .0125)

    lines=["E920 R164 and opposed RUN handoff",
           ".options method=gear reltol=.0002",
           f"Vbias hold 0 {voltage:.8g}"]
    names=[]
    cases=[]
    for j,(hi,sign,vg,cap,vhi,load) in enumerate(product((False,True),(-1,1),(.4,1.),(1300,2600),(voh,5.10),(1000,2800))):
        cases.append((hi,sign,vg,cap,vhi,load))
        # Opposing high levels and 100 pF combined enable loading.
        # Usual weak RUN and opposing leakage. Allow 10 uA at Q152 plus
        # 1 uA budget. Challenge U151 EN to ±10 uA and 2 uA at Q153 including external leakage.
        lines += [f"Vraw{j} src{j} 0 PWL(0 .30 10u .30 10.02u {vhi} 85u {vhi} 85.02u .30)",
          f"Vctl{j} ctrl{j} 0 PWL(0 1 85u 1 85.02u {1e-6 if hi else 1})",
          f"Vg{j} r{j} 0 {-sign*.05}",
          f"Bo{j} 0 raw{j} I=v(ctrl{j})*max(-50u,min(800u,(v(src{j})-v(raw{j}))/40))",
          f"Cout{j} raw{j} 0 20p",
          f"R159x{j} raw{j} far{j} {r1:.8g}",
          f"R166x{j} far{j} en{j} {r2:.8g}",
          f"R167x{j} en{j} 0 {r3:.8g}",
          f"Cen{j} en{j} 0 100p",
          f"Ien{j} en{j} 0 {-sign*leak}u",
          f"Igate{j} r{j} far{j} {sign*2}u",
          f"Cgs{j} far{j} r{j} {load}p",
          f"Cgd{j} far{j} ds{j} 100p",
          f"Bchannel{j} ds{j} r{j} I=v(ds{j},r{j})*(2e-8+min(2,250u/{vg}*exp(min(12,(v(far{j},r{j})-{vg})/.035))))",
          f"R164x{j} hold ds{j} {rg:.8g}",
          f"Cd{j} ds{j} r{j} {cap}p",
          f"Id{j} ds{j} r{j} {11*sign}u",
          f"Bdiff{j} vb{j} 0 V=v(ds{j},r{j})",
          f"Bgate{j} gate{j} 0 V=v(far{j},r{j})",
          f".meas tran final{j} FIND v(vb{j}) AT=299u",
          f".meas tran high{j} FIND v(en{j}) AT=84u",
          f".meas tran en{j} WHEN v(en{j})=1.10 RISE=1",
          f".meas tran stop{j} WHEN v(en{j})=.90 FALL=1",
          f".meas tran inhibit{j} WHEN v(vb{j})=.3 FALL=1",
          f".meas tran release{j} WHEN v(vb{j})=.3 RISE=1",
          f".meas tran gate{j} WHEN v(gate{j})=.55 FALL=1",
          f".meas tran strong{j} WHEN v(vb{j})=2.5 RISE=1"]
        if mr is not None:
            series,pull,near,remote,_=mr
            lines += [f"Rmr{j} input{j} pu{j} {pull}",
                      f"R827x{j} raw{j} input{j} {series}",
                      f"Cextra{j} input{j} 0 {remote}p",
                      f"Vpu{j} pu{j} 0 PWL(0 -.08 60u -.08 60.1u 3.54)",
                      f"Cmr{j} raw{j} 0 {near}p",
                      f"Imr{j} 0 input{j} {sign*.5}u",
                      f".meas tran reset{j} WHEN v(input{j})=.82 FALL=1",
                      f".meas tran finalmr{j} FIND v(input{j}) AT=299u",
                      f".meas tran ready{j} FIND v(input{j}) AT=84u"]
            names.extend(k+str(j) for k in ("reset","ready","finalmr"))
        names.extend(k+str(j) for k in ("final","high","en","stop","inhibit","release","gate","strong"))
    return "\n".join(lines+[".tran 50n 300u 0 50n",".end",""]),names,cases

def evaluate(parts,errors,sign,leak=10.):
    # U154 pins measured against their own ground. VGS sees another
    # ±50 mV across the Q153 return. Enumerate opposite leakage signs.
    p,q,r,g=actual(parts,errors)
    source=40. if parts not in PRECISION else 0.
    p+=source
    a,b=1.e-6*leak*sign,2e-6*sign
    low=(.30*(q+r)+p*(a*r+b*(q+r)))/(p+q+r)
    vg=low+.05*sign
    trans=2e-8+min(2.,250e-6/.4*exp((vg-.4)/.035))
    high=(3.001+a*(p+q)+b*p)*r/(p+q+r)
    required=2.5*(1+g*trans)-.05*sign+11e-6*sign*g
    vi=4.25-.125-.10-.93*(.12+80./210.56)-40.*4.2/210.56
    def current(raw):
        return (raw-a*r-b*(r+q))/(p+q+r)
    return dict(R159=p-source,source_ohm=source,R166=q,R167=r,R164=g,EN_source_uA=a*1e6,gate_leak_uA=b*1e6,
            U154_3V001_uA=current(3.001)*1.e6,source_spare_uA=800-current(3.001)*1e6,
            U154_5V1_uA=current(5.1)*1.e6,gate_pull_uA=5.1e6/g,
            U154_low_at300mV_uA=current(.30)*1e6,EN_active_V=high,
            EN_1V65_spare_mV=1000*(high-1.65),Q153_low_V=vg,
            off_conductance_uS=trans*1e6,shunt_input_req_V=required,
            aged_input_V=vi,retained_spare_mV=1000*(vi-required)/(1+g*trans))


def minimum_gate(rail):
    return min(2.5+(rail-r["shunt_input_req_V"])/(1+r["R164"]*r["off_conductance_uS"]*1e-6)
          for r in (evaluate(CONFIG,err,sg) for err in product((-1,1),repeat=4) for sg in (-1,1)))


def stationary(write):
    data=[]
    for label,parts in (("117",PRIOR),("swap",SWAP),("190",BASELINE),("240",DIRECT240),("fitted",CONFIG)):
        for leak,err,sg in product((1.65,3.20,5.,10.,15.,25.),product((-1,1),repeat=4),(-1,1)):
            data.append(dict(network=label,**evaluate(parts,err,sg,leak)))
    table("run-static",data,write)
    fit=[r for r in data if r["network"]=="fitted" and abs(r["EN_source_uA"])<=10.]
    for k in ("EN_1V65_spare_mV","source_spare_uA","retained_spare_mV"):
        require(min(r[k] for r in fit)>0,k)
    require(all(r["U154_low_at300mV_uA"]>-50. for r in fit),"RESET sink")
    require(all(min(r["retained_spare_mV"] for r in data if r["network"]==mode)<0
                    for mode in ("117","swap","fitted")),"gate tail adverse controls")
    print("U154 DC",*(min(r[k] for r in fit) for k in
                      ("EN_active_V","source_spare_uA","retained_spare_mV")),flush=True)


def one(job):
    family,parts,signs,vh,leak,drive,*hold=job
    text,names,conditions=deck(parts,signs,vh,leak,drive,*hold)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"run.cir"
        path.write_text(text)
        x=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b",path],cwd=tmp,
                   capture_output=True,text=True,timeout=90,check=True)
    values=dict(re.findall(r"^([a-z0-9_]+)\s*=\s*([0-9eE.+-]+)",x.stdout,re.M))
    # When discharge never rises above 2.5 V collect the final value.
    # Every missing crossing is a failed case. A missing sample or a
    # solver abort is a fatal error, even for a known negative control.
    missing=set(names)-set(values)
    require(all(k.startswith("strong") or (hold and k.startswith("reset")) for k in missing),str(missing))
    rows=[]
    for j,(highz,sg,vg,cap,v,load) in enumerate(conditions):
        def get(field):
            return float(values[field+str(j)])
        tail=get("final")
        no_cross="strong"+str(j) in missing
        require(not no_cross or tail<=2.5,"unexpected missing crossing")
        rising=1e6*(get("inhibit")-get("en"))
        falling=1e6*(get("stop")-get("release"))
        stop=1e6*get("stop")-85.
        strong="" if no_cross else get("strong")*1.e6-85.
        acceptable=(not no_cross and max(rising,falling)<.1 and stop<30.
                    and get("high")>1.65 and strong<150. and tail>2.5)
        rows.append(dict(group=family,R159_nom=parts[0],R166_nom=parts[1],R167_nom=parts[2],
             R164_nom=parts[3],vertices=" ".join(map(str,signs)),bias_V=vh,
             source_uA=sg*leak,loaded_run_V=v,weak=highz,Vgs=vg,shunt_pF=cap,gate_pF=load,
             EN_high=get("high"),rising_overlap_us=rising,falling_overlap_us=falling,
             to_EN_low_us=stop,gate_us=get("gate")*1.e6-85.,strong_us=strong,tail_V=tail,
             control=family!="candidate",admitted=acceptable,
             netlist_sha256=sha256(text.encode()).hexdigest()))
        if hold:
            rr,rp,near,remote,tolerance=hold[0]
            absent="reset"+str(j) in missing
            require(not absent or get("finalmr")>=.82,"missing MR crossing")
            release_us="" if absent else get("reset")*1.e6-85.
            rows[-1].update(R827_ohm=rr,MR_pull_ohm=rp,raw_added_pF=near,MR_pF=remote,
                ready_V=get("ready"),to_MR_820mV_us=release_us,tail_MR_V=get("finalmr"),
                tolerance=tolerance,admitted=acceptable and not absent and release_us<35.)
    return rows


def simulate(spice,write,jobs=1):
    stationary(write)
    materialize("run.cir",deck(CONFIG,(1,1,-1,-1))[0],write)
    if not spice:
        require((HERE/"run-HOLD.csv").exists(),"run with --spice first")
        return
    tests=[("candidate",CONFIG,err,v,10.,3.001)
           for err,v in product(product((-1,1),repeat=4),(3.50,4.55,5.10))]
    tests.extend((label,parts,err,3.5,leak,3.001)
           for label,parts in (("117",PRIOR),("swap",SWAP),("fitted-extra",CONFIG))
           for err,leak in product(((1,1,-1,1),(-1,1,1,1)),(3.2,10.,25.)))
    tests.extend(("620-HOLD",(1300.,620.,2700.,4700.),(e,-1,1,-1),5.1,10.,3.001) for e in (-1,1))
    tests.extend(("extra-drop",CONFIG,err,3.5,10.,2.95)
            for err in product((-1,1),repeat=4))
    tests.extend(("190",BASELINE,err,v,10.,3.001)
           for err,v in product(product((-1,1),repeat=4),(3.50,4.55,5.10)))
    with ThreadPoolExecutor(jobs) as pool:
        data=[r for case in pool.map(one,tests) for r in case]
    table("run",data,write)
    active=[d for d in data if not d["control"]]
    require(max(d["to_EN_low_us"] for d in active)<15.,"direct Y stress")
    print("U154 gate",len(active),sum(not r["admitted"] for r in active),
              min(r["EN_high"] for r in active),
              *(max(r[k] for r in active if r[k]!="") for k in
              ("rising_overlap_us","falling_overlap_us","to_EN_low_us","strong_us")),flush=True)
    require(any(r["group"]=="620-HOLD" and not r["admitted"] for r in data),"620Ω overlap failure")
    require(len(active)==3072 and all(r["admitted"] for r in active),"U154 handoff")
    require(any(r["strong_us"]=="" and r["group"]=="117" and r["source_uA"]==10. for r in data),
            "old weak-drive failure")


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--jobs",type=int,default=2,choices=range(1,6))
    a=cli.parse_args()
    simulate(True,a.write,a.jobs)
