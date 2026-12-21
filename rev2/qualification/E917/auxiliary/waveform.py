"""Dynamic U151/R158/C206 challenge. Conditional load model, all releases held."""
from itertools import product
from math import exp, expm1, pi, sin, sqrt, log
from report import rows, require
from storage import integration

CASES = (304.64, 544., 680., 816., 1432.08)
FITTED = CASES[1:4]


def sensitivity(emit):
    data=[]
    for c,res in product(FITTED,(.33,4.7,334.7)):
        tau_s = c*1e-6*res/(1+res/997.5)
        inc = 1000*tau_s/res*(-expm1(-.001/tau_s))
        data.append(dict(C206_uF=c,Rseries_ohm=res,dV_mV=1,dT_us=1000,
                         delta_mA=inc,floor_mV=.5/inc))
    # The archived example puts the bleed on the reservoir side. Preserve
    # that algebra as a sensitivity. The actual new tap precedes R171.
    require([round(x["delta_mA"],3) for x in data if x["Rseries_ohm"]==.33]
            ==[.542,.672,.796],"1mV reproducer")
    emit("sensitivity",data)
    margins=[]
    for rb, leak in product((967.,990.,997.5,1000.),(439.4,500.,867.8)):
        bleed=3460/rb
        room=1000*(5-bleed-1)-leak
        margins.append(dict(total_min_R168=rb,bleed_mA=bleed,leak_uA=leak,
                            charge_mA=.5,measurement_mA=.5,spare_uA=room,
                            bleed_and_total_ok=(bleed<=3.496 and room>=0)))
    require(abs(margins[3]["spare_uA"]-65.650505)<.001 and abs(margins[4]["spare_uA"]-5.050505)<.001
            and abs(margins[6]["spare_uA"]-91.928321)<.001,"990 and 997.5")
    emit("budget",margins)


def routes():
    ports=["C201.1","C204.1","C801.1","U153.1"]
    out={}
    for r in rows("U151-routes.csv"):
        if r["stack"]=="E912":
            d=out.setdefault((int(r["T_C"]),r["source"]),[[0]*4 for _ in range(4)])
            i,j=ports.index(r["from_port"]),ports.index(r["to_port"])
            require(not d[i][j],"duplicate path")
            d[i][j]=complex(float(r["mOhm"])*.001,float(r["nH"])*1e-9)
    require(len(out)==9 and all(x for d in out.values() for row in d for x in row),"four-port input")
    return out


def solve(m):
    # Elimination on a passive 4 x 4 complex impedance matrix with
    # diagonal series losses. Last entry in each row is the drive.
    k=len(m)
    for p in range(k):
        a=m[p]
        require(abs(a[p])>1e-10,"singular route matrix")
        for j in range(p+1,k):
            b=m[j]
            t=b[p]/a[p]
            for c in range(p+1,k+1):
                b[c]-=a[c]*t
    u=[0]*k
    for p in range(k-1,-1,-1):
        u[p]=(m[p][k]-sum(m[p][i]*u[i] for i in range(p+1,k)))/m[p][p]
    return u


def harmonic(pol,f,es,eb,remote,mode,k):
    # Z from source to remote ports, loaded by three ceramic banks and
    # the fourth branch. Solve for actual R158 current, not a fixed rail.
    w=2*pi*k*f
    r1, r2 = {"issued":(.33,0.),"fast":(4.418,0.),"metered":(4.418,319.11)}[mode]
    z=[eb+1/(1j*w*q*1e-6) for q in remote]
    z.append(r1+1/(1/990+1/(r2+1/(1j*w*816e-6))))
    zlocal=es+1/(1j*w*25e-6)
    m=[[u.real+1j*w*u.imag+(z[i] if i==j else 0) for j,u in enumerate(line)]+[1]
       for i,line in enumerate(pol)]
    b=solve(m)
    alpha=1/(1/zlocal+sum(b))
    return alpha,alpha*b[-1],alpha*b[-1]*z[-1]


def ripple(emit):
    # Peak derivative of the triangular ripple is set by the actual
    # conversion ratio and Lmin. Sum magnitudes for a phase-independent
    # bound within the retained frequency span. No ESL/EMI credit.
    summary=[]
    for (temp,source),pol in routes().items():
        for mode in ("issued","fast","metered"):
            tests=[]
            for f,es,eb,banks in product((360000.,400000.,440000.),(.0001,.010),(.0001,.010),
                                       ([11,7,7],[17,6,2],[15,5,5],[45.864,15.6,15.6])):
                z=[harmonic(pol,f,es,eb,banks,mode,k) for k in range(1,21)]
                for vi,vo in product((4.55,5.10),(3.28,3.46)):
                    duty=vo/vi
                    weights=[vi*abs(sin(k*pi*duty))/((k*pi)**2*f*4.352e-6)
                             for k in range(1,21)]
                    current=sum(w*abs(q[1]) for w,q in zip(weights,z))
                    peak=sum(w*abs(q[2]) for w,q in zip(weights,z))
                    tests.append(dict(T_C=temp,origin=source,mode=mode,kHz=f/1e3,Vin_V=vi,Vref_V=vo,
                                      local_ESR_mohm=es*1000,bus_ESR_mohm=eb*1000,C201_group_uF=banks[0],
                                      C204_uF=banks[1],C801_uF=banks[2],R158_ripple_mA=1000*current,
                                      U153_peak_mV=peak*1000))
            summary.append(max(tests,key=lambda r:r["R158_ripple_mA"]))
    emit("harmonics",summary)
    peaks={m:max(r["R158_ripple_mA"] for r in summary if r["mode"]==m)
           for m in ("issued","fast","metered")}
    require(peaks["issued"]>.5 and peaks["fast"]<peaks["issued"] and
            peaks["metered"]<peaks["fast"],"dynamic screening controls")
    print("Four-port 20 harmonic peak mA",peaks)
    return peaks


def startup_spice():
    # Crude PMOS transfer models only. Sweep both sides of typical Vth,
    # realistic Rds and high C. Current zero represents reverse block,
    # with the first pass ramp driven by the hypothesized CT envelope.
    cases=[(544, .50, 4.418, 16883.25, 0., 0.1, .1),
           (680, .70, 4.70, 23820., 0., .1, .3),
           (816, .90, 4.982, 31411.25, 0., .4, 12.2),
           (816, .90, 4.982, 31411.25, 2.9, .4, 12.2),
           (816, .90, 4.982, 31411.25, 0., .4, 62.2),
           (1432.08, .90, 4.982, 31411.25, 0., .4, 12.2)]
    items=["E917 U153 idealized CT + Q155 reset bypass. Vth and channel sensitivity.",
           ".options method=gear reltol=1e-6 abstol=1e-12",
           "Vrail rail 0 3.46"]
    names=[]
    for i,(c,th,r,s,pre,vol,delay) in enumerate(cases):
        start=delay*.001
        stop=start+s*3.46e-6
        sense,td=(3.02395,.012) if i in (0,3) else (3.196,.028)
        # Suppress any forced negative current from a low-voltage ideal
        # ramp into a prebiased switch output. Actual RCB remains a gate.
        items.extend([f"Vcmd{i} cmd{i} 0 PWL(0 0 {start} 0 {stop} 3.46)",
            f"Vraw{i} raw{i} 0 {vol}",
            f"R172x{i} rail gate{i} 100k",
            f".model latch{i} sw (RON=10 ROFF=1e10 VT=-1 VH=.001)",
            f"Btimer{i} 0 t{i} I=u(v(tap{i})-{sense})/{td}-(1-u(v(tap{i})-{sense}))*v(t{i})*20000",
            f"Ctimer{i} t{i} 0 1 IC=0",
            f"S155x{i} gate{i} raw{i} 0 t{i} latch{i}",
            f"Cgs{i} gate{i} tap{i} 2n",
            f"Cgd{i} gate{i} cell{i} .4n",
            f"Bct{i} 0 out{i} I=max(0,(v(cmd{i})-v(out{i}))/.050)",
            f"R158x{i} out{i} m{i} {r}",
            f"Vmeas{i} m{i} tap{i} 0",
            f"R168x{i} tap{i} 0 990",
            f"M155x{i} cell{i} gate{i} tap{i} tap{i} p{i} W=1u L=1u",
            f".model p{i} PMOS (LEVEL=1 VTO=-{th} KP=7 RD=.025 RS=.025 IS=1e-13)",
            f"R171x{i} tap{i} cell{i} 330",
            f"Resr{i} cell{i} core{i} .018",
            f"C206x{i} core{i} 0 {c}u IC={pre}",
            f"Bcell{i} cell{i} 0 I=(0.0004284+.0000606*exp(-time/.10))*min(1,max(0,v(cell{i})/.05))",
            f".meas tran trip{i} WHEN v(tap{i})={sense} RISE=1",
            f".meas tran quiet{i} WHEN v(gate{i})=3.20 RISE=1",
            f".meas tran peak{i} MAX i(Vmeas{i}) FROM=10u TO=179.99m",
            f".meas tran tail{i} MAX i(Vmeas{i}) FROM=158m TO=179.99m",
            f".meas tran vcell{i} FIND v(cell{i}) AT=158m",
            f".meas tran end{i} FIND v(cell{i}) AT=700m",
            f".meas tran after{i} MAX i(Vmeas{i}) FROM=191m TO=700m"])
        names += [t+str(i) for t in ("trip","quiet","peak","tail","vcell","end","after")]
    return "\n".join(items+[".tran 10u 700m 0 10u uic",".end",""]),names,cases


def spice_case(spice,write):
    deck,names,cases=startup_spice()
    values=integration("precharge",deck,names,spice,write)
    if values is None:
        return
    for i,(c,th,r,s,pre,vol,delay) in enumerate(cases):
        vals={key:values[key+str(i)] for key in ("trip","quiet","peak","tail","vcell","end","after")}
        print("Precharge",i,vals)
        if 544<=c<=816 and delay<=12.2:
            require(vals["quiet"]<.158 and vals["tail"]+.00050<.005 and vals["after"]+.00050<.005
                    and vals["end"]>=3.20,"nominal CT and gate challenge")
        if delay>50:
            require(vals["tail"]+.00050>.005, "late CT negative control")

def step(pol, corner, static, slew, dt_us=.04, bypass=False):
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
    lim=.12 if bypass else rc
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
    v0=ref-rr*i0
    tap=(v0-rs*leak)/(1+rs/bled)
    cv=tap-leak*branch

    def rates(il,line,a,b,store,load,measure=False):
        source=a+esr*(il-line)
        bus=(b+esr*(line-load+h*store))/(1+esr*g)
        node=gain*(bus/rs+store/branch)
        ic=(node-store)/branch-leak
        ir=(bus-node)/rs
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
                mode="stuck bypass" if bypass else "metered",C206_uF=cap,IL_peak_A=peak_i,
                max_source_V=high,min_source_V=bottom,min_rail_V=low,max_rail_V=top,
                max_charge_mA=high_native*1e3,min_charge_mA=low_native*1e3,R158_mA=maxbranch*1e3),trace


def dynamic(emit,peaks):
    out=[]
    paths=routes()
    for temp,(freq,cs,cb,coil,vin,r158,r171,bled,cap,esr) in [
        (-40,(40,25,25,4.352,5.1,4.418,319.11,990.,544.,.0001)),
        (25,(30,46.3,49.4,6.8,4.9,4.70,330.,997.5,680.,.005)),
        (125,(20,25,25,8.16,4.55,4.982,340.89,990.,816.,.01)),
        (125,(10,25,25,8.16,4.55,4.982,340.89,990.,1432.08,.01))]:
        pol=paths[temp,"L151.2"]
        for ref,loads,slew in product((3.293299,3.406892),((.470,.650),(.020,.650)),(.1,5.)):
            args=(pol,(ref,freq,cs,cb,coil,vin,r158,r171,bled,cap,esr),loads,slew)
            record,trace=step(*args)
            if temp==125 and freq==20 and loads[0]==.470 and ref<3.30 and slew==.1:
                emit("write-trace",trace)
            if slew==.1 and ref<3.30:
                check,_=step(*args,dt_us=.01)
                error=max(abs(record[k]-check[k]) for k in ("min_rail_V","max_source_V"))
                require(error<.0005,("time convergence",error))
                record["refine_uV"]=error*1e6
            else:
                record["refine_uV"]=""
            record["T_path_C"]=temp
            record["rail_scope"]="SD" if loads[0]==.47 else "whole branch"
            record["charge_spare_mA"]=.5-record["max_charge_mA"]-peaks["metered"]-.05
            record["branch_spare_mA"]=5-record["R158_mA"]-peaks["metered"]-.5
            record["average_bus_spare_V"]=record["min_rail_V"]-3.11605
            record["average_source_spare_V"]=3.46-record["max_source_V"]
            out.append(record)
        fault,_=step(pol,(3.35,freq,cs,cb,coil,vin,r158,r171,bled,cap,esr),(.470,.650),.1,bypass=True)
        fault.update(refine_uV="",T_path_C=temp,rail_scope="SD",charge_spare_mA=.45-fault["max_charge_mA"]-peaks["fast"],
                     branch_spare_mA=4.5-fault["R158_mA"]-peaks["fast"],average_bus_spare_V=fault["min_rail_V"]-3.11605,
                     average_source_spare_V=3.46-fault["max_source_V"])
        out.append(fault)
    emit("load",out)
    scoped=[r for r in out if r["mode"]=="metered" and r["C206_uF"] in FITTED and r["rail_scope"]=="SD"]
    bad=[r for r in out if r["mode"]=="stuck bypass"]
    require(min(r["max_charge_mA"] for r in bad)>.5 and len(scoped)==12,"bypass hazard")
    for name,subset in (("card",scoped),("stress + failures",out)):
        print(name,"minimum reserves", {k:min(r[k] for r in subset) for k in (
              "charge_spare_mA","branch_spare_mA","average_bus_spare_V","average_source_spare_V")})
    return max(r["max_charge_mA"] for r in scoped),max(r["R158_mA"] for r in scoped)


def old_timing(emit, peaks):
    # Observation 158 to 178 ms leaves 2 ms measurement budget before
    # the 180 ms earliest release. Bound turn-on without assuming that
    # a P-channel enhancement FET conducts at small source voltages.
    historical=[r for r in rows("U153-settle.csv") if r["in_profile"]=="True"]
    require(max(float(r["rail_delay_ms"])+float(r["start_delay_ms"])
                for r in historical)==12.2,"prior timing")
    require(max(float(r["us_per_V"]) for r in historical)==31411.25,"rise rate")
    out=[]
    for c,(v,rate,delay) in product(CASES,((3.20,16883.25,12.2),(3.46,16883.25,12.2),
                                            (3.20,31411.25,12.2),(3.46,31411.25,12.2),
                                            (3.46,31411.25,62.2))):
        # Use 10 us left endpoints, no credit before 2.30 V on the
        # tap. Once conducting, r_total is at most 5.732 ohm with
        # local paths. Conservative floor on rise in capacitor volts
        # per update from the exact RC solution under each held value.
        # Account separately for the change in leakage over one tau.
        dt=.000010
        tau=5.732*c*1e-6
        factor=-expm1(-dt/tau)
        tap_gain=990/(990+5.332)
        lag=0.
        switch_end=.001*delay+v*rate*1e-6
        target=v*tap_gain-.00050*5.732
        for n in range(round(.158/dt)):
            u=min(v,max(0,(dt*n-.001*delay)*1e6/rate))
            available=u*tap_gain-.00050*5.732
            lag+=max(0.,available-max(lag,2.30))*factor
        # The low tap gain is the slow charging trajectory. Also bound
        # the deficit using the fastest possible drive after a worst
        # threshold wait. Use that upper ramp slope for all trajectories.
        ramp=min(switch_end-.001*delay, .158-.001*delay)
        head=.158-switch_end
        upper_slope=1e6/rate
        # Before the full-conduction state is available the lower
        # trajectory must reach 2.30 V. A larger fixed gain reaches
        # that point no later. Bound leakage slope by 61 uA / 0.1 s.
        if head>=0:
            # Until the latest 2.30 V crossing, use the starting
            # uncharged condition. Recover the initial upper-bound
            # tracking error and propagate it to the start of dwell.
            begin=.001*delay
            floor=0.
            while floor<2.30 and begin < .158:
                u=min(v,max(0,(begin-.001*delay)*upper_slope))
                floor+=max(0.,u*tap_gain-.00050*5.732-2.30)*factor
                begin+=dt
            ramp=max(0.,switch_end-begin)
            diff=max(0.,min(v,(begin-.001*delay)*upper_slope)-2.30)
            delta=diff*exp(-ramp/tau)+tau*upper_slope*(-expm1(-ramp/tau))
            delta*=exp(-max(0.,.158-max(begin,switch_end))/tau)
        else:
            delta=v-lag
        # delta is voltage lag relative to that path's own DC end
        # voltage. 4.39 is below the minimum tap Thevenin resistance.
        current=max(target-lag,delta)*1000/4.39+tau*.61
        total=current+peaks["fast"]
        branch=3460/990+.5+total+.5
        charged=total+.050
        out.append(dict(C206_uF=c,mean_rail_V=v,delay_ms=delay,rate_us_per_V=rate,
            full_ramp_ms=switch_end*1e3,lower_core158_V=lag,tail_mA=current,
            plus_ripple_mA=total,branch_with_uncertainty_mA=branch,charge_with_uncertainty_mA=charged,
            earliest_release_ms=180,settled_from_ms=158,continuous_dwell_ms=20,alignment_ms=2,
            profile=(c in FITTED and delay<=12.2),limits_met=(branch<=5 and charged<=.5)))
    emit("legacy-bypass",out)
    fitted=[r for r in out if r["profile"]]
    require(all(r["limits_met"] for r in fitted) and
            any(not r["limits_met"] for r in out if r["delay_ms"]>12.2),"timing challenge")
    print("Rejected U202 shared reset conditional maxima mA",
          max(r["branch_with_uncertainty_mA"] for r in fitted),
          max(r["charge_with_uncertainty_mA"] for r in fitted))


def timed_rail(c,vs,rb,rs,rp,leak0,leak1,t_leak,reset_s,retained=0.,fault="",gap_mA=None):
    # Signed branch current with a decaying leakage component.
    # R168 is upstream of Q155 and R171. Continuous exact transfer
    # between power changes using an exponential leakage law.
    # Model starts on the released, settled rail and then applies the
    # boot, first write, mount retry, failed sync, and retry stimuli.
    g=rb/(rs+rb)
    r=rs*g+rp+.018
    tau=c*1e-6*r
    a=leak1*1e-6
    b=(leak0-leak1)*1e-6
    require(abs(tau-t_leak)>1e-8,"degenerate time constants")
    limited_volts=vs*g-(a+b*exp(-reset_s/t_leak))*(rs*g+.30)
    # The positive residual at release is limited by the prior dwell.
    # Re-entry with an empty or partially charged C206 must fail if
    # the bypass did not perform a fresh precharge.
    x=retained if fault else limited_volts-.0002
    if gap_mA is not None:
        x=vs*g-r*(a+b*exp(-reset_s/t_leak)+gap_mA*1e-3)
    events=[("release",0.,.0),("worker",.200,-.015),("enable",.839,-.032),
            ("mount",.864,-.041),("write",.879,-.060),("remount",1.10,-.025),
            ("retry",1.12,-.060),("sync-fault",1.872,-.020),("sync",2.087,-.060),
            ("retry-release",3.448,-.015),("idle",4.0,0.),("long-write",15.,-.060),
            ("reconnect",30.,0.),("continued",300.,0.)]
    out=[]
    for j,((phase,t,offset),(_,end,_)) in enumerate(zip(events,events[1:])):
        rail=vs+offset
        steady=g*rail-a*r
        mode=-r*b*exp(-(t+reset_s)/t_leak)/(1-tau/t_leak)
        base=x-steady-mode
        def at(s):
            core=steady+base*exp(-s/tau)+mode*exp(-s/t_leak)
            leak=a+b*exp(-(t+reset_s+s)/t_leak)
            ic=(g*rail-core)/r
            node=g*rail-rs*g*ic
            current=(rail-node)/rs
            residual=ic-leak
            require(abs(current-node/rb-leak-residual)<1e-12,"branch KCL")
            return dict(phase=phase,sd_event=phase in ("mount","write","retry","sync","long-write"),
                        time_s=reset_s+t+s,rail_V=rail,R158_node_V=node,core_V=core,
                        leak_uA=leak*1e6,R168_mA=1e3*node/rb,charge_mA=1e3*residual,
                        R158_mA=1e3*current)
        test=[0.,end-t]
        # For a sum of two exponentials every extremum is at an
        # endpoint or a single stationary point. Include both poles
        # for branch and for signed incremental charge.
        if base*mode<0:
            for power in (1,2):
                point=log((-base/mode)*(t_leak/tau)**power)/(1/tau-1/t_leak)
                if 0<point<end-t:
                    test.append(point)
        out.extend(at(s) for s in sorted(test))
        x=out[-1]["core_V"]
    return out


def journey(emit,peaks,delta,timer):
    summary=[]
    # Charge uncertainties 50 uA and 500 uA total include metrology.
    # Add dynamic edges to the slower trajectory without cancellation.
    for c,rb,g,leak in product(FITTED,(990.,997.5),(180,420),((489.,428.4,.10),(489.,13.,10.))):
        rows=[]
        for vs,rs,rp,gap in product((3.20,3.35,3.46),(4.418+.03,4.982+.35),(319.11,340.89),(None,timer)):
            records=timed_rail(c,vs,rb,rs,rp,*leak,g*.001,gap_mA=gap)
            rows.extend(records)
            if gap is not None and c==816 and rb==990 and g==180 and vs==3.35 and rs>5 and rp<330 and leak[1]==428.4:
                emit("retry-trace",records)
        ripple=peaks["metered"]
        charging=max(r["charge_mA"] for r in rows)
        branch=max(r["R158_mA"] for r in rows)
        # Add worst SD release increment even on top of a 60 mV DC
        # return. Include an extra parallel leakage envelope of 11 uA.
        charge_max=charging+.011+.05+ripple+delta
        branch_max=branch+.011+.5+ripple+delta+delta*.35
        summary.append(dict(C206_uF=c,R168_min_ohm=rb,release_ms=g,I0_uA=leak[0],
            Iend_uA=leak[1],leak_tau_s=leak[2],maximum_mA=charging,
            minimum_mA=min(r["charge_mA"] for r in rows),peak_R158_mA=branch,
            lowest_C206_V=min(r["core_V"] for r in rows),charge_with_error_mA=charge_max,
            branch_with_error_mA=branch_max,charge_margin_mA=.5-charge_max,
            branch_margin_mA=5-branch_max,all_points_ok=charge_max<=.5 and branch_max<=5))
    require(all(r["all_points_ok"] for r in summary),"dwell to retry")
    emit("retry",summary)
    controls=[]
    for c,v in product(FITTED,(0.,2.9,3.1)):
        r=timed_rail(c,3.35,990.,4.448,319.11,489.,428.4,.10,.180,v,"interrupted")
        early=max(i["charge_mA"] for i in r)
        in_sd=max(i["charge_mA"] for i in r if i["sd_event"])
        controls.append(dict(C206_uF=c,initial_V=v,peak_at_release_mA=early,
                             peak_SD_mA=in_sd,raw_release_ok=early<=.5,raw_SD_ok=in_sd<=.5))
    require(max(r["peak_at_release_mA"] for r in controls)>5,
            "partial precharge control")
    emit("interrupted",controls)
    print("Continuous and retry screening",
          sum(not r["all_points_ok"] for r in summary),"misses",
          min(r["charge_margin_mA"] for r in summary),
          min(r["branch_margin_mA"] for r in summary))


def cases(emit,spice,write):
    sensitivity(emit)
    peaks=ripple(emit)
    old_timing(emit,peaks)
    from supervisor import sequence
    timer,_=sequence(emit,peaks)
    delta,_=dynamic(emit,peaks)
    journey(emit,peaks,delta,timer)
    spice_case(spice,write)
    from transition import study, post
    study(spice,write)
    post(spice,write)
