"""Independent six-part 20k/499/20k/(1k||2k||10k) and R1218 trial.

Continuous formulae below assume a real common sense node for the three
feedback returns. Each resistor has its own initial and change polarity.
Ground motion and independent duty stresses are explicit sweeps.
"""
import math
from itertools import product
from gain import choice, base, result, TINY, noise, bisect
from bleed import OILS, bisection

PLATE = (20000.,499.,20000.,1000.,2000.,10000.)
SIGNS = tuple(product((-1.,1.),repeat=6))
CAP = (0.20,0.35,1.,1.47,1.56)
SPEED = (0.5,1.,1.5)
DEF = 1.e-4


def resistances(parts):
    a,b,c,*d = parts
    return a,b,c,1./sum(1./v for v in d)


def transfer(parts):
    a,b,c,d = resistances(parts)
    return b/(a+b)*(1.+c/d)


def stressed(parts,fraction,signs):
    return tuple(v*(1.+s*k) for v,s,k in zip(parts,signs,fraction))


def check_legs(emit):
    assert resistances(PLATE)==choice
    rows=[]
    for k,wear in product((0.,60.,65.,85.,125.),(0.,1.)):
        # Test both temperature and introduced stress for each physical
        # part. Compare all 4096 pairings with the reduced four-leg bound.
        rel=tuple(k*2.e-6+wear*(.0005+.01/v) for v in PLATE)
        first=[stressed(PLATE,(DEF,)*6,s) for s in SIGNS]
        final=[(transfer(t)/transfer(p),t) for p,s in product(first,SIGNS)
               for t in (stressed(p,rel,s),)]
        drifts=[s for s,p in final]
        low=min(transfer(p) for _,p in final)
        high=max(transfer(p) for _,p in final)
        dlow=min(resistances(p)[3] for _,p in final)
        dhigh=max(resistances(p)[3] for _,p in final)
        assert 625.*(1.-DEF)*(1.-max(rel[3:]))-1.e-10 <= dlow < dhigh
        assert dhigh <= 625.*(1.+DEF)*(1.+max(rel[3:]))+1.e-10
        # Current at each feedback return follows its local admittance.
        # An open 10k leg alone already spans multiple gain tolerances.
        conduct=[1./d for d in PLATE[3:]]
        rows.append(dict(delta_K=k,wear=wear,trials=len(final),minimum=low,maximum=high,
            D_min_ohm=dlow,D_max_ohm=dhigh,channel_drift=min(drifts),
            channel_upper=max(drifts),relative_ppm=(max(drifts)/min(drifts)-1.)*1.e6,
            reduced_budget_ppm=result(choice,TINY,k,wear)['spare_ppm']))
    emit('six-resistors',rows)
    faults=[]
    for i,g in enumerate(conduct):
        altered=1./(sum(conduct)-g)
        gain=499./20499.*(1.+20000./altered)
        faults.append(dict(open_D_ohm=PLATE[3+i],share=g/sum(conduct),
            changed_D_ohm=altered,gain=gain,error_at_5V_mV=5.e3*(gain/transfer(PLATE)-1.),
            uncalibrated_ratio_loss_ppm=1.e6*(1.-gain/transfer(PLATE))))
    emit('six-leg-open',faults)


def paired(emit):
    rows=[]
    for aval in ('253','20k'):
        a,b=(12700.,1000.) if aval=='253' else (20000.,499.)
        for v,bleed,grade,low,offset in product(
                (5.10,5.25,5.30),(100000.,36500.,33200.,31600.,30100.,30000.,27400.),
                (.0125,.033,.05),(.998,.99),(0.,.050,.150)):
            # Positive reservoir and opposite R1218 ground motion.
            # Additional capacitive reversal for the empty upper leg trial.
            burst=1.e6*(v+offset)/(a*low)+1.
            steady=1.e6*(v+min(.05,offset))/((a+b)*low)+1.
            ballast=1.e6*(v+min(.05,offset))/(bleed*(1.-grade))
            cond=1./((a+b)*(2.-low))+1./(bleed*(1.+grade))
            rows.append(dict(network=aval,v=v,R1218_ohm=bleed,R1218_fraction=grade,lower_ratio=low,
                offset_V=offset,steady_uA=steady,step_uA=burst,R1218_uA=ballast,
                port_steady_spare_uA=433.-steady-ballast,port_step_spare_uA=433.-burst-ballast,
                input_steady_spare_uA=380.-steady,input_step_spare_uA=380.-burst,
                peak_mW=(v+min(.05,offset))*ballast*.001,passive_max_ohm=1./cond))
    emit('standby',rows)
    real=[r for r in rows if r['network']=='20k' and r['R1218_ohm']==33200. and
          r['R1218_fraction']==.0125 and r['v']==5.1]
    assert min(r['port_step_spare_uA'] for r in real)>0.
    assert any(r['port_step_spare_uA']<0 for r in rows if r['network']=='20k')
    # Exact R-C reservoir and pin trajectory with zero external load.
    # Highest paired resistances, initially at the 5.10 V equilibria.
    tail=[]
    for x,c,bleed,grade in product((base,choice),OILS,(100000.,36500.,33200.,31600.,30100.),(.0125,.05)):
        a,b=x[0]*1.01,x[1]*1.01
        gl=1./(bleed*(1.+grade))
        ga,gb=1./a,1./b
        local=1.56
        tau=local/(ga+gb)
        u=(ga+gl)/c+(ga+gb)/local
        d=(ga*gb+gl*(ga+gb))/(c*local)
        fast=.5*(u+math.sqrt(u*u-4*d))
        slow,tiny=fast/d,1./fast
        def oil(t):
            return 5.10*((slow-tau)*math.exp(-t/slow)+(tau-tiny)*math.exp(-t/tiny))/(slow-tiny)
        def reach(v):
            return bisection(0.,50.e6,lambda t:oil(t)<v)*.001
        assert abs(oil(0.)-5.10)<1.e-9 and slow>tau>tiny
        tail.append(dict(top_ohm=x[0],C_uF=c,R1218_ohm=bleed,R1218_fraction=grade,
            at_11ms_V=oil(11.e3),at_140ms_V=oil(140.e3),at_3s_V=oil(3.e6),
            to_4845_ms=reach(4.845),to_300mV_ms=reach(.30)))
    emit('residual',tail)


def dynamics(emit, arm=choice, table="six"):
    # Monotone step response of three distinct first-order sections.
    # Independent bounds at all vertices and at the extremes of real time.
    rows=[]
    for x,src,c,speed,sgr,sgf in product(
            (base,arm),(0.,10.),CAP,SPEED,(-1.,1.),(-1.,1.)):
        a,b,c0,d=x
        tau=(a+src)*b/(a+src+b)*c*(1.+.002*sgr)
        gain=1.+c0*(1.+.002*sgr)/(d*(1.-.002*sgr))
        op=gain/(2.*math.pi*.35*speed)
        adc=100.*.0047*(1.+.05*sgf)*(1.+.033*sgr)
        poles=tau,op,adc
        weights=[t**2/math.prod(t-q for q in poles if q!=t) for t in poles]
        assert abs(sum(weights)-1.) < 1.e-9
        slew=5.1/(.16*speed)
        def error(t):
            t=max(t-slew,0.)
            return 5.1*sum(a*math.exp(-t/q) for a,q in zip(weights,poles))
        exact=bisection(0.,1.e5,lambda t:error(t)<=.00025)
        upper=sum(poles)*math.log(3.*5.1/.00025)+slew
        assert error(upper)<=.00025 and exact<=upper
        def magnitude(freq):
            return math.prod(1./math.hypot(1.,t*2.e-6*math.pi*freq) for t in poles)
        # A linear source ramp leaves an output lag bounded by the mean
        # delay. Slew-limited charging is a separate adverse control.
        rows.append(dict(A_ohm=a,source_ohm=src,C_uF=c,speed=speed,
            resistor_sign=sgr,capacitor_sign=sgf,input_us=tau,loop_us=op,out_us=adc,
            gain10=magnitude(10.),gain200=magnitude(200.),gain1000=magnitude(1000.),
            delay200_ms=sum(math.atan(4.e-4*math.pi*q) for q in poles)*1.e3/(400.*math.pi),
            exact_ms=exact*.001,conservative_ms=upper*.001,
            residual_after_5ms_uV=1.e6*error(5.e3),residual_after_10ms_uV=1.e6*error(1.e4),
            full_swing_source_slew_V_ms=5.1*1.e3/tau))
    emit(table+"-dynamic",rows)
    assert max(r['conservative_ms'] for r in rows if r['A_ohm']==20000.)<10.
    # Compare independent capacitor extremes under arbitrary ramp timing.
    # For a source slope external to the ADC, mismatched pole delays
    # produce a residual ratio even at simultaneous sample times.
    lag=[]
    for src,skew,rate in product((0.,10.),(0.,1.,5.,10.,25.),(.01,.1,1.,15.055,100.)):
        r=[item for item in rows if item['A_ohm']==20000. and item['source_ohm']==src]
        delay=[(i['input_us']+i['loop_us']+i['out_us'])*.001 for i in r]
        dt=max(delay)-min(delay)+skew
        lag.append(dict(source_ohm=src,skew_ms=skew,rail_mV_ms=rate,
            effective_ms=dt,skew_mV=rate*dt,max_rail_mV_ms_for_1mV=1./dt,
            valid_1mV=rate*dt<=1.))
    emit(table+"-skew",lag)


def returns(emit, ratio=32.):
    """Extra differential and common ground motion, relative to U502.4.

    The X and Y columns use IN+ and REF respectively. For gB at the
    input divider, gD at the feedback return, and m=C/D,
    the term before finite gain is m*(gB-gD)+(1-gain)*gB. This is a
    second audit with the common gB term charged in full. Motion at the
    source and converter references must still fit their own budgets.
    """
    import ground
    ground_rows=[]
    for path in sorted(ground.P.glob('oil-ground-0.*.csv')):
        states=list(ground.responses(path))
        def key(state,model):
            return tuple(state[field] for field in ('cpu','logic','return_pad','source'))+(model,)
        start={key(state,state['model']):state for state in states if state['phase']=='acquire'}
        for label in ('floating','acquire','no-display'):
            worst={}
            for r in states:
                model=r['model'] if label=='acquire' or r['model']=='local' else 'system'
                origin={} if label=='floating' else start[key(r,model)]
                def mag(field):
                    return abs(r[field]-origin.get(field,0.))
                # Cap C/D for a combined ±0.2%, 1-gain at 0.21.
                # The gain bound covers ±.2% plus 106dB finite gain.
                m=ratio*1.002/.998
                ex=m*mag('exc_uV')+.21*mag('exc_B_uV')
                sx=m*mag('signed_uV')+.21*mag('signal_B_uV')
                # Use the loaded denominator after 10mV debit. A
                # .9457 endpoint also covers the unsigned ratio loss.
                pp=(sx+.9457*ex)/(.8*(4.90-.010)-ex*1.e-6)
                k=r['primary']
                if k not in worst or pp>worst[k]['upper_ppm']:
                    worst[k]=r|dict(start=label,upper_sig_uV=sx,upper_ref_uV=ex,
                                    upper_ppm=pp)
            assert len(worst)==2
            ground_rows.extend(worst.values())
    emit('six-ground',ground_rows)
    return ground_rows


def thermal(emit):
    ground_rows=returns(emit)
    totals=[]
    sigma=noise(choice,TINY,1000)['white_output_RMS_uV']
    m=32.*1.002/.998
    for label,chosen in product(('floating','acquire','no-display'),(True,False)):
        traces=[t for t in ground_rows if t['primary']==chosen and t['start']==label]
        assert len(traces)==4
        vs=max(t['upper_sig_uV'] for t in traces)
        vr=max(t['upper_ref_uV'] for t in traces)
        for delta,k,z in product((0.,2.,5.,10.,20.),(60,65,85,125),(0.,3.,6.)):
            q=.8*(4.90-.010)-(vr+delta*m)*1.e-6
            cost=(vs+delta*m+.9457*(vr+delta*m))/q
            def budget(c=k,w=0.,f=0.):
                return result(choice,TINY,c,aging=w,fnoise=z*sigma*1.e-6,extra=f,
                              quick=True)['spare_ppm']-cost
            spare=budget()
            # Clamp derived allowances to zero in failing rows. Report
            # the signed underlying margin independently.
            tol=1.e6*bisect(lambda e:budget(f=e),0.,.001) if spare>0 else 0.
            lift=spare*q/(m*(1.+.9457)+max(0.,spare)*m*1.e-6)
            totals.append(dict(start=label,primary=chosen,delta_K=k,additional_split_uV=delta,
                standard_deviations=z,signal_uV=vs,reference_uV=vr,stop_ppm=cost,
                spare_ppm=spare,per_leg_additional_ppm=tol,
                wear_spare_ppm=budget(w=1.),more_split_uV=lift,
                T_limit_K=bisect(lambda t:budget(c=t),0.,125.),
                if_copper_only_extra_mohm=tol*.001*499./(.00393*k)))
    emit('six-reserve',totals)
    fitted=[d for d in totals if d['primary'] and d['delta_K']==60 and
            d['start']=='floating' and d['additional_split_uV']==0 and d['standard_deviations']==3]
    assert len(fitted)==1 and 0 < fitted[0]['spare_ppm'] < 150
    assert all(t['wear_spare_ppm']<0 for t in totals)
    # Self-heating and series copper differences are independent from
    # the measured DUT temperature. Model a change in copper at 3930 ppm/K.
    rows=[]
    for voltage,contact,K in product((.30,4.90,5.10,5.25,5.30),(.0,.010,.025,.10),(60,125)):
        a,b,c,d=resistances(PLATE)
        vdiv=b*voltage/(a+b)
        vout=(1.+c/d)*vdiv
        drops=(voltage-vdiv,vdiv,vout-vdiv,vdiv,vdiv,vdiv)
        for tag,resistance,drop in zip('ABC123',PLATE,drops):
            rows.append(dict(input_V=voltage,leg=tag,nominal_ohm=resistance,
                path_ohm=contact,delta_K=K,voltage_V=drop,nominal_mW=1000*drop**2/resistance,
                ppm_per_added_mOhm=1.e3/resistance,
                ppm_at_copper_rise=1.e6*.00393*contact*K/resistance,
                mOhm_for_10ppm=1.e-2*resistance,
                C_per_W_for_1K=1.e9 if drop==0 else resistance/(drop**2)))
    emit('six-load',rows)
    return totals


def permitted(emit):
    from gain import lin,shutdown,short,series
    rows=[]
    for x in (base,short,series,choice):
        s=lin(x,TINY,125)
        for v,db,dc,ip,slew in product((5.10,5.30,5.55,12.),(.05,),(.0,.1),
                                        (1.,2.),(.30,5.86,100.)):
            # A/B low-side motion can differ from the capacitor return.
            # Full reversal is a pressure endpoint. For voltages with
            # positive DC headroom, do not presume a conducting clamp.
            a,b=x[0]*.99,x[1]*1.01
            limit=(v*b+db*a+ip*1.e-6*a*b)/(a+b)+dc
            negative=(-.05*b-db*a-ip*1.e-6*a*b)/(a+b)-dc
            possible=(.30-dc)+(.30-dc-db)*a/b-a*ip*1.e-6
            forced=1.e3*(v/a+db/(x[1]*.99)+ip*1.e-6)
            fbo=(5.55*x[3]*1.01+db*x[2]*.99)/(x[2]*.99+x[3]*1.01)
            fbo+=ip*1.e-6*(x[2]*.99)*(x[3]*1.01)/(x[2]*.99+x[3]*1.01)
            # Vout from independent amplifier condition across ±125K.
            # Match only the current at the AOL load-line endpoint.
            il=s['peak_ref_current_uA']
            rows.append(dict(A=x[0],C=x[2],D=x[3],max_source_V=v,
                B_shift_V=db,cap_jump_V=dc,positive_injection_uA=ip,
                positive_peak_V=limit,low_V=negative,high_spare_mV=1000*(.30-limit),
                low_spare_mV=1000*(negative+.30),admissible_source_V=possible,
                FB_peak_V=fbo,FB_spare_mV=1000*(.30-fbo),
                relative_slew_V_ms=slew,zero_knee_uA=1000*forced,
                clamp_if_conducting_mA=forced+1.56*slew,clamp_spare_mA=1.-forced-1.56*slew,
                active_feedback_uA=il,load_line_spare_uA=217.5-il,
                impedance_spare_ohm=.998*(x[2]+x[3])-10000.))
    emit('six-pads',rows)
    assert abs(shutdown(choice)['source_max_cap_return_V']-6.073174067)<1.e-8
