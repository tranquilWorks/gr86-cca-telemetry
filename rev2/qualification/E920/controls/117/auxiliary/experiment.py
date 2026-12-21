"""E9.20 selected and defeated 3.3 V candidates. Time in microseconds."""
from itertools import product
from limits import PROTECTION_A,FMIN,FMAX,FSW_KHZ,LINK,LINK_MIN,LINK_MAX
from pathlib import Path
import csv
from functools import lru_cache
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent.parent/"E912"/"checks"/"power"
PORTS = {"C201.1":1,"C204.1":2,"C801.1":3,"U153.1":5}


def routes():
    paths={}
    with (OLD/"U151-routes.csv").open() as f:
        for row in csv.DictReader(f):
            if row["stack"] != "E912":
                continue
            i,j=(PORTS[row[k]] for k in ("from_port","to_port"))
            key=(int(row["T_C"]),row["source"])
            r,l=paths.setdefault(key,([[0.]*6 for _ in range(6)],[[0.]*6 for _ in range(6)]))
            if r[i][j] or l[i][j]:
                raise ValueError("duplicate impedance")
            r[i][j]=float(row["mOhm"])*.001
            l[i][j]=float(row["nH"])*.001
    if len(paths)!=9 or any(not m[i][j] for p in paths.values() for m in p for i in PORTS.values() for j in PORTS.values()):
        raise ValueError("incomplete impedance")
    return paths


ROUTES=routes()


@lru_cache(maxsize=None)
def network(temperature,source,link=None):
    """Replace just the common R153 in every element of the frozen Z-matrix."""
    original,l=ROUTES[temperature,source]
    nominal={-40:.046,25:.050,125:.054}[temperature]
    if link is None:link=2.*nominal
    corrected=[[x+(link-nominal if i in PORTS.values() and j in PORTS.values() else 0.)
                for j,x in enumerate(row)] for i,row in enumerate(original)]
    return corrected,l


def divider(sign,ppm=2,trim=True,age=.001,lower_ppm=2,temperature_delta=125,
            trim_error=.033,initial=.0001,contact=.05,fb_nA=150.):
    t=4700.*(1+sign*(initial+ppm*temperature_delta*1.e-6+age))+contact*sign
    b=2000.*(1-sign*(initial+lower_ppm*temperature_delta*1.e-6+age))-contact*sign
    q=1.e6*(1-sign*trim_error)
    top=t
    if trim:b=b*q/(b+q)
    return (1+sign*.015)*(1+top/b)+sign*fb_nA*1.e-9*top


def trial(label,*,old=False,temperature=125,source="L151.2",trace=False,level=1,
          cs=40.,cb=38.,card=12.,edge=.1,kind="full",phase=.25,dt=.01,
          gain=12.,zero=3.,pole=140.,ramp=.35,pulses=2,hold=75.,cff=None,extra=0.,alt=None,
          vref=None,vin=None,freq=None,L=None,esr=None,esl=None,mode="required",link=None,prior=False,age=.001,trim_error=.033,
          fitted=False, added_A=None, base_add=False, shaped=False, c801=10.):
    """Synchronous load transfer. No reset, zeroing or cancellation between attempts."""
    if link is None:
        link={-40:.046,25:.050,125:.054}[temperature]*(1 if old or prior else 2)
        if fitted:
            link={-40:LINK_MIN,25:LINK,125:LINK_MAX}[temperature]
    r,l=network(temperature,source,link)
    if cff is None:cff=0. if old else 470. if prior else 330.
    t={-40:0,25:1,125:2}[temperature]
    if vin is None:vin=(5.10,4.90,4.55)[t]
    if freq is None:freq=FSW_KHZ if fitted else (440.,400.,360.)[t]
    if L is None:L=(4.352,6.8,8.16)[t]
    if esr is None:esr=(.001,.005,.010)[t]
    if esl is None:esl=(.00025,.0007,.002)[t]
    if vref is None:
        vref=divider(level,5 if old else 2,not old,.0005 if old else age,
                     5 if old or prior else 2,trim_error=trim_error)
    dcr=(.015,.023,.0410935)[t]
    hot=(.9,1.,2.)[t]
    bank=(544.,680.,816.)[t]
    r158=(4.448,4.75,5.332)[t]
    r171=(319.11,330.,340.89)[t]
    r168=(990.,997.5,990.)[t]
    if alt is None:alt=not old
    u801=((.125,.155,.2065) if alt else (.058,.085,.154649))[t]
    # C167 and C169 belong to the old branch only. J801 bypass is
    # downstream of U801 in both configurations.
    aux=(cb*1.1/49.5 if old else 0.)
    caps=[cs,cb*(28.4/(49.5 if old else 60.4)),cb*((10. if old else 22.)/(49.5 if old else 60.4)),
          cb*10./(49.5 if old else 60.4),card,aux]
    if c801!=10.:
        if old:raise ValueError("historical card variant")
        caps[1:4]=[cb*x/(50.4+c801) for x in (28.4,22.,c801)]
    # E917 C201 group excluding C167 has 28.4 uF, C204 10 uF,
    # C801 10 uF. Use E917 49.5 uF including .1 uF C169 in that comparison.
    # Nominal bleed and divider are inside the .230 A auxiliary budget.
    if kind=="sd":
        base=[.0005,.240,.226,.0035,0.,0.]
        delta=[0.,0.,0.,0.,.180,0.]
    else:
        base=[.0005,.010,.006,.0035,0.,0.]
        delta=[0.,.230,.220,0.,.180,0.]
        if kind=="simultaneous" or (kind=="standby" and shaped):delta[2]+=.005
        if kind=="transmit":delta[1]+=.120
        if kind=="application":delta[3]+=.180; delta[4]=0.
        if kind in ("no-card","standby"):delta[4]=0.
        if kind=="start-peak":
            # Current-limited U801 inrush, upstream of disconnected card.
            base=[.0005,.24,.226,.0035,0.,0.]
            delta=[0.,0.,0.,.244,0.,0.]
    if alt and card>0.:base[4]+=.0036
    # No capacitance credit for the switch, logic or supervisor bypasses.
    # Use a simultaneous edge for the new logic, plus explicit DC-load tests.
    if added_A is None:added_A=PROTECTION_A if fitted else 0.
    (base if base_add or kind in ("sd","start-peak") else delta)[2]+=added_A
    values=[label,int(old),int(trace),pulses,vref,vin,freq,L,dcr,esr,esl,ramp,gain,zero,pole,
            edge,phase,dt,hot,bank,.0004284,r158,r171,r168,u801,hold,cff,extra]
    for group in (caps,base,delta,*r,*l):
        values.extend(group)
    info=dict(id=label,mode=mode,old=int(old),profile=kind,
        series_mOhm=link*1000,model="E917" if old else "E918" if prior else "E920" if fitted else "E919",
        drift_ppm=age*1e6,trim_bound_ppm=trim_error*1e6,T_path_C=temperature,source=source,
        ref_V=vref,vin_V=vin,f_kHz=freq,L_uH=L,local_uF=cs,remote_uF=cb,SD_uF=card,
        ESR_mOhm=esr*1e3,ESL_nH=esl*1e3,series_SD_ohm=u801,gain_A_V=gain,
        zero_kHz=zero,pole_kHz=pole,ramp_A_us=ramp,phase_fraction=phase,edge_us=edge,
        pulses=pulses,hold_us=hold,Cff_pF=cff,extra_on_ns=extra*1000,maxstep_ns=dt*1000,low_A=sum(base),high_A=sum(base)+sum(delta))
    if shaped:
        if prior or old:
            raise ValueError("use historical nominal shaping on old controls")
        drift=.0001+.000250+age
        rtop=4700.*(1+level*drift)+.05*level
        rbot=2000.*(1-level*drift)-.05*level
        shunt=1.e6*(1-level*trim_error)
        scale=1+rtop*(1/rbot+1/shunt)
        values.extend([scale,rtop])
        info.update(feedback_scale=scale,R155_ohm=rtop,R156_ohm=rbot,R174_ohm=shunt,
                    C801_weight=c801,C801_effective_uF=caps[3])
    return info," ".join(str(v) for v in values)


from report import require,rows


from stimuli import scenarios as corners


def margins(a):
    b=dict(source_low_mV=1000*(a["source_lo"]-3.25),source_high_mV=1000*(3.46-a["source_hi"]),
           applied30_low_mV=1000*(a["source_lo"]-a["ref_V"]+.03),
           applied30_high_mV=1000*(a["ref_V"]+.03-a["source_hi"]),
           settled_floor_mV=1000*(min(a["initial_mean_V"],a["recovered_min_V"])-3.28),
           steady_ripple_mV=1000*(.030-max(a["initial_down_V"],a["initial_up_V"])),
           peak_headroom_A=3.18-a["peak_A"],valley_headroom_A=.75+a["valley_A"],
           initial_offset_mV=1000*(.005-abs(a["initial_mean_V"]-a["ref_V"])),
           FB_low_reserve_pct=(a["fb_min_ratio"]-.95)*100,
           FB_high_reserve_pct=(1.10-a["fb_max_ratio"])*100,
           RCB_threshold_margin_A=a["min_U801_A"]+.5,
           unity_recovery_mV=1000*(.005-a["recovery_error_V"]))
    for tap in ("C201","C204","C801","J801"):
        if tap=="J801" and a["SD_uF"]==0.:
            b["J801_low_mV"]=b["J801_high_mV"]=""
            continue
        b[tap+"_low_mV"]=1000*(a[tap+"_lo"]-3.00)
        b[tap+"_high_mV"]=1000*(3.46-a[tap+"_hi"])
    b["U202_hold_mV"]=1000*(min(a["C201_lo"],a["C204_lo"])-.005-3.11605)
    b["upper_guard_mV"]=min(v for k,v in b.items() if v!="" and not k.startswith("applied") and k.endswith("_high_mV"))-5
    b["lower_guard_mV"]=min(v for k,v in b.items() if v!="" and not k.startswith("applied") and k.endswith("_low_mV"))-5
    if a["hold_us"]>=1000.:
        b["steady_ripple_mV"]=min(b["steady_ripple_mV"],
            1000*(.030-max(a["last_plateau_max_V"]-a["plateau_low_V"],a["plateau_high_V"]-a["last_plateau_min_V"])))
        b["settled_floor_mV"]=min(b["settled_floor_mV"],1000*(a["last_plateau_min_V"]-3.28))
    b["rail_screen"]=min(b["upper_guard_mV"],b["lower_guard_mV"],b["U202_hold_mV"],b["settled_floor_mV"],
                         b["steady_ripple_mV"],b["initial_offset_mV"],b["unity_recovery_mV"],
                         b["peak_headroom_A"],b["valley_headroom_A"])>=0 and not a["duty_clamps"]+a["limit_hits"]
    return b


def evaluate(emit,tested):
    # E912 extracted point resistance. Exercise the pessimistic assumption
    # that the entire load may traverse each path. Include up to 39.3%
    # more copper resistance at 125C. Use a separately measured five mV
    # return allowance. Report DC plus ripple and switched minima separately.
    loads={r["load"]:float(r["mOhm"])*.001 for r in rows("paths.csv") if r["stack"]=="E912"}
    sinks=[r["load"] for r in rows("paths.csv") if r["stack"]=="E912" and r["net"]=="+3V3"]
    for s,surrogate in (("U1201.6","U601.16"),("U1202.6","U601.16"),("U402.8","U601.16"),
                        ("U1002.5","U1002.3"),("U1301.5","U1301.12"),("U1301.8","U1301.12"),
                        ("U301.5","U301.3"),("U202.3","U202.5"),("U202.6","U202.5")):
        loads[s]=loads[surrogate]
        sinks.append(s)
    paths=[]
    for mode in ("intermediate","floor","joint-impedance","trimmed-C170","thermal-C170","stacked-humidity","bias-stack","target","path","retry","mixed","sustained","settling","mixed-bias","standby","socket-empty","socket-range","off-overload","cold-edge"):
        for profile in ("sd","full","simultaneous","transmit","application","standby","no-card","start-peak"):
            cases=[r for r in tested if r["mode"]==mode and r["profile"]==profile and (mode!="settling" or r["Cff_pF"]>0)]
            if not cases:
                continue
            for tap in [*sinks,"J801.4"]:
                if tap=="J801.4" and not any(r["SD_uF"]>0 for r in cases):
                    continue
                drop=loads["R153.1"]*1.393+LINK_MAX+loads["U801.1" if tap=="J801.4" else tap]*1.393
                lo=3.11605 if tap=="U202.5" else 3.
                def low(r):
                    card=(r["series_SD_ohm"]*.184) if tap=="J801.4" else 0.
                    return r["source_lo"]-r["high_A"]*drop-card-.005
                floor=min(low(r) for r in cases)
                peak=max(max(r[k+"_hi"] for k in ("source","C201","C204","C801","J801")) for r in cases)+.005
                paths.append(dict(group=mode,step=profile,load=tap,total_path_mohm=drop*1e3,
                      min_screen_V=floor,max_screen_V=peak,low_mV=(floor-lo)*1e3,high_mV=(3.46-peak)*1e3))
    emit("path",paths)
    approved=[r for r in paths if r["group"] in ("joint-impedance","trimmed-C170","thermal-C170","target","path","retry","mixed","sustained","settling",
              "standby","socket-empty","socket-range","cold-edge") and r["step"]!="transmit"]
    require(approved and min(min(r["low_mV"],r["high_mV"]) for r in approved)>0,"endpoint voltage")
    print("Whole-current drop + ripple proxy, mV",min(r["low_mV"] for r in paths if r["group"]=="target"))
    convergence=[r for r in tested if r["mode"]=="convergence"]
    errors=[]
    for k in range(0,len(convergence),3):
        coarse,mid,fine=convergence[k:k+3]
        for node in ("source","C201","C204","C801","J801"):
            for sense in ("lo","hi"):
                field=node+"_"+sense
                errors.append(dict(node=field,local=fine["local_uF"],Vref=fine["ref_V"],
                          dt10_minus_2p5_uV=1e6*(coarse[field]-fine[field]),
                          dt5_minus_2p5_uV=1e6*(mid[field]-fine[field]),
                          sign_change=coarse["rail_screen"]!=fine["rail_screen"]))
    require(len(errors)==40 and not any(r["sign_change"] for r in errors),"integration decision changed")
    emit("refinement",errors)
    print("Refinement max deviation uV",max(abs(r["dt10_minus_2p5_uV"]) for r in errors))
    summary=[]
    for mode,k in sorted(set((r["mode"],r["profile"]) for r in tested)):
        group=[r for r in tested if (r["mode"],r["profile"])==(mode,k)]
        fields=("source_low_mV","source_high_mV","upper_guard_mV","lower_guard_mV","U202_hold_mV",
                "J801_low_mV","initial_offset_mV","settled_floor_mV","steady_ripple_mV","unity_recovery_mV",
                "peak_headroom_A","valley_headroom_A")
        summary.append(dict(mode=mode,profile=k,count=len(group),rail_misses=sum(not r["rail_screen"] for r in group),
                            **{f:min((r[f] for r in group if r[f]!=""),default="") for f in fields},
                            clamps=sum(int(r["duty_clamps"]) for r in group)))
    emit("summary",summary)
    accepted=[r for r in tested if r["mode"] in ("target","joint-impedance","trimmed-C170","thermal-C170","path","mixed","settling","socket-range",
                "standby","socket-empty","cold-edge","rated","charge-high","independent") or
                r["mode"] in ("sustained","retry") and r["profile"]!="transmit"]
    def admissible(row):
        return row["rail_screen"] and min(row["FB_low_reserve_pct"],row["FB_high_reserve_pct"],
                          row["RCB_threshold_margin_A"])>0
    require(len(accepted)>400 and all(admissible(r) for r in accepted),
            ("guarded service",[(r["id"],r["mode"]) for r in accepted if not admissible(r)]))
    before=[r for r in tested if r["mode"]=="single-shunt-floor"]
    require(len(accepted)==920 and len(before)==24 and sum(not r["rail_screen"] for r in before)==1
            and abs(min(r["lower_guard_mV"] for r in before)+.1493028)<.0001
            and len([r for r in tested if r["mode"]=="floor"])==24,
            "missing service or adverse cases")
    require(any(not r["rail_screen"] for r in tested if r["mode"]=="strap-stacked-humidity")
            and any(not r["rail_screen"] for r in tested if r["mode"]=="strap-off-overload"),
            "cumulative humidity and incorrect sequencing controls")
    for edit in ({"rail_screen":False},{"RCB_threshold_margin_A":-.001},{"FB_low_reserve_pct":-1.}):
        require(not admissible(accepted[0]|edit),"unsafe rail mutation")
    print("Selected subset",len(accepted),"minimum guarded low and high mV",
          *(min(r[k] for r in accepted) for k in ("lower_guard_mV","upper_guard_mV")))
    require(any(r["upper_guard_mV"]<0 for r in tested if r["mode"]=="amplifier")
            and any(r["duty_clamps"] for r in tested if r["mode"]=="compensation"),"unsupported gain")
    require(all(r["legacy_R158_A"]==r["legacy_charge_A"]==r["legacy_gap_V"]==0 for r in tested),
            "residual branch")
    drift(emit,tested)
    print("Switched conditional data",len(tested),"cases, misses preserved",sum(not r["rail_screen"] for r in tested))


def dynamic(emit):
    data=[]
    params=[]
    for i,(mode,args) in enumerate(corners()):
        if mode=="floor":
            # Preserve the defeated R153-only floor even when R177 cures it.
            historical,source=trial("P%04d"%i,mode="single-shunt-floor",fitted=True,freq=15770./27.4,
                link={-40:.092,25:.100,125:.108}[args["temperature"]],**args)
            data.append(historical)
            params.append(source)
        if mode in {"stacked-humidity","off-overload"}:
            # These failures must remain visible even if the ECO cures them.
            historical,source=trial("S%04d"%i,mode="strap-"+mode,**args)
            data.append(historical)
            params.append(source)
        # Carry every inherited trial. Keep the original 360/440 kHz
        # combinations as adverse/control stimuli in the independent sweep.
        if "freq" in args:
            args["freq"]={360.:FMIN,440.:FMAX}[args["freq"]]
        info,line=trial("W%04d"%i,mode=mode,fitted=True,**args)
        data.append(info)
        params.append(line)
    with tempfile.TemporaryDirectory() as tmp:
        td=Path(tmp)
        sim=td/"cpu"
        env=[str(sim),str(td/"stimulus"),str(td/"response"),str(td/"samples")]
        subprocess.run(["g++","-std=c++17","-ffp-contract=off","-Wall","-O3",str(HERE/"pcmc.cpp"),"-o",str(sim)],
                       cwd=td,check=True,timeout=60)
        (td/"stimulus").write_text("\n".join(params)+"\n")
        subprocess.run(env,cwd=td,check=True,timeout=240)
        with (td/"response").open() as f:
            records=list(csv.DictReader(f))
        with (td/"samples").open() as f:
            traces=list(csv.DictReader(f))
    require(len(records)==len(data),"missing response")
    for info,res in zip(data,records):
        require(info["id"]==res["id"],"mistagged")
        info.update({k:float(v) for k,v in res.items() if k!="id"})
        info.update(margins(info))
    emit("switched",data)
    emit("trace",traces)
    evaluate(emit,data)


def drift(emit,tested):
    """Match each 1 ms stimulus by sign, phase, edge, temperature and tolerance position."""
    from hashlib import sha256
    path=HERE.parent.parent/"E918"/"auxiliary"/"switched-HOLD.csv"
    require(sha256(path.read_bytes()).hexdigest()=="82c6289f9fef3dedbd29368b0cdb84832b1b035c775a4cbf5b3f7bdd4aff0650",
            "unexpected E918 handoff")
    with path.open() as f:
        prior=list(csv.DictReader(f))
    require(sum(r["mode"]=="minimum" and r["profile"]=="full" and r["rail_screen"]=="False"
                for r in prior)==7,"E918 25+25 witness")
    def keyed(data,nominal):
        out={}
        for r in data:
            if r["mode"]!="settling" or not float(r["Cff_pF"]):
                continue
            key=(int(r["T_path_C"]),float(r["phase_fraction"]),float(r["edge_us"]),
                 round(float(r["Cff_pF"])/nominal,5),1 if float(r["ref_V"])>3.3547 else -1)
            require(key not in out and float(r["hold_us"])==1000 and float(r["pulses"])==1,"duplicate phase")
            out[key]=r
        return out
    archived=keyed(prior,470.)
    narrow=keyed([r for r in tested if r["drift_ppm"]==500.],330.)
    broad=keyed([r for r in tested if r["drift_ppm"]==1000.],330.)
    require(len(archived)==108 and archived.keys()==narrow.keys()==broad.keys(),"matched grid")
    pairs=[]
    for k in sorted(archived):
        v0,v1,v2=archived[k],narrow[k],broad[k]
        d=dict(T_C=k[0],phase=k[1],edge_us=k[2],C170_fraction=k[3],reference_sign=k[4],
               E918_id=v0["id"],E920_narrow=v1["id"],E920_broad=v2["id"])
        for side in ("lower","upper"):
            col=side+"_guard_mV"
            a,b=float(v1[col]),float(v2[col])
            d.update({side+"_E918_500_mV":float(v0[col]),side+"_500_mV":a,side+"_1000_mV":b,
                   side+"_change_mV":b-a,side+"_deficit_mV":max(0.,-b)})
        pairs.append(d)
    emit("paired",pairs)
    # Reuse the already computed nominal case in the tighter tolerance set.
    exact=[]
    for row in tested:
        if row["mode"]=="trimmed-C170" or (row["mode"]=="settling" and row["Cff_pF"]==330.):
            merged=row.copy()
            merged["mode"]="settling"
            exact.append(merged)
    by_stage=[]
    for ppm in (500.,1000.):
        allrows=keyed([r for r in exact if r["drift_ppm"]==ppm],330.)
        require(len(allrows)==108 and all(r["rail_screen"] for r in allrows.values()),"fitted ±2% grid")
        for k,r in sorted(allrows.items()):
            by_stage.append(dict(case=r["id"],ppm=ppm,C170_pF=r["Cff_pF"],T_C=k[0],
                 edge_us=k[2],phase=k[1],sign=k[-1],low_mV=r["lower_guard_mV"],
                 high_mV=r["upper_guard_mV"],U202_mV=r["U202_hold_mV"]))
        print(ppm,"ppm ±2% combined",len(allrows),"low high mV",
             *(min(r[k+"_guard_mV"] for r in allrows.values()) for k in ("lower","upper")))
    emit("combined",by_stage)
    for ppm,group in ((500,narrow),(1000,broad)):
        print(ppm,"ppm paired",len(group),"misses",sum(not r["rail_screen"] for r in group.values()),
              "low high mV",*(min(r[k+"_guard_mV"] for r in group.values()) for k in ("lower","upper")))
