"""E9.18 selected and defeated 3.3 V candidates. Time in microseconds."""
from itertools import product
from pathlib import Path
import csv
from math import pi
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


def divider(sign,ppm=2,trim=True,age=.0005):
    t=4700.*(1+sign*(.0001+ppm*125e-6+age))+.05*sign
    b=2000.*(1-sign*(.0001+5*125e-6+age))-.05*sign
    q=1.e6*(1-sign*.033)
    top=t
    if trim:b=b*q/(b+q)
    return (1+sign*.015)*(1+top/b)+sign*150e-9*top


def trial(label,*,old=False,temperature=125,source="L151.2",trace=False,level=1,
          cs=40.,cb=38.,card=12.,edge=.1,kind="full",phase=.25,dt=.01,
          gain=12.,zero=3.,pole=140.,ramp=.35,pulses=2,hold=75.,cff=None,extra=0.,alt=None,
          vref=None,vin=None,freq=None,L=None,esr=None,esl=None,mode="required"):
    """Synchronous load transfer. No reset, zeroing or cancellation between attempts."""
    r,l=ROUTES[temperature,source]
    if cff is None:cff=0. if old else 470.
    t={-40:0,25:1,125:2}[temperature]
    if vin is None:vin=(5.10,4.90,4.55)[t]
    if freq is None:freq=(440.,400.,360.)[t]
    if L is None:L=(4.352,6.8,8.16)[t]
    if esr is None:esr=(.001,.005,.010)[t]
    if esl is None:esl=(.00025,.0007,.002)[t]
    if vref is None:vref=divider(level,5 if old else 2,not old)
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
    # E917 C201 group excluding C167 has 28.4 uF, C204 10 uF,
    # C801 10 uF. Use E917 49.5 uF including .1 uF C169 in that comparison.
    # Nominal bleed and divider are inside the .230 A auxiliary budget.
    if kind=="sd":
        base=[.0005,.240,.226,.0035,0.,0.]
        delta=[0.,0.,0.,0.,.180,0.]
    else:
        base=[.0005,.010,.006,.0035,0.,0.]
        delta=[0.,.230,.220,0.,.180,0.]
        if kind=="simultaneous":delta[2]+=.005
        if kind=="transmit":delta[1]+=.120
        if kind=="application":delta[3]+=.180; delta[4]=0.
    if alt and kind!="application":base[4]+=.0036
    values=[label,int(old),int(trace),pulses,vref,vin,freq,L,dcr,esr,esl,ramp,gain,zero,pole,
            edge,phase,dt,hot,bank,.0004284,r158,r171,r168,u801,hold,cff,extra]
    for group in (caps,base,delta,*r,*l):
        values.extend(group)
    info=dict(id=label,mode=mode,old=int(old),profile=kind,T_path_C=temperature,source=source,
        ref_V=vref,vin_V=vin,f_kHz=freq,L_uH=L,local_uF=cs,remote_uF=cb,SD_uF=card,
        ESR_mOhm=esr*1e3,ESL_nH=esl*1e3,series_SD_ohm=u801,gain_A_V=gain,
        zero_kHz=zero,pole_kHz=pole,ramp_A_us=ramp,phase_fraction=phase,edge_us=edge,
        pulses=pulses,hold_us=hold,Cff_pF=cff,extra_on_ns=extra*1000,maxstep_ns=dt*1000,low_A=sum(base),high_A=sum(base)+sum(delta))
    return info," ".join(str(v) for v in values)


from report import require,rows


def corners():
    for old,cs,cb,label in ((True,25.,25.,"prior-limit"),(True,46.3,49.5,"prior-label"),
                   (False,25.,25.,"minimum"),(False,40.,30.,"asymmetric"),(False,40.,38.,"target"),(False,66.1,60.4,"nameplate")):
        for temp,k,e,level in product((-40,25,125),("sd","full"),(.1,5.),(-1,1)):
            yield label,dict(old=old,cs=cs,cb=cb,temperature=temp,level=level,kind=k,edge=e)
    for gain,(cs,cb),sign in product((3.,6.,8.,10.,12.,16.,20.),((25,25),(40,30),(66.1,60.4)),(-1,1)):
        yield "amplifier",dict(cs=cs,cb=cb,level=sign,gain=gain)
    for sign,k,e,s,phase in product((-1,1),("sd","full","simultaneous"),(.1,5.),("L151.2","C155.1","C157.1"),(.05,.50,.90)):
        yield "phase",dict(kind=k,edge=e,source=s,phase=phase,level=sign)
    for sign,k,e in product((-1,1),("sd","full","transmit","simultaneous"),(.1,5.)):
        yield "retry",dict(kind=k,level=sign,edge=e,pulses=6)
        yield "single-write",dict(kind=k,level=sign,edge=e,pulses=1,hold=1000.)
        yield "switch-22918",dict(kind=k,level=sign,edge=e,alt=False)
    for sign in (-1,1):
        for trim,ppm in ((True,5),(False,2),(False,5)):
            yield "change-trim",dict(level=sign,vref=divider(sign,ppm,trim))
        for cs,cb,cff in product((40.,),(38.,),(0.,220.,446.5,470.,493.5,680.,1000.,1500.)):
            yield "feedforward",dict(level=sign,cff=cff)
        for vin,ext in product((4.55,5.10,5.50),(0.,.25,1.)):
            yield "excursion",dict(level=sign,vin=vin,extra=ext)
        for ramp in (.08,.15,.25,.50,.65):
            yield "ramp",dict(level=sign,ramp=ramp)
        for polarity in ("sd","full"):
            for cs,cb,cc in ((14.15,11.14,5.),(40.,30.,.2),(40.,30.,34.476),(83.65,78.3,28.),
                              (103.116,94.224,34.476)):
                yield "C-sensitivity",dict(level=sign,kind=polarity,cs=cs,cb=cb,card=cc)
        for cs,cb,cc in ((25.,25.,12.),(40.,38.,12.)):
            for dt in (.01,.005,.0025):
                yield "convergence",dict(cs=cs,cb=cb,card=cc,level=sign,dt=dt)
        for cs,cb,cff in product((25.,40.,66.1,103.116),(25.,38.,60.4,94.224),(0.,470.)):
            yield "C-and-lead",dict(cs=cs,cb=cb,cff=cff,level=sign)
        for temp,phase,cff,edge in product((-40,25,125),(.05,.50,.9),(0.,446.5,470.,493.5),(.1,5.)):
            yield "settling",dict(kind="simultaneous",hold=1000.,pulses=1,level=sign,temperature=temp,
                              phase=phase,cff=cff,edge=edge)
        # Two mixed installed-bank bias cases. Preserve the distinct
        # KEMET C801 and small MLCC loss factors vs the 25V Yuden parts.
        for b22,b10,small in ((.95,.60,.75),(.85,.4,.6)):
            cs=(59.4*b22+.08*small)*.85*.90
            cb=(39.6*b22+9.5*b10+5.12*small)*.85*.90
            card=(19.8*b22+.08*small)*.85*.90
            for k in ("sd","full","simultaneous"):
                yield "mixed-bias",dict(level=sign,cs=cs,cb=cb,card=card,kind=k,pulses=1,hold=1000.)
        for age in (.0005,.001):
            for temp in (-40,25,125):
                yield "start-before-SD",dict(level=sign,kind="application",cs=40.,cb=38.,card=.1,
                    vref=divider(sign,age=age),temperature=temp)
        for old in (True,False):
            # All ceramic bank factors multiplied, stresses beyond the
            # inherited 25 uF floor are controls, never rated minima.
            local=(41.66 if old else 59.48)*.85*.7*.4
            remote=(44.30 if old else 54.22)*.85*.7*.4
            for k in ("sd","full"):
                yield "deep-loss",dict(level=sign,kind=k,cs=local,cb=remote,old=old,card=4.7)
        for freq,coil,v in product((360.,440.),(4.352,8.16),(4.55,5.10)):
            yield "independent",dict(level=sign,L=coil,freq=freq,vin=v)
        for age in (.0005,.001,.002,.005):
            for ff in (0.,470.):
                yield "life",dict(level=sign,kind="simultaneous",pulses=1,hold=1000.,cff=ff,vref=divider(sign,age=age))
        for ppm in (2,5):
            # R174 1.5 MOhm across upper leg and 1.0 MOhm across
            # lower. Reject the former on combined min and max response.
            a=4700.*(1+sign*(.0001+ppm*125e-6+.0005))+.05*sign
            rb=2000.*(1-sign*(.0001+5*125e-6+.0005))-.05*sign
            q=1.5e6*(1+sign*.033)
            rt=a*q/(a+q)
            early=(1+sign*.015)*(1+rt/rb)+sign*150e-9*rt
            yield "upper-shunt",dict(level=sign,vref=early,cff=0.)
        yield "selected-wave",dict(level=sign,trace=True,pulses=2)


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
        b[tap+"_low_mV"]=1000*(a[tap+"_lo"]-3.00)
        b[tap+"_high_mV"]=1000*(3.46-a[tap+"_hi"])
    b["U202_hold_mV"]=1000*(min(a["C201_lo"],a["C204_lo"])-.005-3.11605)
    b["upper_guard_mV"]=min(v for k,v in b.items() if not k.startswith("applied") and k.endswith("_high_mV"))-5
    b["lower_guard_mV"]=min(v for k,v in b.items() if not k.startswith("applied") and k.endswith("_low_mV"))-5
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
    for mode in ("minimum","target","phase","retry","single-write","switch-22918","prior-limit","settling","mixed-bias","start-before-SD"):
        for profile in ("sd","full","simultaneous","transmit","application"):
            cases=[r for r in tested if r["mode"]==mode and r["profile"]==profile and (mode!="settling" or r["Cff_pF"]>0)]
            if not cases:
                continue
            for tap in [*sinks,"J801.4"]:
                drop=loads["R153.1"]*1.393+.054+loads["U801.1" if tap=="J801.4" else tap]*1.393
                lo=3.11605 if tap=="U202.5" else 3.
                def low(r):
                    card=(r["series_SD_ohm"]*.184) if tap=="J801.4" else 0.
                    return r["source_lo"]-r["high_A"]*drop-card-.005
                floor=min(low(r) for r in cases)
                peak=max(max(r[k+"_hi"] for k in ("source","C201","C204","C801","J801")) for r in cases)+.005
                paths.append(dict(group=mode,step=profile,load=tap,total_path_mohm=drop*1e3,
                      min_screen_V=floor,max_screen_V=peak,low_mV=(floor-lo)*1e3,high_mV=(3.46-peak)*1e3))
    emit("path",paths)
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
                            **{f:min(r[f] for r in group) for f in fields},
                            clamps=sum(int(r["duty_clamps"]) for r in group)))
    emit("summary",summary)
    accepted=[r for r in tested if r["mode"] in ("target","phase") or
              (r["mode"]=="settling" and r["Cff_pF"]>0.)]
    require(len(accepted)==240 and all(r["rail_screen"] and r["FB_low_reserve_pct"]>0 and
            r["FB_high_reserve_pct"]>0 and r["RCB_threshold_margin_A"]>0 for r in accepted),
            "conditional SD or stepped supply miss")
    require(any(not r["rail_screen"] for r in tested if r["mode"]=="settling" and r["Cff_pF"]==0.),
            "absent feedforward control")
    print("Selected subset",len(accepted),"minimum guarded low and high mV",
          *(min(r[k] for r in accepted) for k in ("lower_guard_mV","upper_guard_mV")))
    require(any(r["upper_guard_mV"]<0 for r in tested if r["mode"]=="amplifier")
            and any(r["duty_clamps"] for r in tested if r["mode"]=="feedforward"),"unsupported gain")
    require(all(r["legacy_R158_A"]==r["legacy_charge_A"]==r["legacy_gap_V"]==0 for r in tested if not r["old"]),
            "residual branch")
    require(any(r["legacy_gap_V"]>.002 for r in tested if r["old"]),"missing legacy fault")
    print("Switched conditional data",len(tested),"cases, misses preserved",sum(not r["rail_screen"] for r in tested))


def dynamic(emit):
    data=[]
    params=[]
    for i,(mode,args) in enumerate(corners()):
        info,line=trial("W%04d"%i,mode=mode,**args)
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
