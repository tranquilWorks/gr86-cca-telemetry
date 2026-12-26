"""U154 RUN divider, buffered U1402 reset and orphaned-rail handoff.

The U151 enable and discharge Q153 gate still see the *same* RUN pin.
No extra drive current, slower cutoff or improved master rail behavior
is inferred from the new load. The old direct MR connection remains a
test case including an unpowered supervisor with no output sink.
"""
from itertools import product
from math import exp
from handoff import CONFIG,DIRECT240,actual
from report import require

TOP,LOW,BIAS=68100.,19600.,470000.
VERTICES=tuple(product((-1,1),repeat=4))


def node(top,bottom,bias,supply,shift,i):
    # Thevenin source seen from RUN. shift is V(local GND)-V(RUN GND).
    z=1/(1/bottom+1/bias)
    drive=shift+(supply/bias+i)*z
    return z,drive,top+z


def static(emit):
    # For the Thevenin analysis enumerate worst opposing signs of the
    # R827/829 series, R830 return and R831 weak pullup independently.
    # The 1k and 68.1k resistors are in series with no other DC terminal.
    # Include the explicit 50 uA legacy source even with X=0/high-Z.
    rows=[]
    for version,load,biaserr,accuracy,n,leak in product(
          ("direct240","buffered"),(0.,50.,75.),(.0125,.025,.035,.05),(.0125,.025),
          (1.60,1.70,1.80,3.,3.11605,3.46,3.49),(.05,1.,2.)):
        if version=="direct240" and (leak!=1. or biaserr!=.0125):continue
        # Independent leakage signs. Select the adverse return offset
        # analytically when checking gate VGS, not the EN sign.
        points=[]
        for (a,b,h,s,d) in product((-1,1),repeat=5):
            top=(TOP+1000.)*(1.+accuracy*a)
            r=LOW*(1.+accuracy*b)
            e=BIAS*(1.+biaserr*h)
            offset=s*.08
            z,drive,series=node(top,r,e,n,offset,d*leak*1.e-6)
            if version=="direct240":
                top=1000.*(1.+accuracy*a)
                z=45000.
                drive=offset+n+z*d*.5e-6
                series=top+z
            for es,(ia,ib) in product(VERTICES,product((-10e-6,10e-6),(-2e-6,2e-6))):
                p,q,t,g=actual(DIRECT240 if version=="direct240" else CONFIG,es,accuracy)
                path=p+q+t
                zero=ia*t+ib*(q+t)
                # Current from RUN into EN and Q153 = (raw-zero)/path.
                phi=(load*1.e-6+zero/path+drive/series)/(1./path+1./series)
                held=max(.30,phi)
                low=held-(held-zero)*p/path+.05
                tr=2.e-8+min(2.,.000625*exp((low-.40)/.035))
                y=2.5*(1.+g*tr)+11.e-6*g-.05
                sink=max(0.,load*1.e-6+(drive-.30)/series-(.30-zero)/path)
                current=(3.001-zero)/path+max(0.,(3.001-drive)/series)
                en=(3.001+(p+q)*ia+p*ib)*t/path
                def local(raw):
                    return drive-offset+(raw-drive)*z/series
                high=min(local(3.001),local(5.10))
                points.append((phi,low,tr,y,sink,current,en,local(held),
                               local(phi),high,local(5.10),(5.10-drive)/series))
        hi=[max(x) for x in zip(*points,strict=True)]
        lo=[min(x) for x in zip(*points,strict=True)]
        elevated=version=="direct240"
        rows.append(dict(circuit=version,external_uA=load,input_uA=.5 if elevated else leak,
          rail_V=n,drift=accuracy,R831_drift=biaserr,cases=len(points),
          orphan_max_V=hi[0],orphan_min_V=lo[0],orphan_to300_mV=1000*(.3-hi[0]),
          gate_max_V=hi[1],gate_uS=hi[2]*1.e6,Y_requirement_V=hi[3],
          sink_300_uA=hi[4]*1.e6,VOH_load_uA=hi[5]*1.e6,EN_high_V=lo[6],
          input_off=hi[7],input_min=lo[8],input_on=lo[9],input_ceiling=hi[10],
          RUN_added_high_uA=hi[11]*1.e6,release_margin_mV=1000*(lo[9]-(n*.70 if elevated else .61)),
          assert_margin_mV=1000*((n*.30 if elevated else .3704)-hi[7])))
    emit("RUN-bias",rows)
    fit=[r for r in rows if r["circuit"]=="buffered" and r["input_uA"]<=1. and
          r["external_uA"]<=50. and r["drift"]==.0125]
    print("RUN limited bias",*(min(r[k] for r in fit) for k in
          ("orphan_to300_mV","input_min","release_margin_mV","assert_margin_mV","EN_high_V")),
          *(max(r[k] for r in fit) for k in ("gate_uS","Y_requirement_V","VOH_load_uA","RUN_added_high_uA")))
    require(all(r["orphan_to300_mV"]>0. and r["sink_300_uA"]<50. and
             r["VOH_load_uA"]<800. and r["gate_uS"]<=20. and r["input_min"]>=0. and
             r["input_ceiling"]<=5.5 and r["release_margin_mV"]>0. and
             r["assert_margin_mV"]>0. and r["EN_high_V"]>1.65 for r in fit),
             "buffered RUN drive and handoff")
    require(any(r["orphan_max_V"]>.30 and r["circuit"]=="direct240" and
             r["external_uA"]==0. and r["drift"]==.0125 for r in rows) and
             any(r["orphan_max_V"]>.30 and r["circuit"]=="buffered" and
             r["external_uA"]==75. and r["drift"]==.0125 for r in rows),
             "historical orphan and leak controls")


def vectors(rails=CONFIG):
    lower=31600. if rails==DIRECT240 else LOW
    # 50 pF includes the individual 25 pF load ceiling, alternate probe
    # and coupling reserve at RUN_DIV. Include the 60 pF intermediate
    # branch, the separate 30 pF pickup at RUN and the former 20 pF load.
    # Raise the source limit above 800 µA to expose the earlier charge
    # pressure when the supervisor can actually drive a near-5V gate.
    for v,sign,drive in product(VERTICES,(-1,1),(.8,2.)):
        for y in (3.30,5.10):
            yield ("full",v,y,lower,50.,sign,1.,50.,drive,.0125,.025)
    for v,c,e,k in product(((1,1,1,1),(1,1,-1,-1)),(5.,25.,50.),(-1,1),(.05,1.)):
        yield ("short",v,5.10,lower,c,e,k,0.,2.,.0125,.0125)
    for v,c,e,b in product(((1,1,1,1),(1,1,-1,-1)),(25.,50.),(-1,1),
                           (30100.,30900.,31600.,33200.) if rails==DIRECT240 else (18700.,19100.,19600.,20500.)):
        yield ("ratio",v,5.10,b,c,e,1.,50.,2.,.0125,.025)
    for v,e,t,leak in product(((-1,-1,1,1),(1,1,-1,-1),(1,1,1,1)),(-1,1),
                               (.0125,.025),(1.,2.)):
        yield ("drift",v,5.10,lower,50.,e,leak,50.,2.,t,.025)


def make(job,rails=CONFIG):
    from handoff import deck
    tag,vertex,y,b,cap,d,leak,loss,mA,tol,age=job
    # Late fall (+1) needs a low R829 and R827, high R830, low
    # R831, positive comparator source current, high supply and the
    # most negative local ground. Reverse all for a reluctant pickup.
    wire=1000.*(1.-tol*d)
    top,bias=(110000.,750000.) if rails==DIRECT240 else (TOP,BIAS)
    rt=(top+1000.)*(1.-tol*d)
    rb=b*(1.+tol*d)
    supply=3.49 if d>0 else 1.60
    raw,_,cases=deck(rails,vertex,y,10.,3.001,(rt,rb,30.,cap,tol))
    lines=[]
    for line in raw.splitlines():
        if line.startswith("Bo"):
            line=line.replace("min(800u",f"min({mA}m")
        if line.startswith("R827x"):
            i=line.split()[0][5:]
            lines+= [f"R827x{i} raw{i} path{i} {wire}",f"Cb{i} path{i} 0 60p",
                f"R829x{i} path{i} input{i} {rt-wire}"]
            continue
        if line.startswith("Vpu"):
            i=line.split()[0][3:]
            hi=cases[int(i)][0]
            lines+=[f"Vpu{i} pu{i} 0 {-d*.080}",f"Vref{i} ref{i} pu{i} {supply}",
               f"R831x{i} ref{i} input{i} {bias*(1.-d*age)}",
               f"Ibias{i} 0 input{i} {d*leak}u"]
            if hi:
                lines+=[f"Iraw{i} 0 raw{i} PWL(0 0 85u 0 85.02u {loss}u)"]
            for name,n,level in (("rh","raw",.7*3.46+.08),("rx","raw",.7*3.49+.08),
                                ("rl","raw",.30),("od","input",.3704-d*.08),
                                ("vl","input",.4704-d*.08),("vh","input",.51-d*.08)):
                lines.append(f".meas tran {name}{i} WHEN v({n}{i})={level:.12g} FALL=1")
            lines += [f".meas tran rawend{i} FIND v(raw{i}) AT=299u",
                      f".meas tran rawhi{i} FIND v(raw{i}) AT=84u"]
            continue
        if not line.startswith("Imr"):
            lines.append(line)
    text="\n".join(lines)+"\n"
    for token in ("R827x","R829x","R831x","Ibias","Vref"):
        require(text.count(token)==len(cases),"RUN deck injection "+token)
    require("Imr" not in text and text.count("Iraw")==len(cases)//2,"orphan branch")
    return text,cases


def evaluate(job,rails=CONFIG):
    import os,subprocess,re,tempfile
    from pathlib import Path
    from hashlib import sha256
    tag,vertex,y,b,cap,d,leak,loss,mA,tol,age=job
    text,cases=make(job,rails)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"handoff.cir"
        p.write_text(text)
        sim=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b",str(p)],cwd=tmp,
                        capture_output=True,text=True,timeout=180,check=True)
    nums={k:float(x) for k,x in re.findall(r"^([a-z]+[0-9]+)\s*=\s*([0-9eE.+-]+)",sim.stdout,re.M)}
    groups=[]
    for i,(z,sg,vt,cgd,voh,load) in enumerate(cases):
        def read(n):
            require(n+str(i) in nums,("RUN readback",job,i,n))
            return nums[n+str(i)]
        def t(n):
            return read(n)*1.e6
        groups.append(dict(case=i,highZ=z,EN_sign=sg,vt_V=vt,shunt_pF=cgd,
                   forced_V=voh,Q153_pF=load,EN_high_V=read("high"),high_V=read("ready")+d*.08,
                   final_V=read("finalmr")+d*.08,gate_high_V=read("final"),
                   raw_high_V=read("rawhi"),raw_end_V=read("rawend"),
                   EN_low_us=t("stop")-85.,strong_us=t("strong")-85.,
                   rising_overlap_us=t("inhibit")-t("en"),falling_overlap_us=t("stop")-t("release"),
                   RUN300_us=t("rl")-85.,RUN70_to_300_us=t("rl")-t("rh"),
                   RUN70_to_470_us=t("vl")-t("rh"),
                   RUN70_to_OD_us=t("od")-t("rh"),early_to_OD_us=t("od")-t("rx"),
                   differential_mV_us=100./(t("od")-t("vl"))))
    digest=sha256(text.encode()).hexdigest()
    records=[]
    for flag in (False,True):
        sel=[c for c in groups if c["highZ"]==flag]
        base=dict(group=tag,vertex=" ".join(map(str,vertex)),Y_V=y,R830_ohm=b,C_pF=cap,corner=d,
                 leakage_uA=leak,extra_if_open_uA=loss,drive_mA=mA,tolerance=tol,R831_drift=age,
                 open=flag,deck=digest,count=len(sel))
        for k in tuple(sel[0])[7:]:
            extremum=min if k in ("EN_high_V","high_V","gate_high_V","differential_mV_us") else max
            data=extremum(sel,key=lambda x:x[k])
            base[k]=data[k]
            base[k+"_case"]=data["case"]
        base["earliest_min_V"]=min(q["final_V"] for q in sel)
        base["guard20_us"]=20.-base["early_to_OD_us"]-2.-4.1
        records.append(base)
    return records


def output(emit):
    # Table 6.5 specifies the output swing at VS=5 V only. Check twice
    # the worst upper dc MR pull, independently of the falling threshold.
    # Assign full output charge after the typical switching time, no
    # credit for the internal pull improving rise or the first 50% swing.
    # The actual output and delay must be measured at installed voltage.
    rows=[]
    for v,offset,drop,cap,i,t in product((1.60,1.70,1.80,3.,3.11605,3.46),
              (.03,.08),(.10,.20,.40),(15.,30.,60.,100.),(100.,200.,3000.),(.36,.70,2.)):
        rise=v-.02-offset-drop
        stop=drop+offset+.02
        mrhi=.7*v
        mrlo=.3*v
        steady=(v+.02+offset)/.045+.5
        travel=(v+.02+offset-mrlo)*cap
        ta=t+travel/(i-steady)
        tb=t+cap*mrhi/(i-.5)
        rows.append(dict(VCC=v,ground_V=offset,swing_V=drop,MR_pF=cap,drive_uA=i,intrinsic_us=t,
                  MR_uA=steady,DC_high_mV=1.e3*(rise-mrhi),DC_low_mV=1.e3*(mrlo-stop),
                  active_drawdown_mV=1.e3*(v-rise),release_to_high_us=tb,
                  shutdown_to_low_us=ta,additional_delay_us=2.-ta,
                  current_allowance_uA=205./45.-1.e6*(v-rise)/45000.))
    emit("RUN-output",rows)
    selected=[r for r in rows if r["VCC"]>=3. and r["swing_V"]==.10 and
              r["MR_pF"]<=60. and r["drive_uA"]==200. and r["intrinsic_us"]<=.70]
    require(min(min(r["DC_low_mV"],r["DC_high_mV"],r["additional_delay_us"],
                r["current_allowance_uA"]) for r in selected)>0.
         and min(r["DC_low_mV"] for r in rows)<0.
         and min(r["additional_delay_us"] for r in rows)<0.
         and min(r["current_allowance_uA"] for r in rows)<0.,"MR partial voltage/flight controls")
    # Fault if the bias pull cannot keep RUN_DIV within the recommended
    # range once the comparator operates, or if abs-max is crossed before.
    cold=[]
    for v,raw,e,d,ground,leak in product((0.,.30,.8,1.,1.45,1.59,1.60,1.80,3.,3.46),
              (-.05,0.,.30,3.001,5.10),(-1,1),(-1,1),(-.08,.08),(-1.,1.)):
        top=(TOP+1.e3)*(1.+.0125*e)
        z,source,total=node(top,LOW*(1.+.0125*d),BIAS*(1.-.025*d),v,ground,leak*1.e-6)
        pin=source-ground+(raw-source)*z/total
        cold.append(dict(VCC=v,raw_V=raw,upper_sign=e,bias_sign=d,ground_V=ground,
             input_source_uA=leak,input_V=pin,absolute_V=min(6.-pin,.30+pin),
             powered_floor_V=pin if v>=1.6 else "",measurement_required=v<1.8,
             sensor_delay=v<3.0,input_above_supply=pin>v))
    emit("RUN-sequence",cold)
    require(min(r["absolute_V"] for r in cold)>0. and
            any(r["input_above_supply"] for r in cold) and
            min(r["input_V"] for r in cold if r["VCC"]>=1.60 and r["raw_V"]>=0.)>0.,
            "input before bias")
    # The monitor's power-up interval does not start until 1.60 V.
    # Reset is held by U1402 SENSE independently. Preserve model times
    # that would extend startup, including a stuck-output case.
    boot=[]
    for ramp,ceiling,threshold,por in product((1.,1.5,2.2,5.,11.),(3.28,3.46),
                                               (3.02395,3.11605),(.5,1.,2.,5.,100.)):
        start=ramp*1.60/ceiling
        sense=ramp*threshold/ceiling
        late=max(0.,start+por-sense)
        boot.append(dict(slope_fullscale_ms=ramp,plateau_V=ceiling,threshold_V=threshold,
            delay_after_1V6_ms=por,MR_late_after_sense_ms=late,additional_ms=late,
            latest_sensor_after_sense_ms=late+28.,U202_previous_latest_ms=398.953,
            remaining_420ms_ms=420.-398.953-late))
    emit("RUN-powerup",boot)
    require(all(r["remaining_420ms_ms"]>0 for r in boot if r["delay_after_1V6_ms"]<=5.)
           and min(r["remaining_420ms_ms"] for r in boot)<0.,"unknown POR release delay")
    print("MR time incl 0.70us intervention",max(r["shutdown_to_low_us"] for r in selected),
          "rise",max(r["release_to_high_us"] for r in selected))


def dynamic(emit,spice,write,rails):
    import csv
    from concurrent.futures import ThreadPoolExecutor
    from hashlib import sha256
    from report import HERE,materialize
    cases=list(vectors(rails))
    chosen=next(j for j in cases if j[:3]==("full",(1,1,1,1),5.10) and j[5]==1 and j[8]==2.)
    prior=rails==DIRECT240
    name="RUN-direct243" if prior else "RUN-buffer"
    materialize(name+".cir",make(chosen,rails)[0],write)
    if spice:
        rows=[]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for i,groups in enumerate(pool.map(lambda j:evaluate(j,rails),cases),1):
                rows.extend(groups)
                if i%32==0:
                    print("RUN buffer",i,len(cases),flush=True)
        emit(name,rows)
    with (HERE/(name+"-HOLD.csv")).open() as f:
        data=list(csv.DictReader(f))
    require(len(data)==416 and len(data)==2*len(cases),"monitor count")
    for i,(arg,flag) in enumerate(product(cases,(False,True))):
        r=data[i]
        text,vector=make(arg,rails)
        require(r["deck"]==sha256(text.encode()).hexdigest() and
              r["group"]==arg[0] and r["open"]==str(flag) and int(r["count"])==len(vector)//2,
              ("RUN case binding",i))
        for k,x in zip(("Y_V","R830_ohm","C_pF","corner","leakage_uA",
                   "extra_if_open_uA","drive_mA","tolerance","R831_drift"),arg[2:],strict=True):
            require(float(r[k])==x,("RUN metadata",i,k))
        require(abs(float(r["guard20_us"])+float(r["early_to_OD_us"])-13.90)<1.e-6,
                "RUN allocation")
    passed=[r for r in data if float(r["R830_ohm"])==(31600. if prior else LOW) and
            float(r["leakage_uA"])<=1. and float(r["tolerance"])<=.0125]
    def small(k,rs=passed):
        return min(float(r[k]) for r in rs)
    def large(k,rs=passed):
        return max(float(r[k]) for r in rs)
    require(all(small(k)>v for k,v in (("EN_high_V",1.65),("high_V",.61),
              ("gate_high_V",2.5),("earliest_min_V",0.),("guard20_us",0.))) and
            all(large(k)<v for k,v in (("strong_us",150.),("EN_low_us",15.),("raw_end_V",.30),
              ("RUN70_to_300_us",60.),("rising_overlap_us",.1),("falling_overlap_us",.1))),
            "RUN monitor opposed timings")
    require(large("RUN300_us")>50. if prior else large("RUN300_us")<50.,
            "sudden loss 50us control")
    if prior:
        require(small("guard20_us",[r for r in data if r["R830_ohm"]=="33200"])<0. and
            small("EN_high_V",[r for r in data if r["tolerance"]=="0.025"])<1.65 and
            small("high_V",[r for r in data if r["leakage_uA"]=="2"])<.61,
            "resistor and leakage adverse cases")
    print("RUN opposed trajectories",len(data)*32,"fitted",len(passed)*32,
        "min OD 20 us spare",small("guard20_us"),"min EN",small("EN_high_V"),
        "latest U151 EN / RUN300 / shunt",large("EN_low_us"),large("RUN70_to_300_us"),large("strong_us"))


def monitor(emit,spice,write):
    static(emit)
    output(emit)
    dynamic(emit,spice,write,DIRECT240)
    dynamic(emit,spice,write,CONFIG)
    from run_line import contact
    contact(emit)
    from shelf import study
    study(emit,spice,write)
    from run_cross import retained
    retained(emit,spice,write)
    from run_filter import extra
    extra(emit,spice,write)
    from run_recross import recross
    recross(emit,spice,write)
    from inrush import verify
    verify(emit,spice,write)
    from run_trade import verify as alternatives
    alternatives(emit,spice,write)
    from oil_permit import verify as oil
    oil(emit,spice,write)
    from prior244 import verify as prior
    prior()
    from run_choices import compare
    compare(emit,spice)
    from prior252 import verify as stages
    stages()
    if spice:
        import subprocess,sys
        from report import HERE
        subprocess.run([sys.executable,"-B",str(HERE/"solver_inputs.py")],check=True)


if __name__=="__main__":
    from report import table
    monitor(lambda n,d:table(n,d,False),False,False)
