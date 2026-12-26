"""U501 differential charge, local enable and time to valid oil telemetry.

No measurement substitution. TI timing coefficients are typical only. Every
fitted row is conditional on in-circuit metrology in the intended temperature,
vibration and contamination envelope. All units are V, us, uF, ohm except
for quantities carrying explicit suffixes.
"""
import csv
from itertools import product
from math import exp, log, isfinite, log10
from pathlib import Path
import sys
from inlet import HERE,require
from run_filter import consume

# TI SLVSDG2G, sections 7.5, 7.6, 9.3.4, 9.3.5 and Figure 55.
# TPS26600 at 5.1 V with a 115k current selector is a qualification
# point, distinct from the 24 V and 120k characterization conditions.
KIND='10+4.7'
OPTIONS={
    'previous':((47.,.10),),'GRM22':((22.,.10),),'TDK15':((15.,.20),),
    'three4.7':((4.7,.10),)*3,'two6.8':((6.8,.10),)*2,
    KIND:((10.,.05),(4.7,.10)),
}
# C501 and C533 are in parallel to the *private* RTN at U501.8/17.
# Initial and life lower metrology limits assume the 300-uA C507
# leakage sensitivity. These are additional to the original .55 mA.
LIMITS={'fresh':11.2,'life':9.40,'upper':18.40}
V=5.10
IOIL=.075
IES=.00055
IEXT=.00085
RFF=5350.
HI=23.75
UV_RISE=1.225
TADC=180.
SENSOR=930.


def bounds():
    # Retain former E6 and E912 extremes independent of the new X7Rs.
    for tag,parts in OPTIONS.items():
        nom=sum(c for c,tol in parts)
        for k,up,temp,bias,age in (
             ('E912',-1.,1.,.20,1.),('E6',-1.,1.,.35,1.),
             ('old_high',1.,1.,1.56,1.),('one',0.,1.,1.,1.),
             ('hot_low',-1.,.85,.98,1.),('low_end',-1.,.85,.98,.90),
             ('low_coherent',-1.,.85,.95,.90),('rated_high',1.,1.15,1.,1.02),
             ('high_gain',1.,1.15,1.,1.07),('aged',-1.,.85,.95,.80)):
            c=sum(x*(1.+up*tol) for x,tol in parts)*temp*bias*age
            if k in ('E912','E6','old_high'):c=nom*bias
            yield tag,k,c
    for key,c in LIMITS.items():
        yield KIND,'target_'+key,c
    for c in (9.4,11.02,11.20,11.75,12.,18.,19.,24.,28.40,34.32,60.):
        yield 'absolute',str(c),c


def timings():
    # E912 pessimistic 10.034 ms EN plus 10 ms ON, upper 31.41125 ms/V
    # and 4.46642144 V SNS. Allow MAX811's 560 ms after MR, the slower
    # new SS/TR and +5 ms U1404 startup. U202 and conversion proceed
    # concurrently once U1402 releases. The delayed receiver runs only
    # after both PORT_FAULT_N and firmware are ready.
    wait=10.03426051+10+4.46642144*31.41125+1.+.006+560.+.5
    start=150.+wait+14.78+5.+28.010+.020+10.
    require(929.<start<SENSOR,'time to excitation')
    for name,cause,cap in bounds():
        for rate,leak,gain,mult,source in (
             (4.7,0.,24.6,1.,5.0),(5.5,-.05,25.5,1.,5.15),
             (4.,0.,HI,1.,5.10),(4.,.25,HI,1.2,5.15),
             (4.,.25,HI,1.3,5.15),(4.,.25,HI,2.,5.15),(4.,1.,HI,1.2,5.15)):
            # Rising with UVLO active may start with more charge after a
            # short interruption. Cold and fully discharged is slowest.
            slew=gain*(rate-leak)/cap
            start_delay=(.250+14.5*cap)*mult
            flt=max(1.4,.875+20.*cap)*mult
            ramp=1000.*source/slew
            eq2=8.*cap*source
            # Add a full 0–VIN ramp even after accounting for the
            # enable-to-100mV delay. Also retain the direct 100mV ramp.
            edge=SENSOR+start_delay+ramp+flt
            valid=max(2000.,edge)+TADC
            solve=(3000.-SENSOR-TADC-1.125*mult)/(34.5*mult+1000.*source/(gain*(rate-leak)))
            measured=source/gain
            design=name==KIND and (cause.startswith('target_')or
                   cause in ('one','hot_low','low_end','rated_high')) and mult<=1.2 and leak<=.25
            yield dict(network=name,spread=cause,dVdt_uF=cap,I_uA=rate,leak_uA=leak,
                  gain=gain,delay_ratio=mult,differential_V=source,pin_at_full_V=measured,
                  calc_PG_budget_ms=start,applied_F1_to_sensor_ms=SENSOR,
                  UVLO_to_100mV_ms=start_delay,ramp_V_s=slew,
                  from_100mV_ms=1000.*(source-.1)/slew,full_ramp_ms=ramp,eq2_ms=eq2,
                  FLT_deglitch_ms=flt,FLT_ready_ms=edge,boot_service_ms=2000.,
                  sample_and_send_ms=TADC,valid_ms=valid,spare_ms=3000.-valid,
                  cap_max_uF=solve,delay_max_ratio=(3000.-SENSOR-TADC-ramp)/(34.5*cap+1.125),
                  max_sensor_start_ms=3000.-start_delay-ramp-flt-TADC,
                  design=design,within=valid<=3000. and measured<.30)


def ports():
    # Preserve both manufacturing limits, without borrowing the 85 mA
    # converter allowance to raise the 80 mA port limit. Equal/zero
    # harness capacitance is never the only case.
    for label,coef,polymer,other in (('fresh',1.47,1.2,.001),
                       ('life',1.10*1.15*1.02,1.44,0.),('wide',1.56,1.56,0.)):
        for bank,ext in product((68.,82.,100.),(0.,100.)):
            co=18.71*coef+bank*polymer+ext
            for variant,source,c in bounds():
                for load,inject in ((IES,0.),(IEXT,0.),(IEXT,.05),(.0015,.25)):
                    dv=25.5*(5.5+inject)/c
                    add=co*dv/1.e6
                    current=IOIL+load+add
                    needed=co*25.5*(5.5+inject)/1.e6/(.080-IOIL-load-other)
                    # .39 mA U501 bias, opposing UV/OV/SHDN resistors
                    # .28/.12 and 1.2 mA local capacitor/MOS leakage.
                    sensor=current+.00039+.00028+.00012+.0012
                    # The closed-loop model counts FB separately.
                    gross=sensor+V/(5350.+1014.)
                    power=V*gross
                    mapped=power/(.8*4.65)
                    covered=.085*5.1/(.8*4.65)
                    passes=current+other<.080 and gross<.085
                    design=variant==KIND and source in ('target_'+label,'target_upper','one') and \
                           label!='wide'and bank==100. and load<=IEXT
                    yield dict(life=label,network=variant,spread=source,C507_uF=bank,
                           external_uF=ext,bank_high_uF=co,C_DVDT_uF=c,
                           socket_A=IOIL,fixed_A=load,injection_uA=inject,dV_s=dv,
                           ramp_A=add,port_A=current,minimum_dVdt_uF=needed,
                           required_reserve_mA=other*1000.,port_guard_mA=(.080-current-other)*1000.,
                           sensor_A=sensor,sensor_FB_A=gross,guard_85_mA=(.085-gross)*1000.,
                           R128_equivalent_A=mapped,R128_spare_mA=(covered-mapped)*1000.,
                           design=design,within=passes)


def limits():
    # Include the earlier +/-50 mV private reference allowance and an
    # independent 100 nA IC plus 50 nA surface term on each divider.
    for scale,a,b in (('E912',.0092,.0052),('service',.035,.0125),('pressure',.05,.025)):
        for name,nom,bottom,edges in (
            ('UVLO',27400.,10000.,(1.175,1.225,1.080,1.125)),
            ('OVP',36500.,10000.,(1.17,1.225,1.085,1.125)),
            ('SHDN',27400.,22600.,(1.,1.,.55,.94))):
            rt,rb=nom,bottom
            for s1,s2,s3,s4 in product((-1.,1.),repeat=4):
                ta,tb=rt*(1+a*s1),rb*(1+b*s2)
                ii=(10.e-6 if name=='SHDN'else .15e-6)*s3
                back=s4*.05
                n=1.+ta/tb
                def pin(v):return (v-back-ii*ta)/n
                def exit(v):return v*n+ii*ta+back
                source=(V-back-pin(V))/ta
                lower,upper=pin(4.90),pin(V)
                if name=='SHDN':
                    safe=pin(.35)<.4 and pin(4.2)>1 and upper<4.
                    target=1.
                elif name=='UVLO':
                    safe=lower>1.225 and exit(1.175)>3.85
                    target=1.325
                else:
                    safe=upper<1.17
                    target=1.17
                yield dict(scale=scale,function=name,top=ta,bot=tb,private_RTN_V=back,
                           pin_uA=ii*1.e6,minimum_rising_V=exit(edges[0]),maximum_rising_V=exit(edges[1]),
                           minimum_falling_V=exit(edges[2]),maximum_falling_V=exit(edges[3]),
                           pin_at_035V=pin(.35),pin_at_42V=pin(4.2),
                           pin_at_490V=lower,pin_at_510V=upper,
                           threshold_guard_mV=1000.*(target-upper if name=='OVP'else lower-target),
                           rising_mV=1000.*(exit(edges[0])-5.10 if name=='OVP'
                                           else 4.90-exit(edges[1])),
                           meets_150=(exit(edges[0])>5.25 if name=='OVP'
                                      else exit(edges[1])<4.75),
                           source_uA=1.e6*source,upper_power_mW=1000.*source*source*ta,
                           lower_power_mW=1000.*upper**2/tb,design=scale!='pressure',within=safe)


def aging():
    # Separate capacitor age factors from initial tolerance. C501's
    # 48 h reference and 3% loss per tenfold increase in time are
    # published. The 4.7 uF ref and rate are deliberate sensitivities.
    for hours,four,rate in product((1.,4.,12.,24.,48.,168.,336.,2000.,8760.,87660.),
                                    (24.,48.,1000.),(0.,.03,.05)):
        a=1.-.03*log10(hours/48.)
        b=1.-rate*log10(hours/four)
        lo=(9.5*a+4.23*b)*.85*.98
        high=(10.5*a+5.17*b)*1.15*1.02
        elapsed=hours/24.
        yield dict(hours_since_thermal_reset=hours,days=elapsed,k10=a,
              assumed_47_ref_h=four,assumed_47_rate=rate,k47=b,
              low_differential_uF=lo,high_differential_uF=high,
              min_retention_for_fresh=11.20/((9.5*a+4.23*b)*.85),
              min_retention_for_life=9.40/((9.5*a+4.23*b)*.85),
              fresh_min_guard_uF=lo-11.20,life_min_guard_uF=lo-9.40,
              upper_guard_uF=18.40-high,fresh_hypothesis=(lo>=11.2 and high<=18.4),
              life_hypothesis=(lo>=9.40 and high<=18.4))


def dielectric():
    # C534..537 work at the connector voltage. Bias, temperature,
    # excursion ageing and grade tolerances are distinct terms.
    for bias,drift,age in product((.20,.35,.50,.55,.60,.75,1.),
                                  (0.,.10,.125),(.80,.90,1.)):
        value=.9*.85*bias*age*(1.-drift)
        yield dict(cap_per_socket_uF=value,initial=.9,hot=.85,retention=bias,
                   extra_loss=drift,age=age,min_bias=.35/(.9*.85*age*(1.-drift)),
                   margin_nF=(value-.35)*1.e3,within=value>=.35)


def insulation():
    # The rated-voltage IR tests are room-temperature screens. Compare
    # lower resistances and signed board contamination separately.
    for voltage,hot,leak in product((.10,5.15/23.75,.30,1.,4.),
                                 (1.,.50,.20,.10,.05),(-.05,0.,.05,.15)):
        r1,r2=10.*hot,10.6*hot
        internal=voltage*(1./r1+1./r2)
        total=internal+leak
        yield dict(differential_V=voltage,IR_fraction=hot,C501_Mohm=r1,C533_Mohm=r2,
                    contamination_uA=leak,droop_uA=internal,net_loading_uA=total,
                    min_effective_uA=4.-total,max_effective_uA=5.5-total,
                    credibility=(voltage<.22 and hot==1. and abs(leak)<=.05),
                    within=-.05<=total<=.25)


def alternative():
    # Full 11 ms Q1402 residence starting with the hottest allowed rail.
    # The most aggressive passive divider still needs 1 V at 4.90 V.
    # Bound its 0.4-V strong discharge threshold by 1.96 V without
    # assigning any tolerance or offset. Assume discharge until release.
    import input_oil
    high,low=5350.*1.0025,1014.*.9975
    initial=.808*(1.+high/low)
    for v,res in product((5.15/23.75,1.,4.),(12.,15.6,16.8,17.6,18.4,20.,22.5)):
        state,_=input_oil.off(initial,initial-.808,172.802,.2332,high,low,res,-.0001)
        minfb=min(input_oil.bleed(res,49.528,.2332,11000.,0.,6000.,.085,
                  tripDelay=100.,drift=a)[0]for a in (-.0025,.0025))
        a,b=0.,11000.
        for _ in range(45):
            t=.5*(a+b)
            if state(t)[0]>1.96:a=t
            else:b=t
        available=max(0.,11000.-b-100.)
        req=v/.010
        ideal=(v-.0039)*18.4/.010
        fastest_RC=req*18.4*log(v/.0039)
        yield dict(shunt_ohm=res,assumed_start_V=v,ideal_trip_V=1.96,
                    trip_us=b,remaining_us=available,necessary_ohm=req,initial_FB_V=minfb,
                    FB_spare_mV=1.e3*(minfb+.25),fastest_RC_us=fastest_RC,
                    ideal_limiter_us=ideal,ideal_spare_us=available-ideal,
                    passive_spare_us=available-fastest_RC,
                    plausible=(minfb>-.25 and fastest_RC<available))


def selector():
    # TI electrical characteristics at 24 V, Rlim=120 kΩ. Below 120k
    # these scaled values are estimates for selecting article tests.
    for nom,drift,sgn in product((120.,115.),(.004125,.0092,.035,.045),(-1.,1.)):
        r=nom*(1+sgn*drift)
        gain=120./r
        yield dict(nominal_kOhm=nom,fraction=drift,sign=sgn,R_kOhm=r,
                   max_R_spare_kOhm=120.-r,estimate_at_1V_mA=85.*gain,
                   estimate_upper_1V_mA=115.*gain,estimate_at_5V_mA=80.*gain,
                   estimate_upper_5V_mA=120.*gain,
                   fasttrip_proxy_mA=1.87*115.*gain+15.,R505_mW=1./r,
                   design=nom==115. and drift<=.0092,within=r<120.)


def reset(v,cap,r,limit,t,feed=.05e-6):
    # C in uF, A, ohm and us. Discharge includes a finite current clamp
    # when assumed. The 14 ohm test point does not establish that clamp.
    turn=r*limit
    extra=max(0.,v-turn)*cap/(limit-feed)
    if extra>t:return v-(limit-feed)*t/cap
    return (min(turn,v)-r*feed)*exp(-(t-extra)/(r*cap))+r*feed


def warm():
    import input_oil
    taps=list(limits())
    high=5350.*1.0025
    low=1014.*.9975
    initial=.808*(1+high/low)
    shdn=min(r['minimum_falling_V']-(.55-.40)*(1+r['top']/r['bot'])
          for r in taps if r['function']=='SHDN'and r['design'])
    uv=min(r['minimum_falling_V']for r in taps if r['function']=='UVLO'and r['design'])
    def by(state,end,threshold):
        if state(end)[0]>threshold:return end
        a,b=0.,end
        for _ in range(45):
            p=(a+b)*.5
            if state(p)[0]>threshold:a=p
            else:b=p
        return b
    for c,r,ff,feed in product((49.528,172.224,172.802),(18.4,22.5,33.),
            (.2068,.2332),(0.,.0001)):
        state,lower=input_oil.off(initial,initial-.808,c,ff,high,low,r,-feed)
        for trigger,point in (('UVLO',uv),('SHDN',shdn)):
            end=11000.
            threshold=by(state,end,point)
            delay=100.
            window=max(0.,end-threshold-delay)
            for v,cap in product((5.15/23.75,1.,4.),(9.4,18.4)):
                for clamp,Ri,series in (
                     (.010,14.,0.),(.005,14.,0.),(.010,28.,0.),(.010,70.,0.),
                     (1.,14.,0.),(1.,14.,24.),(1.,14.,430.),(.010,9.e5,0.)):
                    current=min(clamp,v/(series+Ri))
                    residue=reset(v,cap,Ri+series,clamp,window)
                    charge=(v-residue)*cap
                    # The constant-current lower bound uses all of the
                    # available discharge interval at 10 mA. A resistive
                    # tail or inductive turn-on consumes additional time.
                    ideal=max(0.,(v-.0039)*cap/.010)
                    sensor=state(end)[0]
                    okay=(sensor<.35 and lower(end)>-.25 and current<=.010 and
                          residue<=.0039 and 25.5*5.55e-6*series<=.1)
                    include=(c<=172.802 and r<=22.5 and v<.22 and
                             clamp==.010 and Ri==14. and series==0.)
                    yield dict(Creg_uF=c,Rdump_ohm=r,Cff_uF=ff,injection_uA=feed*1.e6,
                       disable=trigger,assumed_trigger_V=point,trigger_us=threshold,
                       overhead_us=delay,dump_us=end,available_us=window,
                       Cpin_uF=cap,initial_pin_V=v,initial_sensor_V=initial,end_sensor_V=sensor,
                       min_FB_V=lower(end),current_clamp_A=clamp,internal_ohm=Ri,
                       external_ohm=series,peak_mA=current*1.e3,guard_mA=(.010-current)*1.e3,
                       ideal_required_us=ideal,ideal_spare_us=window-ideal,
                       startup_offset_mV=series*.00555*25.5,stored_end_mV=residue*1000.,
                       output_residual_mV=25.5*residue*1000.,release_charge_uC=charge,
                       design=include,within=okay)


def inherited():
    # Reproduce E912/tools/excitation.py's E6_span point for point. Cross
    # the two polymer gains separately on the new bank in addition to the
    # older correlated pairs. Do not promote the low-bias hypothesis into
    # a pass of a generic nominal-fraction gate.
    for label in ('E912','issued'):
        fitted=label=='issued'
        fmax=14.7 if fitted else 47.
        for f,k,t,p,x,d,g,i in product((.35,1.,1.47),(.35,1.,1.47),
                  (.8,1.2),(.8,1.2),(0.,100.),(.35,1.,1.47),(23.75,25.5),(4.,5.5)):
            if not fitted and t!=p:continue
            port=(18.71 if fitted else 34.71)*k+100.*p+x
            reg=(7.37*f+.2332 if fitted else 8.*f)+94.*t
            cd=fmax*d
            ramp=port*g*i/(cd*1000.)
            original=80.-75.55-ramp
            extended=80.-75.85-ramp
            high=470.-reg-port
            # Late timing transfer uses the original slowest signed G,I
            # mark (without our extra leakage challenge) for these cases.
            adc=180.+max(2000.,930.+(.250+.875+34.5*cd)*1.2+5150.*cd/(g*i))
            yield dict(network=label,primary_fraction=f,port_fraction=k,
                   TCJ_fraction=t,SVT_fraction=p,external_uF=x,timing_fraction=d,
                   gain=g,pin_uA=i,Ctiming_uF=cd,port_uF=port,upstream_uF=reg,
                   ramp_mA=ramp,guard_470_uF=high,minimum_18_uF=6.9*f+94*t-18.,
                   guard_80_mA=original,guard_80_with_leak_mA=extended,
                   sensor_valid_ms=adc,spare_3s_ms=3000.-adc,
                   E912_current_and_C=original>1. and high>1.5,
                   E912_and_time=original>1. and high>1.5 and adc<=3000.)


def interventions(load,shutdown):
    # Probe two unfitted changes. A split isolator Rs between dVdT and the
    # timing bank limits external discharge. Outboard reset assumes an
    # ideal 22.5 ohm shunt directly across the bank, activated for all
    # 11 ms even during an unpowered reset. This is an optimistic control.
    #
    # With no capacitance directly on the pin, switching on I raises the
    # pin by I*Rs. During a linear ramp the output must deliver extra
    # charge Vstep*Cload. Show both the time needed with no concurrent
    # ramp current, and with a simultaneous fastest ordinary ramp. The
    # ideal gain at turn-on and its bandwidth are test hypotheses.
    #
    # With pin-side Cfast in addition to the isolated Cslow, the initial
    # pin slew is I/Cfast. A charged Cfast is also a direct source of
    # discharge current. Resistive 14-ohm operation is a challenge based
    # on the TI 10mA test condition, not an inferred current guarantee.
    for age in ('fresh','life'):
        peak=max((r for r in load if r['design'] and r['life']==age),key=lambda r:r['port_A'])
        maxcap=LIMITS['upper']
        high=peak['bank_high_uF']
        current=5.55e-6
        spare=.080-peak['required_reserve_mA']*.001-peak['socket_A']-peak['fixed_A']
        extra=spare-peak['ramp_A']
        require(extra>0.,'no simultaneous ramp reserve')
        for v,rs,trigger in product((5.15/23.75,1.,4.),(24.,47.,120.,400.,430.,470.),
                                    ('UVLO','SHDN')):
            avail=min(r['available_us'] for r in shutdown if r['design'] and
                      r['disable']==trigger)
            step=current*25.5*rs
            charge=step*high
            passive=reset(v,maxcap,rs+14.,1.,avail)
            active=reset(v,maxcap,22.5,1.,11000.)
            for fraction in (0.,.001,.1,.5,.99,1.):
                fast=peak['C_DVDT_uF']*fraction
                initial_ramp=peak['ramp_A']/fraction if fraction else 0.
                # Absence of pin-side C requires observing actual edge
                # shaping. Include a 100 us hypothetical edge (separate
                # from the unresolved dVdT turn-on timing). Hold full
                # steady load as specified by the port contract.
                off=v/(14.+rs) if fraction==0. else v/14.
                on=initial_ramp if fraction else charge/100.
                yield dict(age=age,Cload_uF=high,dVdt_direct_uF=fast,
                           initial_V=v,series_ohm=rs,disable=trigger,available_us=avail,
                           armed_11ms_residual_mV=active*1000.,
                           passive_all_remote_residual_mV=passive*1000.,
                           initial_14ohm_sink_mA=1000.*off,unshaped_step_mV=step*1000.,
                           remote_step_charge_uC=charge,step_alone_min_us=charge/spare,
                           simultaneous_min_us=charge/extra,
                           startup_port_guard_mA=1000.*(spare-on),
                           discharge_guard_mA=1000.*(.010-off),
                           fits_sink_and_edge=off<=.010 and on<=spare)


def heat():
    # Bound dissipation in the linear pass element by Vin*I throughout
    # the charge ramp. Include 390 uA quiescent and 400 uA FLT sink
    # with its full load voltage on U501. No guessed PCB cooling credit.
    for Ta,v,c in product((60.,85.,105.,125.),(5.10,5.15),(9.40,11.20,18.40,60.)):
        watts=v*(.080+.00039)+.00040*3.46
        length=1000*v*c/(23.75*(4.-.25))
        steady=.25*.080**2+.00039*v+.00040*3.46
        joules=watts*length*.001
        yield dict(ambient_C=Ta,applied_V=v,dVdt_uF=c,ramp_ms=length,
                   instantaneous_W=watts,flat_energy_bound_J=joules,steady_W=steady,
                   require_Zth_K_W=(125.-Ta)/watts,continuous_theta_K_W=(125.-Ta)/steady)


def inspect(groups):
    tt,load,div,ilim,shutdown,thermal=groups
    for cases in (tt,load,div,ilim,shutdown):
        valid=[r for r in cases if r['design']]
        require(all(r['within'] for r in valid) and valid,'mandatory oil corner')
        require(any(not r['within'] for r in cases if not r['design']),'missing adverse')
    require(tuple(map(len,groups))==(518,5328,144,16,3456,32),'oil coverage')
    q=[r for r in tt if r['design']]
    require(len(q)==28 and max(r['FLT_ready_ms'] for r in q)<=2757.082 and
            min(r['spare_ms']for r in q)>62.91 and
            any(r['network']=='previous' and r['spare_ms']<0 for r in tt),
            'oil start trajectory')
    for t in load:
        ramp_A=t['bank_high_uF']*25.5*(5.5+t['injection_uA'])/t['C_DVDT_uF']*1.e-6
        require(abs(t['port_A']-t['socket_A']-t['fixed_A']-ramp_A)<1.e-11 and
                abs(t['sensor_FB_A']-t['port_A']-.00199-V/(5350.+1014.))<1.e-11,
                'oil charge balance')
    for state,guard in (('fresh',.02249),('life',.11289)):
        used=[q for q in load if q['design']and q['life']==state]
        require(len(used)==18 and min(q['port_guard_mA']for q in used)>guard and
                min(q['guard_85_mA']for q in used)>2.32 and
                min(q['R128_spare_mA']for q in used)>3.18,
                'oil '+state)
    uv=[r for r in div if r['function']=='UVLO'and r['scale']=='E912']
    ov=[r for r in div if r['function']=='OVP'and r['scale']=='E912']
    require(len(uv)==len(ov)==16 and 4.9-max(r['maximum_rising_V']for r in uv)>.15 and
            min(r['minimum_rising_V']for r in ov)-5.1>.15 and
            min(r['minimum_falling_V']for r in ov)<5.1 and
            min(r['threshold_guard_mV']for r in uv)<0,'comparator pressure')
    require(max(r['R_kOhm'] for r in ilim if r['design'])<116.1 and
            all(r['R_kOhm']<=120. for r in ilim if r['design']),'selector')
    require(all(q['meets_150']for q in uv+ov)
          and any(not q['meets_150']for q in div if q['scale']=='service'),
          '150mV trip allowance and controls')
    use=[r for r in shutdown if r['design']]
    require(min(r['available_us'] for r in use)>1900 and
            max(r['stored_end_mV']for r in use)<3.90 and
            max(r['peak_mA']for r in use)<=10. and
            any(r['initial_pin_V']==4. and r['ideal_spare_us']<0. for r in shutdown) and
            any(r['initial_pin_V']<.22 and r['peak_mA']>10. for r in shutdown),
            'dVdt warm reset')
    require(max(r['instantaneous_W']for r in thermal)<.416 and
            min(r['require_Zth_K_W']for r in thermal)==0.,'temperature ceiling')


def evaluate(update=False):
    names=('oil-start','oil-charge','oil-dividers','oil-limiter','oil-residual','oil-heat')
    stack=[list(f())for f in (timings,ports,limits,selector,warm,heat)]
    age,eff,ir,alt=(list(f())for f in (aging,dielectric,insulation,alternative))
    require(len(age)==90 and any(q['fresh_hypothesis']for q in age)
          and min(q['upper_guard_uF']for q in age)<0. and
          min(q['fresh_min_guard_uF']for q in age)<0.,'age controls')
    require(len(eff)==63 and min(q['margin_nF']for q in eff)<0.<
            max(q['margin_nF']for q in eff),'bias controls')
    require(len(ir)==100 and any(not q['within']for q in ir)
            and all(q['within']for q in ir if q['credibility']),'IR controls')
    require(len(alt)==21 and all(not q['plausible']for q in alt if q['assumed_start_V']==4.)
            and any(q['initial_FB_V']<-.3 for q in alt)
            and max(q['ideal_spare_us']for q in alt if q['assumed_start_V']==4.
            and q['shunt_ohm']==22.5)<0.,'passive mitigation controls')
    for tag,values in zip(('age','bias','isolation','shunt'),(age,eff,ir,alt),strict=True):
        consume('oil-'+tag,values,update)
    replay=list(inherited())
    controls=[q for q in replay if q['network']=='E912']
    issued=[q for q in replay if q['network']=='issued']
    require(len(controls)==432 and len(issued)==864 and
            all(q['E912_current_and_C']for q in controls)and
            min(q['spare_3s_ms']for q in controls)<0. and
            min(q['guard_470_uF']for q in issued)>1.5 and
            min(q['guard_80_mA']for q in issued)<0. and
            min(q['spare_3s_ms']for q in issued)<0. and
            all(q['E912_and_time']for q in issued if q['timing_fraction']==1.),
            'inherited fraction screen')
    consume('oil-inherited',replay,update)
    retrofit=list(interventions(stack[1],stack[4]))
    require(len(retrofit)==432 and all(not q['fits_sink_and_edge']for q in retrofit)
            and min(q['passive_all_remote_residual_mV']for q in retrofit)<3.9
            and max(q['armed_11ms_residual_mV']for q in retrofit)<.01
            and any(q['initial_14ohm_sink_mA']<10. for q in retrofit)
            and any(q['startup_port_guard_mA']>0. for q in retrofit),
            'isolation and controlled-dump probes')
    consume('oil-isolator',retrofit,update)
    inspect(stack)
    for j,key,bad in ((0,'spare_ms',-.1),(1,'port_A',.085),
                          (3,'R_kOhm',121.),(4,'stored_end_mV',3.91),(5,'instantaneous_W',1.)):
        row=next(r for r in stack[j] if r.get('design',True))
        val=row[key]
        try:
            row[key]=bad
            inspect(stack)
        except ValueError:
            pass
        else:
            raise ValueError('unrejected '+key)
        finally:
            row[key]=val
    for key,rows in zip(names,stack,strict=True):
        consume(key,rows,update)
    print('Oil ramp, selector, current and shutdown bounds verified. Supplier and article checks required.')


if __name__=='__main__':
    require(sys.argv[1:]in ([],['--write']),'command')
    evaluate(bool(sys.argv[1:]))
