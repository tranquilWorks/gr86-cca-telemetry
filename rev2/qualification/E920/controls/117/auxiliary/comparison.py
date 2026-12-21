"""Exact E917 midpoint equations and topology-only control, separate from the cycle model."""
from math import pi
from limits import LINK_MAX
from itertools import product
import csv
from report import PRE,require
from experiment import ROUTES,divider


def step(pol, corner, static, slew, dt_us=.04, meter=True):
    """Coupled average buck, R153 common path and C206 transfer.

    Units V, A, ohm, uH, uF and us. A second-order output-voltage
    servo is clipped to available inductor slopes. No knowledge of
    the IC's proprietary loop gains or proprietary power limits.
    """
    ref,f_khz,cs,cb,coil,vin,rs,rc,bled,cap,esr=corner
    load0,load1=static
    damping=.72
    omega=2*pi*f_khz*.001
    z=pol[-1][-1]
    rr,ll=z.real,z.imag*1e6
    lim=rc
    rs+=.05
    branch=lim+.018
    # Current seen by the bus: G*Vbus - H*V206. The R168 bleeder is
    # ahead of Q155. Derive the gain once. Loading is solved with bus ESR.
    gain=1/(1/rs+1/bled+1/branch)
    g=(1-gain/rs)/rs
    h=gain/(branch*rs)
    leak=.0004284
    # Initialize all currents at the settled DC operating point.
    i0=(load0+ref/(bled+rs)+leak*bled/(bled+rs))/(1+rr/(bled+rs))
    if not meter:i0=load0
    v0=ref-rr*i0
    tap=(v0-rs*leak)/(1+rs/bled)
    cv=tap-leak*branch

    def rates(il,line,a,b,store,load,measure=False):
        source=a+esr*(il-line)
        bus=(b+esr*(line-load+h*store))/(1+esr*g)
        if not meter:bus=b+esr*(line-load)
        node=gain*(bus/rs+store/branch)
        ic=(node-store)/branch-leak
        ir=(bus-node)/rs
        if not meter:ir=ic=0.
        if measure:
            return source,bus,node,ic,ir
        drive=omega**2*cs*(ref-source)-2*damping*omega*(il-line)
        return (min((vin-source)/coil,max(-source/coil,drive)),
                (source-bus-line*rr)/ll,(il-line)/cs,
                (line-load-ir)/cb,ic/cap)
    state=(i0,i0,ref,v0,cv)
    require(max(map(abs,rates(*state,load0)))<1e-9,"initial state")
    high=bottom=ref
    low=top=v0
    high_native=low_native=0.
    maxbranch=0.
    peak_i=0.
    trace=[]
    for j in range(round(240/dt_us)):
        t=j*dt_us
        def command(z):
            # Two full attempts with two releases. Test both recovery
            # and a second attempt before the capacitor has equilibrated.
            scale=max(0.,min(1.,(z%120-10)/slew,(85-z%120)/slew))
            return load0+scale*(load1-load0)
        load=command(t)
        src,bus,nt,current,drain=rates(*state,load,True)
        high=max(high,src);bottom=min(bottom,src)
        low=min(low,bus);top=max(top,bus)
        high_native=max(high_native,current);low_native=min(low_native,current)
        maxbranch=max(maxbranch,drain)
        peak_i=max(peak_i,state[0])
        if j%round(2/dt_us)==0:
            trace.append(dict(us=t,load_A=load,sd_or_retry=load>load0,
                              IL_A=state[0],source_V=src,rail_V=bus,tap_V=nt,C206_core_V=state[-1],
                              R158_mA=drain*1e3,charge_mA=current*1e3,leak_mA=leak*1e3))
        k=rates(*state,load)
        m=tuple(a+.5*dt_us*b for a,b in zip(state,k))
        k=rates(*m,command(t+dt_us*.5))
        state=tuple(a+dt_us*b for a,b in zip(state,k))
    return dict(Vref_V=ref,model_kHz=f_khz,local_uF=cs,load_uF=cb,L151_uH=coil,Vin_V=vin,
                series_ohm=rr,nH=ll*1e3,edge_us=slew,base_A=load0,write_A=load1,
                mode="metered" if meter else "disconnected",C206_uF=cap,IL_peak_A=peak_i,
                max_source_V=high,min_source_V=bottom,min_rail_V=low,max_rail_V=top,
                max_charge_mA=high_native*1e3,min_charge_mA=low_native*1e3,R158_mA=maxbranch*1e3),trace


def replay(emit):
    data=[]
    def params(t):
        r,l=ROUTES[t,"L151.2"]
        return [[complex(r[5][5],l[5][5]*1e-6)]],{
            -40:(4.418,319.11,990.,544.,.0001),
            25:(4.70,330.,997.5,680.,.005),
            125:(4.982,340.89,990.,816.,.01)}[t]
    with (PRE/"load-HOLD.csv").open() as f:
        prior=list(csv.DictReader(f))
    for row in prior:
        if row["mode"]!="metered" or float(row["C206_uF"]) not in (544,680,816):
            continue
        t=int(row["T_path_C"])
        path,params_t=params(t)
        corner=tuple(float(row[k]) for k in
                ("Vref_V","model_kHz","local_uF","load_uF","L151_uH","Vin_V"))+params_t
        args=(path,corner,(float(row["base_A"]),float(row["write_A"])),float(row["edge_us"]))
        a,b=[step(*args,meter=meter)[0] for meter in (True,False)]
        keys=("min_rail_V","max_rail_V","max_source_V")
        require(all(abs(float(row[k])-a[k])<1.e-7 for k in keys),"frozen E917 mismatch")
        delta=max(abs(a[k]-b[k]) for k in keys)
        data.append(dict(T_C=t,Vref_V=corner[0],step_mA=(.65-a["base_A"])*1e3,
                         edge_us=a["edge_us"],max_change_mV=delta*1e3,
                         **{n+k:values[k] for n,values in (("E917_",a),("cut_",b)) for k in keys}))
    require(len(data)==24 and .6203<max(r["max_change_mV"] for r in data)<.6204,"topology contrast")
    require(max(r["E917_max_source_V"] for r in data)>3.47588,"adverse release")
    emit("disconnect",data)
    print("DC tracking miss mV",3350.*4.7/1004.7-2,
          "max change over 24 metered scenarios mV",max(r["max_change_mV"] for r in data))
    trial=[]
    for (local,bus,trim),sign,f,edge in product(((25,25,False),(40,25,False),(40,30,True),(40,38,True)),
                                                 (-1,1),(10.,20.),(.1,5.)):
        path,p=params(125)
        if trim:
            path=[[path[0][0]+LINK_MAX-.054]]
        ref=divider(sign) if trim else (3.293299 if sign<0 else 3.406892)
        rec,_=step(path,(ref,f,local,bus,8.16,4.55)+p,(.020,.650),edge,meter=False)
        trial.append(dict(trim=trim,local_uF=local,remote_uF=bus,edge_us=edge,f_kHz=f,
             reference_V=ref,peak_V=rec["max_source_V"],source_high_mV=1000*(3.46-rec["max_source_V"]),
             source_low_mV=1000*(rec["min_source_V"]-3.25),reset_margin_mV=1000*(rec["min_rail_V"]-3.11605)))
    require(max(d["peak_V"] for d in trial if d["local_uF"]==40 and d["f_kHz"]==20)<3.46 and
            max(d["peak_V"] for d in trial if d["trim"] and d["f_kHz"]==10)>3.46,"slow-loop control")
    emit("averaged",trial)
