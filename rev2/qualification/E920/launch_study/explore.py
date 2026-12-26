"""Unfitted voltage tracking, rectification and discharge trade across the candidate loads."""
from itertools import product
from math import exp,expm1
from pathlib import Path
from types import FunctionType
import sys
from plant import (BASE,direct,dis,brief,root,discharge,demand,launch,timeline,basic)
from inlet import require


def branches():
    basic()
    for vf in (.7,.8,1.):
        edge=root(lambda c:direct(c,vf)-.48,.18,.8)
        for label,ff,series,q,r in [('minimum',edge,0.,1.,0.),('253',.2068,0.,1.,0.),
                   ('390n_1pct',.3822,0.,1.,0.),('pair',.392,0.,1.,0.),
                   ('2x220',.4136,0.,1.,0.)]+[
                   ('series' if not fraction else 'split',full*(fraction),full*(1.-fraction),fraction,r)
                   for full,fraction,r in product((.392,.47,.68),(0.,.25,.5,.75),(10.,100.,330.,680.,1500.,3300.))]:
            # A series element has action at the very first reference edge.
            # Demonstrate either one actual violation, or a sampled result.
            peak=max(demand(launch(ff,series,r,start=z),vf) for z in (0.,.01,.20,.35))
            low=min(discharge(0.,18.4,ff,series,r,start=t,drift=dx)[0]
                        for dx,t in product((-.0025,.0025),(0.,300.)))
            rem=discharge(0.,22.5,ff,series,r,C=172.802,port=0.)
            nominal=ff+series
            yield dict(kind=label,Vf=vf,min_cold_uF=edge,total_uF=nominal,
                       direct_uF=ff,series_uF=series,rx=r,
                       early_sliding_A=peak,FB_min=low,Vout_11ms=rem[1],
                       Vmem_11ms=max(rem[2],rem[3]),combined=peak<=.48 and low>-.25
                       and max(rem[1:4])<=.35)
        # Include the analytical lower/upper bounds for a single resistor.
        rlo,rhi,nom,ton,fb,tail=brief(edge)
        require(rlo>rhi or rlo/.92*1.08+.9>rhi,'direct case improved')


def fixed():
    for vf in (.7,.8,1.):
        edge=root(lambda c:direct(c,vf)-.48,.18,.8)
        for cf in (edge,.3822,.392,.408,.4136,.4664):
            rlo,rhi,nom,ton,fb,tail=brief(cf)
            yield dict(Vf=vf,ff_uF=cf,aperture_min_uF=edge,
                discharge_min_R=rlo,residual_max_R=rhi,
                minimum_nom_R=nom,required_strong_us=ton,
                FB_at_18R4=fb,residual_22R5=tail,
                reset_earliest_spare_us=12000.-750.-ton)


def stage():
    sys.path.extend([str(BASE/'auxiliary'),str(BASE/'oil_study')])
    import square
    # Re-use the separate interval proof with a strictly wider network.
    # 1k ±2Ω, 14.1±.36Ω, .15Ω contact/copper. IR and source leakage
    # are pessimistically opposed once in voltage and once in slope.
    g=square.stage.__globals__.copy()
    g.update(H0=5343.,H1=5355.5,B0=1011.6,B1=1016.7,BIAS=.65e-6)
    g['feedback']=FunctionType(square.feedback.__code__,g)
    bound=FunctionType(square.stage.__code__,g)
    for tag,minimum,maximum in (('253',.2068,.2332),('390',.3822,.3978),
                  ('pair',.392,.408),('3pct',.388,.412),('440',.4136,.4664)):
        n=int((maximum-minimum)/.000825)+1
        for voltage,pre,ell,early in product((.70,.80,1.),(.0,.090,.35),(.70,1.2),(False,True)):
            cases=[bound(pre,172.802,400.,1.2,minimum+i*.000825,ell,voltage,early)
                     for i in range(n)]
            a=max(cases,key=lambda x:x['upper_A'])
            yield dict(candidate=tag,C_uF=172.802,FFmin=minimum,FFmax=maximum,bins=n,
                   begin_FB=pre,L_uH=ell,diode_V=voltage,extra85=early,**a)


def ready():
    # Preserve the ≤10ms rail and ≤930ms from F1 independently. Use
    # conditioned divider endpoints, no faster-start credit from R1404.2.
    for label,b,ir,rs,off in (('base',1015.25,40.,4.30,10.),
                       ('hot',1015.46,40.,4.30,100.),('hot250',1015.65,20.,4.30,250.),
                       ('wide',1016.70,40.,4.30,100.),('shortIR',1015.46,5.,4.30,100.)):
        h=1./(1./5343.86448+1.e-6/ir)
        bias=-.15e-6-off*1e-6*rs/b
        for ff,T,delay in product((.2332,.3822,.392,.3978,.408,.412,.4664),
                                   (400.,850.,1200.,1600.),(70.,150.,300.)):
            fn=launch(ff,H=h,B=b,V=.792,bias=bias,T=T)
            t=root(lambda t:fn(t)[0]-4.90,0.,1e6)+delay
            first=root(lambda t:fn(t)[0]-4.10,0.,1e6)+delay
            f1=919.646141+t*.001
            yield dict(tag=label,ff_uF=ff,slope_us=T,enable_us=delay,
                        B_Ohm=b,Ioff_uA=off,IR_Mohm=ir,final=fn(1.e6)[0],
                        early_UVLO_us=first,ready_4V90_us=t,spare_10ms_us=10000.-t,
                        from_F1_ms=f1,spare_F1_ms=930.-f1)


def bleed():
    for rs,rd,c,ff,start,port,delay,lag,leak in product((4.,4.3),(14.4,18.2),
          (49.528,133.2,172.802),(.392,.408),(0.,30.,300.,500.,750.),(0.,.085),
          (11000.,12000.),(0.,100.),(0.,.0001)):
        a=timeline(rs,rd,c,ff,[(start,False),(delay,True)],lag=lag,port=port,leak=leak)
        yield dict(Rs=rs,Rd=rd,C=c,Cff=ff,off_us=start,hold_us=delay,port_A=port,
                   lag_us=lag,backfeed_A=leak,**a)


def interrupted():
    # X collapse removes drive. Challenge both no shunt and loss of
    # a strong shunt before 11 ms, then a fully timed restoration.
    for c,port,before,pulse,after,restore in product((49.528,172.802),(0.,.085),(0.,300.),
                (0.,100.,500.,1000.,5000.,8000.,11000.),(0.,2000.,10000.),(0.,11000.)):
        sched=[(before,False),(pulse,True),(after,False),(restore,True)]
        a=timeline(4.30,18.20,c,.408,sched,port=port,leak=0.)
        yield dict(C=c,port_A=port,late_us=before,early_on_us=pulse,
                   orphan_us=after,restored_us=restore,**a)


def life():
    """Oppose initial, 125 K, solder, life and independent stress tests.

    Serial addition of distinct tests is an adverse sensitivity. It is not a
    claim that one lifetime creates exactly those shifts on the same sample.
    """
    for n,r,trim,extra in product((2,3),(8.2,12.),(10.,),(0,1,2,4)):
        if (n==2)!=(r==8.2):continue
        def err(x):
            return x*(.001+.003125+.002+.0005+.005*extra)+.02+.01+.05*extra
        delta=err(trim)+err(r)/n
        # CRCW-HP 1206 16-ohm branch from regulator to Q1402 drain.
        dhp=16.*(.01+.0125+.04+.005)+.10+.05
        yield dict(series=trim,branches=n,one_ohm=r,R1409=16.,periodic_tests=extra,
                   source_min=(r-err(r))/n,source_max=(r+err(r))/n,
                   total_trim=trim+r/n,absolute_drift=delta,R1409_low=16.-dhp,R1409_hi=16.+dhp,
                   dump_min=16.-dhp+(r-err(r))/n,
                   dump_max=16.+dhp+(r+err(r))/n+.75+.15,
                   drift_to_320mOhm=.32-delta,drift_to_360mOhm=.36-delta)


def pulses():
    # Voltage across the unbalanced pair is largest when their total
    # resistance is high. Apply that voltage to the least resistant part.
    for n,r,lo,hi in ((2,8.2,8.,8.4),(3,12.,11.75,12.25)):
        for t,mos,us,c in product((60.,85.,105.,125.,145.),(.12,.75),
                (5000.,12000.,28000.,100000.),(49.528,172.802)):
            v=5.10
            upper=14.77
            rhi=17.23
            power_end=.5*(c+.408)*v*v*1.e-3
            duty=1.e3/us
            den=upper+lo/n
            total=v/den
            rbudget=.50*max(0.,min(1.,(155.-t)/85.))
            # Standard and power-mode film bounds. Neither qualifies pulses.
            standard=.110*max(0.,min(1.,(125.-t)/55.))
            power=.170*max(0.,min(1.,(155.-t)/85.))
            psi=total*hi/n
            burst=psi*psi/lo
            tenth=v*v/den*.25
            # A lower branch's dissipation share is bounded by
            # (Rp_hi² / Rone_lo) / Rloop_min, regardless of imbalance.
            src_energy=power_end*(hi/n)**2/lo/den
            top_energy=power_end*rhi/(rhi+lo/n)
            one=source_W=src_energy*duty
            top_W=top_energy*duty
            yield dict(branch_ohm=r,n=n,ambient_C=t,mos=mos,period_us=us,C_uF=c,
                  I_upper_A=total,total_mJ=power_end,per_branch_mJ=src_energy,
                  R1409_mJ=top_energy,R1409_average_W=top_W,R1409_limit_W=rbudget,
                  R1409_spare_W=rbudget-top_W,Q1402_linear_W=tenth,Q1402_full_W=mos*total**2,
                  Q1402_required_K_W=(150.-t)/tenth,per_branch_average_W=one,
                  per_branch_peak_W=burst,per_branch_P125_spare_W=standard-one,
                  per_branch_P155_spare_W=power-source_W,load_fault_spare_W=power-burst,
                  R1409_peak_W=v*v*upper/den**2,stuck_on_excess_W=v*v*upper/den**2-rbudget)


def bounds():
    """Response to C edge and gate-electrode displacement at run and release."""
    for Cff,Slo,deltaS,dt,cap,sign in product((.392,.408),(4.,4.3),(.15,1.20),
                        (.005,.1,2.),(130.,650.,1300.),(-1.,1.)):
        # Full threshold swing goes to source if there is no gate-drain
        # partition. The ground pulse is a local RC through Rs. Peak and
        # integrated influence on Cff via the ~1k lower divider are distinct.
        A=5.10*cap*1.e-6
        vmax=A/dt*Slo*(-expm1(-dt/(cap*Slo*.001)))
        q=sign*A*Slo/1000.
        yield dict(Cff=Cff,S_ohm=Slo,preexisting_V=deltaS,
                   transition_us=dt,step_V_us=sign*5.10/dt,gate_pF=cap,
                   max_displacement_mA=1000.*A/dt,source_unclamped_V=sign*vmax,
                   peak_source_V=deltaS+sign*vmax,delta_FB_mV=q*1e3/Cff,
                   max_source_charge_nC=A*1000.)


def allocation():
    from sensor_aperture import peak,RULES
    for c,pre,duration,eff,L,rule,ff in product((172.802,173.,209.5),
             (0.,.35),(400.,600.,850.,1600.),(.70,.80,.85,.90),(.70,1.20),RULES,(.392,.408)):
        yield peak(c,ff,pre,duration,eff,L,rule)


def spice():
    """Validate the two-node energy transfer in a separate NGspice circuit."""
    import os,re,subprocess,tempfile
    for rs,rd,c,ff,load,late,on in product((4.,4.3),(14.4,18.2),(49.528,172.802),
                    (.392,.408),(0.,.085),(0.,300.),(500.,11000.)):
        segments=[(late,False),(on,True),(200.,False)]
        end=late+on+200.
        q=timeline(rs,rd,c,ff,segments,port=load)
        removal=q['stop_us'] if q['stop_us']>=0. else end+1.
        cir=f"""Lifted source discharge
Rfb v fb 5355.4215
Cfb v fb {ff}u IC=4.292
Co v 0 {c}u IC=5.10
Rlo fb s {1011.60225-rs}
Rs s 0 {rs}
Sdump v s ctl 0 ch
.model ch SW(Ron={rd} Roff=1e12 Vt=.5 Vh=.001)
Vctl ctl 0 pulse(0 1 {late}u .25n .25n {on}u {end+100.}u)
Iload v 0 pwl(0 {load} {removal}u {load} {removal+.00025}u 0)
.options method=gear maxord=2 reltol=1e-7
.tran .8u {end}u 0 .8u uic
.meas tran fbmin min V(fb)
.meas tran final find V(v) at={end}u
.meas tran vf find V(fb) at={end}u
.meas tran lh max V(s)
.end
"""
        with tempfile.TemporaryDirectory()as tmp:
            p=Path(tmp)/'test.cir'
            p.write_text(cir)
            done=subprocess.run([os.environ['NGSPICE'],'-b',p],cwd=tmp,capture_output=True,
                                 timeout=45,text=True,check=True)
        hits={k:float(v)for k,v in re.findall(r'^(fbmin|final|vf|lh)\s*=\s*([-+.0-9eE]+)',done.stdout,re.M)}
        require(len(hits)==4,'missing deck measurements '+done.stderr[-250:])
        error=[abs(hits[k]-q[j])for k,j in (('fbmin','FB_min'),('final','Vreg'),('vf','FB_end'),('lh','S_peak'))]
        yield dict(Rs=rs,Rd=rd,C=c,ff=ff,load=load,delay=late,on=on,**hits,max_error_uV=max(error)*1e6)


def overlap():
    # Hold Vreg with an ideal driver after the dump starts. This charges
    # both loss channels and consumes time from the fixed re-arm window.
    # Lower IC latency or energy in the converter is never credited.
    for c,ff,rs,rd,period,over in product((49.528,172.802),(.392,.408),
              (4.,4.3),(14.4,18.2),(11000.,12000.),(0.,10.,50.,100.,250.,500.,1000.,2000.)):
        reg=5.1
        g=1./(1011.60-rs)
        h=1./5355.5
        gs=1./rs
        gd=1./rd
        at=(g+gd)/(g+gs+gd)
        kt=g/(g+gs+gd)
        b=g*(1.-kt)+h
        target=g*(1.-at)*reg/b
        z=target+(reg-.808-target)*exp(-b*over/ff)
        response=timeline(rs,rd,c,ff,[(period-over,True)],fb=reg-z,volts=reg,port=0.)
        # Initial PWM completely unqualified while the shunt fights the rail.
        load=reg/(rs+rd)
        yield dict(C=c,ff=ff,Rs=rs,Rd=rd,wait_us=period,opposed_us=over,
                   FB_intermediate=reg-z,extra_dissipation_mJ=reg*load*over*.001,
                   conditional_input_A=reg*load/(4.65*.70)+.005,**response)


def adverse():
    # Challenge the physical uncertainty separately from the 20 nJ screen.
    # The carried instantaneous current shape uses 3 packets for each us.
    sys.path.extend([str(BASE/'auxiliary'),str(BASE/'oil_study')])
    import square
    g=square.stage.__globals__.copy()
    g.update(H0=5343.,H1=5355.5,B0=1011.6,B1=1016.7,BIAS=.65e-6)
    g['feedback']=FunctionType(square.feedback.__code__,g)
    bound=FunctionType(square.stage.__code__,g)
    for c,stop,ramp,ell,vf in product((172.802,173.,180.),(1.2,1.25),
            (350.,400.,450.,600.),(.50,.70,1.20),(.70,.80,1.,1.1)):
        trials=[bound(.09,c,ramp,stop,.392+i*.000825,ell,vf,False)for i in range(20)]
        z=max(trials,key=lambda a:a['upper_A'])
        limit=20.+(.480-z['upper_A'])*4.65e3/3.
        for loss in (0.,20.,30.,50.):
            peak=z['upper_A']+3.e-3*(loss-20.)/4.65
            yield dict(C=c,diode_exit=stop,ramp_us=ramp,ell_uH=ell,diode_V=vf,packet_nJ=loss,
                       FF_low=z['Cff_low_uF'],upper_A=peak,spare_mA=(.48-peak)*1000.,
                       max_packet_nJ=limit,pass_480=peak<=.48)
