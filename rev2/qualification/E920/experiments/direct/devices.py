"""Independent counterfactuals. All quantities SI internally unless named."""
from itertools import product
from math import exp, log, sqrt

LOW, HIGH = 4.905, 5.095
C = 172.802e-6
LOAD = 0.085
LIMIT = 0.480
SS = 10e-3


def ports(rows, steps):
    """First-principles DC at 75 mA only, separate 256 dynamic transfer costs."""
    dx = {(r['case'],r['pin']):float(r['transfer_mOhm'])*.001
          for r in rows if r['pin']==r['other']}
    picked = [r for r in steps if r['design']=='True']
    assert len(rows)==1440 and len(picked)==216
    assert all(r['within']=='True' and r['with_5mV_reserve']=='True' for r in picked)
    result=[]
    for case,n in product(('nominal','fine','thin'),range(701,705)):
        j=f'J{n}'
        rs,re,ro,rg=[dx[case,p] for p in ('U501.1','R507.1',j+'.1',j+'.2')]
        group = [q for q in picked if q['geometry']==case and q['port']==j]
        assert len(group)==(46 if case=='fine' else 4)
        # Both DC corners use the same resistance polarity. Step stimuli and
        # output tolerance consume separate terms, never a sum of extrema
        # which already contain the same transient.
        sag=max(float(q['DC_V'])-float(q['low_V']) for q in group if q['sign']=='-1')
        bump=max(float(q['high_V'])-float(q['DC_V']) for q in group if q['sign']=='1')
        final=max(float(q['DC_V'])-float(q['final_V']) for q in group if q['sign']=='-1')
        for fet in (0,.001,.080,.100,.150,.160,.210,.250):
            r=rs+re+ro+rg+.0207+fet
            loss=r*.075
            result.append(dict(copper=case,port=j,SR_mOhm=rs*1e3,EF_mOhm=re*1e3,
                outlet_mOhm=ro*1e3,return_mOhm=rg*1e3,U501_mOhm=fet*1e3,
                R507_mOhm=20.7,DC_75_mV=loss*1e3,no_SR_mV=(loss-.075*rs)*1e3,
                pfm_max_U501_mOhm=1e3*((HIGH*1.205/1.246-LOW)/.075-r+fet),
                cot_max_U501_mOhm=1e3*((HIGH*1.205/1.241-LOW)/.075-r+fet),
                issued_final_mV=final*1e3 if fet==.25 else '',
                issued_step_mV=sag*1e3 if fet==.25 else '',
                issued_release_mV=bump*1e3 if fet==.001 else ''))
    return result


def windows(rows):
    worst = [r for r in rows if r['U501_mOhm']==250]
    low=max(r['issued_step_mV'] for r in worst)*.001
    hi=max(r['issued_release_mV'] for r in rows if r['U501_mOhm']==1)*.001
    assert abs(low-.05317313)<1e-7 and abs(hi-.010479)<1e-7
    # A deliberately generous high-end credit. Standing 0.85mA and
    # another 2mA both see the full end-to-end resistance, though some
    # draw may be local. Apply the same standing terms to each load.
    ir=max(r['DC_75_mV'] for r in worst)*.001
    standing=ir*.00285/.075
    return {
        'paired standing':(ir+standing,-standing),
        'ideal terminals':(0,0),
        'nominal DC':(max(r['DC_75_mV'] for r in worst if r['copper']=='nominal')*.001,0),
        'hot DC':(max(r['DC_75_mV'] for r in worst)*.001,0),
        'hot DC free trunk':(max(r['no_SR_mV'] for r in worst)*.001,0),
        'hot DC lower switch':(max(r['DC_75_mV'] for r in rows if r['U501_mOhm']==100)*.001,0),
        '256 dynamic cost':(low,hi),
    }


def gain_bounds(tests):
    # For each variant enclose both independent R endpoints. Solve directly
    # for the interval of nominal TOP values, including the sign of FB bias.
    # COT examples use a valley comparator with 20mV p-p at FB.
    for name,(sag,bump) in tests.items():
        for mode,upper in (('PFM',1.246),('COT silent',1.241),('COT series',1.261)):
            for drift,bias in ((0,0),(.00085,100e-9),(.00235,100e-9)):
                b=10000.
                slope_lo=(1-drift)*(1.205/(b*(1+drift))-bias)
                slope_hi=(1+drift)*(upper/(b*(1-drift))+bias)
                rmin=(LOW+sag-1.205)/slope_lo
                rmax=(HIGH-bump-upper)/slope_hi
                # Equal minimum spare at high and low limits.
                best=(HIGH-bump-upper+LOW+sag-1.205)/(slope_hi+slope_lo)
                worst_low=1.205+best*slope_lo-sag
                worst_high=upper+best*slope_hi+bump
                assert abs(worst_low+worst_high-10)<1e-10
                yield dict(mode=mode,transfer=name,drift_ppm=drift*1e6,
                    bias_nA=bias*1e9,low_cost_mV=sag*1e3,high_cost_mV=bump*1e3,
                    max_low_cost_mV=(1.205+slope_lo*rmax-LOW)*1e3,
                    at_10k_min_top_R=rmin,max_top_R=rmax,maximin_top_R=best,
                    min_outlet_V=worst_low,max_outlet_V=worst_high,
                    spare_mV=(worst_low-LOW)*1e3)


def alternatives(tests, loads):
    # Fixed options and the conditional 2.5V tracker design. The max
    # tracker offset + bias are extrapolations. They do not certify gain >1.
    standing=max(float(d['sensor_A']) for d in loads if d['design']=='True')
    assert abs(standing-.0818770987)<1e-9
    for name,(sag,bump) in tests.items():
        for tag,drift,age in (
            ('LM5165X',0,0),('TPS7B8250',0,0),('tracker',.00085,500),
            ('tracker',.00235,2000),('tracker',.0125,2000)):
            fb=0
            if tag=='tracker':
                # X between 4.65 and 5.10. Use full 2.55 to 5.10 line
                # change and an independent 100uA source load.
                er=(500+6*165+15*2.55+30*.1+age)*1e-6
                rt,rb=4990+49.9,4990
                e=[]
                for s in (-1,1):
                    a,b=rt*(1+s*drift),rb*(1-s*drift)
                    vfb=2.5*(1+s*er)+s*.004
                    i=vfb/b+s*.5e-6
                    fb=max(fb,i)
                    e.append(vfb+i*a)
                a,b=e
            else:
                a,b=(4.9,5.1) if tag=='LM5165X' else (4.925,5.075)
            yield dict(mode=tag,transfer=name,arm_ppm=drift*1e6,ref_age_ppm=age,
                DC_min_V=a,DC_max_V=b,outlet_min_V=a-sag,outlet_max_V=b+bump,
                spare_mV=1e3*min(a-sag-LOW,HIGH-b-bump),FB_uA=fb*1e6,
                standing_spare_mA=(LOAD-standing-fb)*1e3)


def charge():
    # Rating-only lower bounds on charge time. Linear ramp assumes the
    # same CSS slope through 3.9V. Allow constant pre-load including
    # feedback. Use the positive-part integral for nonzero warm bias.
    for v0,mode,tier,ilim in product((0,.350),('PFM','COT','linear'),('low','full'),(0,1)):
        if mode=='linear' and tier=='low':continue
        cap={'PFM':.100,'COT':.150,'linear':.150}[mode]
        if tier=='low':
            # PFM at 24.9k is 75mA. COT uses a conditional ceiling at
            # 16V, 123.2uH and 230k, minimum 155mA current threshold.
            ripple=HIGH*(1-HIGH/16)/(230000*123.2e-6)
            cap=.075 if mode=='PFM' else min(.150,.155-ripple/2)
        first=.002070+(.00052 if mode=='linear' else .00013)
        tag='deferred load' if not ilim else '85mA from 3.90V'
        last=LOAD if ilim else first
        if last<cap:
            tmin=C*((3.90-v0)/(cap-first)+(HIGH-3.90)/(cap-last))
            # An externally programmed linear ramp from zero still has a
            # catch delay on prebias and requires the full slope current.
            tlin=C*HIGH/(cap-max(first,last))
        else:
            tmin=tlin=None
        cap_at10=cap-C*HIGH/SS
        q=C*(HIGH-v0)
        yield dict(mode=mode,level=tier,load=tag,prebias_V=v0,
            charging_cap_mA=cap*1e3,first_mA=first*1e3,last_mA=last*1e3,
            stored_uC=q*1e6,fastest_ms=1e3*tmin if tmin else 'overload',
            to_10ms_us=(SS-tmin)*1e6 if tmin else '',
            linear_ramp_min_ms=1e3*tlin if tlin else 'overload',
            max_other_at_10ms_mA=cap_at10*1e3,late_10ms_guard_mA=(cap_at10-last)*1e3,
            css_nominal_min_nF=8.1*tlin*1e3 if tlin and mode!='linear' else '',
            fastest_85_from_0_ms=1e3*q/(cap-LOAD) if cap>LOAD else 'overload')


def ramp():
    # Eq. 8 is typical. Cross an explicit oscillator-current sensitivity
    # with the installed 2% C0G example. Preserve the 900us control.
    for cn,i,c in product((0,56,62,68,75,82,110,470),(8,10,12),(.98,1.02)):
        if cn==0 and (i!=10 or c!=.98):continue
        t=cn*c/8.1*(10/i) if cn else .9
        rate=HIGH/t
        displacement=C*1e6*rate
        yield dict(Css_nF=cn,I_uA=i,cap_scale=c if cn else '',ms=t,
            to_10ms_us=1e3*(10-t),dV_ms=rate,displacement_mA=displacement,
            low_PFM_mA=100-displacement-2.20,low_COT_mA=150-displacement-2.20,
            late_PFM_mA=100-displacement-85,late_COT_mA=150-displacement-85)


def switching():
    # Current overshoot at Vout=0 using peak per cycle as an intentionally
    # conservative upper input-current proxy. Distinguish a zero start from
    # a still-positive valley at turn-on, especially during a short.
    for vin,L,delay,level in product((6,8,10,12,16,24,38.9,65),(123.2,176,220,264),
                                     (100,300,1000),('ground','24k9')):
        imin,imax=(.220,.264) if level=='ground' else (.155,.205)
        slope=vin/L  # A/us, independent of FET losses
        i0=max(imax+slope*delay/1000,slope*.180)
        # Stress one higher valley at the threshold and a 180ns blind
        # interval in addition to comparator delay. No bound on blanking.
        high=imax+slope*(.180+delay/1000)
        f=230000
        di=HIGH*(1-HIGH/vin)/(f*L*1e-6)
        il=LOAD+di/2
        yield dict(VIN_V=vin,L_uH=L,delay_ns=delay,ILIM=level,
            current_min_mA=imin*1e3,current_max_mA=imax*1e3,
            zero_mA=i0*1e3,zero_to480_mA=(LIMIT-i0)*1e3,
            blind_mA=high*1e3,blind_to480_mA=(LIMIT-high)*1e3,
            total_delay_to480_ns=(LIMIT-imax)/slope*1000,
            min_on_duty=f*180e-9,ideal_on_ns=HIGH/vin/f*1e9,
            cot_pp_mA=di*1e3,cot_85_peak_mA=il*1e3,
            cot_room_mA=(imin-il)*1e3,cot_needed_ESR_ohm=(.020*HIGH/1.223)/di,
            cot_pp_1p5_mV=di*sqrt(1.5**2+(1/(8*f*C))**2)*1e3,
            pfm_peak_over2_mA=imin*500,
            pfm_bcm_kHz=(vin-HIGH)*HIGH/(vin*L*imax)*1e3)


def ripple():
    # One entire PFM stroke delivered after threshold, triangular current
    # both while charging L and discharging it. Fixed-V energy estimate,
    # no ESR. The separate residual-L column covers switch-off at threshold.
    for c_u,vin,L in product((47,94,172.802),(6,8,10,12,16),(123.2,220,264)):
        v=5
        ip=.264+vin/L*.100
        ton=L*ip/(vin-v)
        toff=L*ip/v
        yield dict(VIN_V=vin,C_uF=c_u,L_uH=L,ip_A=ip,ton_us=ton,toff_us=toff,
            wake85_mV=LOAD*4/c_u*1e3,hysteresis_typ_mV=10*5/1.223,
            tail_mV=(sqrt(v*v+L*ip*ip/c_u)-v)*1e3,
            full_packet_mV=ip*(ton+toff)/2/c_u*1e3,
            cap_only_75mA_100us_mV=.075*100/c_u*1e3)


def compact():
    # Alternate 47uH magnetics. Eq. 2 and Table 7-1 give 57.6k/47.5k
    # at 500/600kHz, 5V. 180ns and 100ns are not maximum times.
    for vin,f,L,t in product((8,10,12,16,45.0303766,65),(500,600),(26.32,37.6,47.,56.4),(100,280)):
        # Below rating at the named operating point does not show stable
        # loop behavior or startup. At current-limit cap a CCM estimate.
        d=HIGH/vin
        ripple=HIGH*(1-d)/(.001*f*L)
        max_cc=min(.150,.220-ripple/2)
        p=.264+vin/L*t/1000
        yield dict(VIN_V=vin,fs_kHz=f,L_uH=L,blind_ns=t,ideal_on_ns=1e6*d/f,
            spare_on_ns=1e6*d/f-180,ripple_pp_mA=1e3*ripple,
            CCM_85_peak_mA=1e3*(LOAD+ripple/2),CCM_85_floor_mA=1e3*(LOAD-ripple/2),
            CCM_cap_mA=max_cc*1e3,spare_to_10ms_mA=1e3*(max_cc-.0022-C*HIGH/SS),
            pressure_peak_mA=p*1e3,spare_480_mA=(.480-p)*1e3,
            spare_L30_25C_mA=(.560-p)*1e3,
            pfm_bcm_kHz=1e3*HIGH*(1-d)/(L*.264))


def installed_ripple(rows):
    # Resistive and capacitive components of the existing bank at the
    # switching fundamental, ignoring ESL. Copper is diagonal-only.
    from math import pi, sin
    r={d['pin']:float(d['transfer_mOhm'])*.001
       for d in rows if d['case']=='thin' and d['pin']==d['other']}
    for (c,esr,k),(f,L),vin in product(
        ((.512,.210,.20),(1,.105,1),(1.716,.210,1.56)),
        ((220,220),(230,220),(500,47),(600,47)),(8,10,12,16)):
        caps=((47*c,esr+r['C1404.1']),(47*c,esr+r['C1405.1']),
              (2.2*k,r['C1406.1']),(4.7*k,r['C1407.1']),(.47*k,r['C502.1']))
        z=1/sum(1/(a+1/(2j*pi*f*.001*b)) for b,a in caps)
        d=5/vin
        pp=5*(1-d)/(.001*f*L)
        first=2*pp*sin(pi*d)/(pi*pi*d*(1-d))
        yield dict(C_uF=sum(q[0] for q in caps),TCJ_ESR=esr,fs_kHz=f,L_uH=L,bus=vin,
            Re_mOhm=z.real*1e3,Im_mOhm=z.imag*1e3,Ipp_mA=pp*1e3,
            ccm_min_load_mA=pp*500,first_harmonic_pp_mA=first*1e3,
            FB_fundamental_pp_mV=first*abs(z)*1.223/5*1e3,
            in_phase_pp_proxy_mV=z.real*pp*1.223/5*1e3,
            series_need_ohm=.020*5/1.223/pp)


def tracked_shutdown():
    # Exact resistive discharge for V=rail, z=V-FB, with Cff across
    # Rtop only. No IC conduction or clamping, apart from the rail leak.
    # Columns with negative FB are a test of that missing path.
    from math import log
    for (mode,top,bt,feed,minFB),c,r,initial in product((
        ('256 reference',5350.,1014.3,233.2,-.25),
        ('LM copy C1409',31000.,10000.,233.2,-.30),
        ('LM short feed',31000.,10000.,1.,-.30),
        ('tracker 47n',5039.9,4990.,47.,-1.)),
        (.512*94+.2*7.37,94.,172.802),(20.,22.5),('regulated','pressure')):
        # Units ohms, V, A, uF and us. First row by total KCL,
        # second by KCL at FB. Initial state a long dwell.
        cf=feed*.001
        i=.000100
        a=-(1/r+1/bt)/c
        b=1/(bt*c)
        g=1/(bt*cf)
        d=-(1/top+1/bt)/cf
        root=sqrt((a-d)**2+4*b*g)
        p=(a+d+root)/2
        q=(a+d-root)/2
        fb_target=1.223 if mode.startswith('LM') else .800 if mode.startswith('256') else 2.5
        v0=5.15 if initial=='pressure' else fb_target*(1+top/bt)
        z0=v0*top/(top+bt)
        vf=i/(1/r+1/(top+bt))
        zf=vf*top/(top+bt)
        def terms(x,y,s):
            fast=(s-p*(x-y))/(q-p)
            slow=x-y-fast
            return (y,slow,fast)
        def value(parts,t):
            h,x,y=parts
            return h+x*exp(p*t)+y*exp(q*t)
        v=terms(v0,vf,a*v0+b*z0+i/c)
        z=terms(z0,zf,g*v0+d*z0)
        w=tuple(x-y for x,y in zip(v,z))
        t=11000
        cuts=[0,t]
        if w[1]*w[2]<0:
            x=log(-q*w[2]/(p*w[1]))/(p-q)
            if 0<x<t:cuts.append(x)
        tm=min(cuts,key=lambda h:value(w,h))
        floor=value(w,tm)
        assert abs(value(w,0)-v0+z0)<1e-10
        yield dict(case=mode,initial=initial,V0=v0,C_uF=c,dump_ohm=r,top_R=top,bot_R=bt,feed_nF=feed,
                   initial_FB=value(w,0),min_FB=floor,at_us=tm,
                   comparison_V=minFB,room_mV=1000*(floor-minFB),
                   remaining_V=value(v,t),feed_remaining_V=value(z,t),
                   residual_guard_mV=1000*(.35-max(abs(value(v,t)),abs(value(z,t)))))


def narrower(tests):
    # Additional vendor reference alternatives and inverse design target
    # isolated from topology. Ignore R bias in the "perfect" controls.
    for name,(sag,bump) in tests.items():
        if name not in ('hot DC','hot DC free trunk','256 dynamic cost'):continue
        lo,hi=LOW+sag,HIGH-bump
        for tag,vl,vh,ib in (('LM5168',1.181,1.218,0),('LMR36503 FPWM',.985,1.010,110e-9)):
            for drift in (0,.00085,.00235):
                bias=ib if drift else 0
                bot=10000
                a=(1-drift)*(vl/((1+drift)*bot)-bias)
                b=(1+drift)*(vh/((1-drift)*bot)+bias)
                top=(lo+hi-vl-vh)/(a+b)
                yield dict(control=tag,transfer=name,arm_ppm=drift*1e6,bias_nA=bias*1e9,
                    static_budget_mV=1000*(hi-lo),optimal_center=(lo+hi)/2,
                    max_symmetric_ppm=1e6*(hi-lo)/(hi+lo),top_at10k_R=top,
                    low_source_V=vl+a*top,high_source_V=vh+b*top,
                    spare_mV=1e3*(vl+a*top-lo))


def bcm(full):
    # A pulse starting at zero, followed by an ideal unpowered fall to
    # zero and immediate retrigger. The high-side INPUT waveform only.
    # Switching losses, Coss / gate current and interconnect are excluded.
    # Use a positive minimum prebias to avoid a singular lossless tail.
    for vin,v,L,d in product((8,10,16,45.0303766),(.350,1.20,3.90,5.095),
                             (26.32,37.6,123.2,176,264),(100,280)):
        slope=(vin-v)/L
        ton=max(.18,.264/slope+d*.001)
        peak=slope*ton
        toff=peak*L/v
        period=ton+toff
        mean=peak*ton*.5/period
        assert period>=1
        width=min(1.,ton)
        # The largest 1us integral ends at a ramp tip because each
        # periodic pulse is monotone up and ends in a downward step.
        moving=peak*width-.5*slope*width**2
        if full:
            n=4000
            dt=width/n
            check=sum(slope*(ton-(j+.5)*dt) for j in range(n))*dt
            assert abs(check-moving)<1e-10
        yield dict(vin=vin,vout=v,L_uH=L,total_delay_ns=d,ton_us=ton,toff_us=toff,
            input_peak_mA=peak*1e3,cycle_mean_mA=mean*1e3,moving_1us_mA=moving*1e3,
            cycle_room_mA=1e3*(LIMIT-mean),moving_room_mA=1e3*(LIMIT-moving),
            output_mean_mA=500*peak)


def backfeed():
    # If a residual rail can drive VIN, this is an idealized charge
    # sharing endpoint. This is not a clamp specification or surge limit.
    for cin,v0,delta in product((8.575,24.5,38.22),(5.15,.350),(.30,.70)):
        c=C*1e6
        vi=max(0.,(v0-delta)*c/(c+cin))
        vo=v0-vi*cin/c
        assert abs(c*v0-(c*vo+cin*vi))<1e-10
        yield dict(V0=v0,bus_uF=cin,drop=delta,bus_end_V=vi,rail_end_V=vo,
            reverse_uC=vi*cin,held_bus_above_2p95=vi>2.95,rail_above_350=vo>.35,
            early_cross_025_us=(6.732109980-v0+delta)/.25)
