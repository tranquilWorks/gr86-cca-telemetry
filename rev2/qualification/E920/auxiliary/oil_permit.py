"""Independent U501 SHDN, FLT, UVLO and sensor controller sequencing.

TI TPS26600 SLVSDG2G pp 6–9,24,26. The programmed limits and the pin
swing during startup are separate. Keep the board and private regulator
returns distinct and do not infer a qualified FLT signal through POR.
"""
from itertools import product
from math import exp,expm1,log
from report import require

UPPER=27400.
LOWER=22600.
TEMP=((.0092,.0052),(.035,.0125),(.05,.025))


def high(v,r):
    return r[0]*v+r[1]


def ratio(a,b,ret,sink):
    # SHDN relative to RTN and rising input referred to the board.
    gain=b/(a+b)
    return gain,-gain*(ret+a*sink*1.e-6)


def stationary(emit):
    data=[]
    for (p,q),u,r,i,s,t in product(TEMP,(0.,.30,.40,1.,2.,3.9,4.1,4.9,5.1,5.5,9.),
                    (-.05,.05),(-20.,-10.,0.,10.,20.),(-1,1),(-1,1)):
        a=UPPER*(1.+p*s)
        b=LOWER*(1.+q*t)
        pin=high(u,ratio(a,b,r,i))
        peak=(u-r)/a
        draw=(u-r-pin)/a
        sink=(.4+r-u)/a+.4/b
        data.append(dict(top_pct=100*p,bottom_pct=100*q,R531=a,R532=b,Vreg=u,
                  RTN_V=r,leak_uA=i,relative_V=pin,absolute_V=pin+r,
                  enabled_mV=1000.*(min(pin,pin+r)-1.),
                  strict_low_mV=1000.*(.40-max(pin,pin+r)),
                  recommended_max_mV=1000.*(4.-max(pin,pin+r)),
                  absolute_min_mV=1000.*(.3+pin),regulated_uA=draw*1.e6,
                  seated_supply_min_mA=draw*1.e3,zero_pin_uA=peak*1.e6,
                  sink_at_400mV_uA=sink*1.e6,
                  R531_mW=1000.*a*draw**2,R532_mW=1000.*pin**2/b,
                  R531_short_mW=1000.*a*peak**2))
    emit('oil-divider',data)
    valid=[d for d in data if abs(d['leak_uA'])<=10. and d['Vreg']<=5.1]
    powered=[d for d in valid if d['Vreg']>=3.9]
    low=[d for d in valid if d['Vreg']<=.30]
    require(min(min(d['enabled_mV'],d['recommended_max_mV']) for d in powered)>0.
       and min(d['absolute_min_mV'] for d in valid)>0.
       and max(d['regulated_uA'] for d in valid)<112. and
       max(d['zero_pin_uA'] for d in valid)<200. and
       max(d['R531_short_mW'] for d in valid)<1.1 and
       min(d['sink_at_400mV_uA'] for d in low)>10. and
       min(d['strict_low_mV'] for d in low)>0.,'oil permit bias')
    require(any(d['absolute_min_mV']<0. or d['recommended_max_mV']<0. for d in data)
       and any(d['relative_V']<0. for d in low),'pressure or unpowered control')
    print('U501 selected permit',min(d['enabled_mV'] for d in powered),
      'mV +10uA sink at .3V',min(d['sink_at_400mV_uA']-10. for d in low),
      'uA, added steady',max(d['regulated_uA'] for d in valid),'uA')


def input_trips(emit):
    data=[]
    for top,(p,q),s,t,ret,sink,pin in product((24900.,26100.,27400.),TEMP,
                  (-1,1),(-1,1),(-.05,.05),(-.15,.15),(1.175,1.225)):
        a=top*(1.+p*s)
        b=10000.*(1.+q*t)
        r=ratio(a,b,ret,sink)
        ready=(pin-r[1])/r[0]
        oldoff=(1.08-r[1])/r[0]
        minimum=high(4.9,r)
        data.append(dict(top=top,trial_top=a,trial_lower=b,top_pct=100.*p,bottom_pct=100.*q,
            rise_V=pin,bias_uA=sink,RTN_V=ret,UVLO_min_V=minimum,
            min_both_V=min(minimum,minimum+ret),board_trip_V=ready,
            board_fall_possible_V=oldoff,fall_vs_3V9_mV=1000.*(oldoff-3.9),
            high_spare_mV=1000.*(min(minimum,minimum+ret)-pin),
            OD100mV=1000.*(min(minimum,minimum+ret)-pin-.10),
            V_for_OD100_V=ready+(.1-min(0.,ret))/r[0]))
    emit('oil-UVLO',data)
    old=[r for r in data if r['top']==27400. and r['top_pct']<=3.5+1.e-9]
    live=[r for r in data if r['top']==UPPER and r['top_pct']<=3.5+1.e-9]
    require(min(r['high_spare_mV'] for r in live)>0. and
          min(r['OD100mV'] for r in old)<0. and
          min(r['fall_vs_3V9_mV'] for r in data if r['top']==24900.)<0.,
          'actual UVLO, deglitch applicability or falling control')
    print("U501 minimum UV pin margin",min(d['high_spare_mV'] for d in live),
          "and delay overdrive",min(d['OD100mV'] for d in live))


def movement(emit):
    # First-order convolution for a pin loading the rising rail. Express
    # measured capacitance in pF inclusive of the IC, trace and fixture.
    # Delay includes no credit for the internal SHDN pull-up.
    data=[]
    for (p,q),s,t,ret,sink,cap,rate in product(TEMP,(-1,1),(-1,1),(-.05,.05),
                 (-10.,10.),(2.,25.,50.,100.,250.,1000.),(.25,1.,5.,25.,250.,5000.)):
        a=UPPER*(1.+p*s)
        b=LOWER*(1.+q*t)
        z=a*b/(a+b)
        r=ratio(a,b,ret,sink)
        tau=z*cap*1.e-6
        def overlay(delta):
            dt=delta*1000./rate
            return rate*.001*tau*(1.-exp(-dt/tau))*r[0]
        def voltage(u):
            return high(u,r)-overlay(u)
        lo,hi=0.,5.1
        limit=max(1.,1.-ret)
        for _ in range(48):
            point=.5*(lo+hi)
            if voltage(point)<limit:lo=point
            else:hi=point
        minimum=voltage(3.9)+min(ret,0.)
        off=high(.30,r)+overlay(4.8)+max(ret,0.)
        # A full step to the end condition is a slower upper delay
        # bound than a finite transition with the same final endpoint.
        start=high(5.10,r)+max(ret,0.)
        end=high(.30,r)+max(ret,0.)
        settle=tau*log((start-end)/(.4-end))
        data.append(dict(top_pct=100.*p,bottom_pct=100.*q,R531=a,R532=b,
            C_pF=cap,rise_fall_V_ms=rate,RTN_V=ret,leak_uA=sink,tau_us=tau,
            Vreg_at_1V=hi,enabled_before_POR=minimum>=1.,at_3V9_mV=(minimum-1.)*1000.,
            off_300_mV=off*1000.,off_at_300=off<=.4,full_step_low_us=settle,
            U501_us_at_POR=max(0.,(3.90-hi)*1000./rate)))
    emit('oil-slew',data)
    fit=[q for q in data if q['C_pF']<=100. and q['rise_fall_V_ms']<=25.]
    require(min(r['at_3V9_mV'] for r in fit)>0. and max(r['off_300_mV'] for r in fit)<400. and
        max(r['full_step_low_us'] for r in fit)<5. and
        any(not r['enabled_before_POR'] for r in data) and
        any(not r['off_at_300'] for r in data),'permit slew or near step')
    print('Independent U501 permit at 3V9, mV',min(r['at_3V9_mV'] for r in fit),
          'at .3 max mV',max(r['off_300_mV'] for r in fit),
          'full step low us',max(r['full_step_low_us'] for r in fit))


def fault(emit):
    data=[]
    # The datasheet 160 ohm test spans a functioning eFuse. Give it no
    # credit for VIN below PORF. A floating FLT can give a false "good".
    for v,ea,offset,i,fet,cap in product((0.,1.60,3.,3.11605,3.46),(.033,.05),
                 (-.05,.05),(-10.,-2.,2.,10.),(160.,500.,2000.,5000.),(25.,100.,250.)):
        supply=max(0.,v+.03)
        high=v-.03-.0000002*10000.*(1.+ea)-i*.01*(1.+ea)
        low=(supply/(10000.*(1.-ea))+offset/fet-i*1.e-6)/(1./(10000.*(1.-ea))+1./fet)
        tau=cap*10000.*(1.+ea)*1.e-6
        threshold=.75*(v+.03)+.03
        data.append(dict(V3=v,drift=ea,RTN_V=offset,user_uA=i,rd_ohm=fet,cap_pF=cap,
                   minimum_high_V=high,maximum_low_V=low,above_75_mV=1000.*(high-threshold),
                   below_25_mV=1000.*(.25*(v-.03)-.03-low),
                   high_to_threshold_us=tau*log((high+.05)/(high-threshold)) if high>threshold else '',
                   FLT_peak_to_low_uA=1.e6*(supply+.05)/(10000.*(1.-ea)),
                   FLT_steady_sink_uA=1.e6*(low-offset)/fet,
                   R506_peak_mW=1000.*(supply+.05)**2/(10000.*(1.-ea)),
                   unpowered_pull_uA=1.e6*supply/(10000.*(1.-ea)),
                   plus3_unpowered_uA=.2,release_permitted=False))
    emit("oil-FLT",data)
    live=[d for d in data if d['V3']>=3. and d['rd_ohm']==160. and d['cap_pF']<=100.]
    require(min(min(d['above_75_mV'],d['below_25_mV']) for d in live)>0. and
        max(float(d['high_to_threshold_us']) for d in live)<3. and
        max(d['FLT_peak_to_low_uA'] for d in live)<400. and
        any(d['below_25_mV']<0. for d in data if d['V3']>=3.),'FLT load or stuck sink')
    print('FLT high/low spare mV',min(q['above_75_mV'] for q in live),min(q['below_25_mV'] for q in live),
       'load uA',max(q['FLT_peak_to_low_uA'] for q in live))


def shutdown(emit):
    # R1409 is upstream of the eFuse, so it cannot be relied on to
    # discharge OIL_5V. The explicit 300 us actuation and 11 ms armed
    # dwell are both required. Also score 11 ms from the trip, no
    # dwell credit and total loss of the Q1402 drive.
    data=[]
    for c,r,late,back,duration,ff in product((
               49.528,101.,172.224,172.8012,200.,470.),(18.4,22.5,1.e9),
               (0.,282.3,300.),(0.,11.,100.,500.,5000.,100000.),
               (0.,1000.,10700.,11000.,11700.,12000.,140000.),(.2068,.2332)):
        # Put every coulomb stored on C1409 back at the very end and
        # omit divider, IC and sensor consumption. This is a rail
        # upper bound rather than a prediction of the signed FB voltage.
        seed=5.10
        eps=ff*seed/c
        bias=r*back*1.e-6
        tail=seed*exp(-duration/(r*c))+bias*(-expm1(-duration/(r*c)))+eps
        def to_limit(limit):
            if limit<=bias+eps:return ''
            return r*c*log((seed-bias)/(limit-bias-eps))
        trip=to_limit(3.72)
        low=to_limit(.35)
        hard=to_limit(.30)
        permit=(tail+.05)*22600.*1.025/(27400.*.95+22600.*1.025)
        # Independent 10 uA reverse and adverse RTN, including PCB.
        leak=10.e-6*27400.*1.05*22600.*1.025/(27400.*1.05+22600.*1.025)
        data.append(dict(C_uF=c,total_R=r,delay_us=late,positive_uA=back,active_us=duration,
             C1409_uF=ff,terminal_us=late+duration,upper_V=tail,residual_mV=(.35-tail)*1000.,
             time_to_3V72_us=trip,time_to_350mV_us=low,time_to_300mV_us=hard,
             SHDNrelative_V=permit+leak,remaining_before_12ms_us=12000.-late-duration,
             duty_supported=r<=22.5 and c<=172.8012 and back<=100. and duration>=11000.))
    emit('oil-stop',data)
    selected=[r for r in data if r['duty_supported'] and r['active_us']==11000.]
    # No 0.30 V assertion is inferred from the looser 0.35 V restart
    # window. A separate hold or measurement must establish the pin.
    require(min(r['residual_mV'] for r in selected)>0. and
       min(r['remaining_before_12ms_us'] for r in selected)>=700. and
       max(r['SHDNrelative_V'] for r in selected)<.40 and
       any(r['upper_V']>.30 for r in selected) and
       any(r['residual_mV']<0. for r in data if r['total_R']>22.5 and r['active_us']==140000.) and
       any(r['residual_mV']<0. for r in data if r['C_uF']==470.),'sensor active discharge')
    print('Oil input bleed, 11ms measured dwell, peak V',max(r['upper_V'] for r in selected),
          'SHDN to RTN',max(r['SHDNrelative_V'] for r in selected))


def pg(emit):
    # Every historical 19.6 uA and 250 pF control is retained, even
    # with the physical U501.7 branch removed. Prior SHDN at .4 V
    # could itself *source* 10 uA and load an asserted PG sink.
    data=[]
    for v,tilt,pull,leak,base,extra,c_pin in product((3.,3.11605,3.46),
                   (.0,.02,.05),(.033,.05),(.75,13.,18.85,19.6,40.,100.),
                   (125.,180.,250.,500.),(-10.,0.,10.),(0.,10.,25.)):
        if (c_pin==0.)!=(extra==0.):continue
        g=.5*tilt
        vhi=v+tilt
        vlo=v-tilt
        r=4700.*(1.+pull)
        rb=22600.*.9875
        pin=(vlo/r-(leak+extra)*1.e-6)/(1./r+1./rb)
        mcu=pin-1033.*(leak+extra)*1.e-6
        low_current=vhi/(4700.*(1.-pull))+(leak-extra)*1.e-6
        sink=1.e-3-low_current
        cap=(base+c_pin)*1.e-6
        need=vhi*2.32/3.+g
        tau=cap/(1./r+1./rb)
        data.append(dict(V3=v,opposing_V=tilt,PR_drift=pull,PG_base_uA=leak,
              surplus_SHDN_uA=extra,total_pF=base+c_pin,nominal_pF=base,
              active=extra==0. and leak<=19.6 and base<=250. and pull==.033 and tilt<=.02,
              peak_sink_uA=low_current*1.e6,spare_to_1mA_uA=sink*1.e6,
              slow_release_us=tau*log(pin/(pin-need)) if pin>need else '',
              assumed_1mA_fall_us=cap*(vhi-.45)/sink if sink>0. else '',
              minimum_PG=pin,GPIO48_spare_mV=1000.*(mcu-.75*vhi-g),
              high_spare_mV=1000.*(pin-need)))
    emit('oil-PG',data)
    val=[r for r in data if r['active']]
    require(min(min(q[k] for k in ('spare_to_1mA_uA','GPIO48_spare_mV','high_spare_mV'))
                for q in val)>0. and
        any(q['high_spare_mV']<0. for q in data if q['surplus_SHDN_uA']>0.) and
        any(q['assumed_1mA_fall_us']>2.2 for q in val),'PG, retained low-current timing control')
    print('PG pressure 1mA comparator-only µs',max(q['assumed_1mA_fall_us'] for q in val),
          'retained high spare mV',min(q['high_spare_mV'] for q in val))


def startup(emit):
    # Retain the independent earlier assembly without changing one
    # coefficient or the representative load and trip combinations.
    from report import HERE
    from hashlib import sha256
    f=HERE/"controls"/"oil-start-252-HOLD.csv"
    require(sha256(f.read_bytes()).hexdigest()=="0f260b9d3e08a3628fcf112fb1b6f575da922f7755910e3489508e6b09fc1c17","old oil launch cases")
    ranges=((13.3,.0025),(14.,.0025),(14.,.0035),(14.3,.0025),(14.3,.0035))
    # Independent cold sensor-rail challenge, including C502 above its
    # former 0.1uF ceiling and the full short-circuit R531 burden.
    # U1401's measured internal reference ramp is required, not inferred
    # from a nominal IC delay. No credit for U501 dV/dt blanking.
    rows=[]
    for (trim,spread),c,cf,ramp,high_sign,low_sign,eff,trip in product(ranges,(172.224,172.8012,173.,200.),
          (.2068,.2332), (100.,200.,400.,850.,1600.),(-1,1),(-1,1),
          (.65,.70,.80),(0.,3.90,4.10,4.189,4.292)):
        high=5350.*(1.+high_sign*spread)
        low=(1000.+trim)*(1.+low_sign*spread)
        final=.808*(1.+high/low)
        slope=.808/ramp
        t=high*cf
        current=.00085+.00020+.808/low
        finish=.808+high/low*slope*(ramp+t*expm1(-ramp/t))
        rate=slope*(1.-high/low*expm1(-ramp/t))
        # Positive curvature up to the knee, then a concave quadratic
        # in voltage. Evaluate both sides of the added 85 mA load step.
        before=finish*(rate*c+current+(.085 if finish>=trip else 0.))
        def after(load):
            vertex=.5*(final+(load+current)*t/c)
            v=max(finish,trip if load else 0.,min(final,vertex))
            return max(0.,v*((final-v)*c/t+load+current))
        duty=max(before,after(0.),after(.085))
        peak=.005+duty/(eff*4.65)
        rows.append(dict(C_uF=c,C1409_uF=cf,T_us=ramp,R1404=trim,spread=spread,top_sign=high_sign,bottom_sign=low_sign,efficiency=eff,
             port_step_V=trip,port_mA=85,pre_mA=current*1000.,V_at_T=finish,
             slope_V_ms=1000.*rate,pre_W=before,open_W=after(0.),active_W=after(.085),
             upper_U1401_A=peak,spare_mA=1000.*(.48-peak),
             service=trim==14.3 and spread==.0025 and c<=173. and ramp>=400. and eff>=.70))
    emit("oil-start",rows)
    val=[q for q in rows if q['service']]
    require(min(q['spare_mA'] for q in val)>0. and
            any(q['spare_mA']<0. for q in rows),'sensor cold limit or controls')
    require(all(q['spare_mA']>0. for q in rows if q['C_uF']<=173. and
          q['T_us']>=400. and q['efficiency']>=.70),"trim and larger drift corners")
    print('U1401 cold total peak A',max(q['upper_U1401_A'] for q in val),
          'retained pressure misses',sum(q['spare_mA']<=0. for q in rows))


def analog(emit):
    # Keep the 255 U502.3/.5 control with 12.7k/1k dividers and a
    # 1uF filter at the pin. Bound displacement separately from divider
    # current. Use the stricter 1mA table on SBOS351E p5. The 10mA
    # overload discussion cannot replace a pin-current qualification.
    seq=[]
    for peak,off,drift,cap in product((0.,4.75,5.1,5.25,5.5,9.,12.,16.),
                       (-.05,.05),(.005,.01),(.35,1.,1.56)):
        top=12700.*(1.-drift)
        low=1000.*(1.+drift)
        head=(peak+off)*low/(top+low)
        steady=(peak+off)*1.e6/top
        seq.append(dict(sensor_V=peak,return_V=off,drift=drift,C_uF=cap,
                  input_V=head,minimum_CM_mV=1000.*(head+.1),
                  maximum_CM_mV=1000.*(1.8+.1-head),fully_off_no_clamp_mV=1000.*(.3-head),
                  short_current_uA=steady,max_charge_nC=max(0.,head)*cap*1000.,
                  charge_to_300mV_nC=max(0.,head-.30)*cap*1000.,
                  allowed_V_ms=(1.-.001*steady)/cap))
    emit('oil-inputs',seq)
    norm=[r for r in seq if r['sensor_V']<=5.25]
    require(min(min(q['minimum_CM_mV'],q['maximum_CM_mV']) for q in norm)>0. and
         min(r['allowed_V_ms'] for r in norm)>.30 and
         min(q['fully_off_no_clamp_mV'] for q in norm)<0. and
         max(q['short_current_uA'] for q in seq)>1000.,'OPA clamp controls')
    data=[]
    # A falling-supply clamp may conduct while its own source is
    # actively discharging. Model stiff independent taps held at 5.3V,
    # worst R ratio, plus the charge stored at the input. Currents are
    # one pin at a time. The slope is local to U502.8 against U502.4.
    for c,v,vd,rate,r in product((.35,1.,1.56),(5.15,5.30),(.0,.20,.30,.40,.55),
               (.01,.10,.20,.30,.35,.50,1.,5.86,25.,100.,200.,1000.,10000.),
               (0.,220.,470.,1000.)):
        top=12700.*.99
        low=1000.*1.01
        start=v*low/(low+top)
        head=max(0.,start-vd)
        re=low*top/(low+top)
        window=head/rate*1000.
        if head==0.:
            load=0.
        elif r==0.:
            # Ideal fixed diode drop. Any finite diode resistance
            # slows the decay. Keep the zero-drop pressure as well.
            load=1000.*(rate*c+1000.*head/re)
        else:
            # Compare uninstalled series resistance in the amplifier
            # leg only. Solve C*dV/dt=Iin-(V-Vs-Vd)/R during contact.
            tau=c*r*re/(r+re)
            beta=r/(r+re)
            diff=rate*.001*(window*beta+(1.-beta)*tau*(-expm1(-window/tau)))
            load=diff/r*1.e6
        data.append(dict(C_uF=c,external_V=v,assumed_diode_V=vd,local_fall_V_ms=rate,
                  proposed_series_ohm=r,aperture_us=window,pin_start_V=start,
                  peak_uA=load,two_pins_uA=2.*load,abs_spare_uA=1000.-load,
                  cap_slope_uA=rate*c*1000.,active=r==0. and rate<=.30))
    emit('oil-clamp',data)
    require(min(q['abs_spare_uA'] for q in data if q['active'])>0. and
          any(q['abs_spare_uA']<0. for q in data if q['proposed_series_ohm']==0. and
             q['local_fall_V_ms']==100. and q['assumed_diode_V']==.30) and
          min(q['abs_spare_uA'] for q in data if q['proposed_series_ohm']==1000.)>0.,
          'OPA terminal slope or hard short')
    print('U502 input current headroom uA at .30V/ms',
         min(q['abs_spare_uA'] for q in data if q['active']),
         'min zero-V diode slew boundary',min(q['allowed_V_ms'] for q in norm))

    # First bound the slow terminal slope after current redistribution
    # at X and the 1-ohm analog feed. Then independently debit an abrupt
    # analog source short. Terminal current is a scope gate, not a
    # guaranteed regulator draw below 0.4V.
    caps=[]
    for bank,i,ra,local in product((169.2,175.85,250.),(.1,1.,10.,25.,50.,60.,100.,930.),
                                   (.95,1.05),(2.135,6.1,9.516)):
        # On a local X short the peak near .40V is R906 limited. The
        # actual diode may still be off. No credit for forward voltage.
        fast=.4*1000./(ra*local)
        caps.append(dict(coupled_P_uF=bank,tail_mA=i,R906=ra,C_analog_uF=local,
               redistributed_V_ms=i/bank,room_V_ms=.30-i/bank,
               zero_drop_guard_uA=1000.-(5.3/12573.+1.56*i/(1000.*bank))*1.e6,
               X_short_from400_V_ms=fast,analog_only_mA_at_300=local*.30,
               allowed_step_mA=.30*local,
               short_peak_room_uA=1000.-(5.3/12573.+1.56*fast*.001)*1.e6))
    emit('oil-tail',caps)
    require(min(q['room_V_ms'] for q in caps if q['tail_mA']<=50.)>0. and
          all(q['short_peak_room_uA']<0. for q in caps) and
          any(q['zero_drop_guard_uA']<0. for q in caps if q['tail_mA']==100.),
          'terminal redistribution and short controls')


def residual(emit):
    # Include the four local connector caps. Hold prior 10+10 uF
    # controls and the no-port-cap pilot alongside the selected bank.
    # Ignore external loads unless guaranteed. A charged port alone
    # cannot prove that the sensor regulator or ADC is operational.
    rows=[]
    for fg,poly,k,wire,source,load in product(
         (("previous",34.71),("unbypassed",14.71),("four-local",18.71),("256",18.71)),
         (.64,1.2,1.44,1.56,1.716),(.2,.35,1.10*1.15*1.02,1.47,1.56),
         (0.,100.),(0.,11.,100.,500.),(0.,1.,75.)):
        title,mlcc=fg
        cap=poly*100.+k*mlcc+wire
        # Give no credit for discharge of oil-filter charge via the
        # amplifier or R1217. Put the full 1.56 uF initial charge
        # above the rail. R1218 is an independent discharge path.
        res=1./(1./(100000.*1.05)+1./((20499. if title=="256" else 13700.)*1.01+.025))
        equilibrium=res*(source*.001-load)*.001
        v0=5.1*(1.+1.56/cap)
        tau=res*cap*.001
        def rail(t):
            return min(v0,max(0.,equilibrium+(v0-equilibrium)*exp(-t/tau)))
        def delay(v):
            return tau*log((v0-equilibrium)/(v-equilibrium)) if v>equilibrium else ""
        rows.append(dict(revision=title,poly=poly,ceramic=k,external_uF=wire,
            total_uF=cap,reverse_in_uA=source,sensor_mA=load,
            decay_mS=tau,upper_start_V=v0,after_50ms_V=rail(50.),after_140ms_V=rail(140.),
            after_250ms_V=rail(250.),after_3s_V=rail(3000.),
            interval_4V845_ms=delay(4.845),interval_300mV_ms=delay(.30),
            measured_voltage_is_enable_evidence=False))
    emit("oil-retention",rows)
    require(any(r["after_140ms_V"]>4.845 for r in rows if
         r["revision"]=="256" and r["reverse_in_uA"]==r["sensor_mA"]==0. and
         r["poly"]<=1.44 and r["ceramic"]<=1.30) and
         any(r["after_50ms_V"]==0. for r in rows if r["sensor_mA"]==75.),
         "oil heated/cold external shutdown controls")


def origin(emit):
    # Check the milestone from F1, including a full 0-to-VIN ramp
    # after the 100mV observation and explicit additional pad flight.
    # No SPI boot-credit overlap except actual concurrent startup.
    rows=[]
    for part,loss,delay,f1,tap in product((9.4,11.2,14.7,18.4,19.,22.,47.),
                                 (.0,.25,1.),(1.,1.2,1.3,2.),(150.,250.),(0.,10.,100.)):
        t154=10.03426051+10.+4.46642144*31.41125+1.006+560.+.500
        ramp=f1+t154+14.78+5.+28.010+.020+10.
        start=max(930.,ramp)+tap
        blank=(.25+14.5*part)*delay
        slew=23.75*(4.-loss)/part
        settle=max(1.4,.875+20.*part)*delay
        finish=start+blank+5150./slew+settle
        measured=max(2000.,finish)+180.+.003
        rows.append(dict(c_dVdT_uF=part,loss_uA=loss,coefficient=delay,
          F1_to_5V_ms=f1,to_RUN_ms=f1+t154,to_sensor_ms=ramp,extra_UVLO_ms=tap,
          blank_ms=blank,slew_V_s=slew,FLT_filter_ms=settle,ready_ms=finish,
          valid_ms=measured,spare_ms=3000.-measured,
          bounded=part<=18.4 and loss<=.25 and delay<=1.2 and f1==150. and tap<=10.))
    emit("oil-origin",rows)
    valid=[q for q in rows if q['bounded']]
    require(max(r['to_sensor_ms'] for r in valid)<930. and
        min(q['spare_ms'] for q in valid)>0. and
        any(q['spare_ms']<0. for q in rows if q['c_dVdT_uF']==18.4 and q['loss_uA']==.25
          and q['coefficient']==1.2 and q['extra_UVLO_ms']==100.) and
        all(q['spare_ms']<0. for q in rows if q['c_dVdT_uF']==47.),
        'oil qualification time or omitted delay')
    print('F1 to sensor ms',valid[0]['to_sensor_ms'],'guarded first telemetry ms',
           max(r['valid_ms'] for r in valid))


def verify(emit,spice,write):
    for test in (stationary,input_trips,movement,fault,shutdown,pg,analog,startup,
                residual,origin):
        test(emit)
    from oil_active import verify as installed
    installed(emit)
    from oil_launch import verify as launch
    launch(emit)
    from oil_terminal import verify as pins
    pins(emit,spice,write)
    from oil_decay import assess,correlate
    from oil_ratio import verify as ratio_study
    assess(emit)
    correlate(emit,spice,write)
    ratio_study(emit)
