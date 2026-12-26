"""Pulse, steady state and terminal exposures on the issued and candidate arms."""
import itertools, math
from life import rows, S
from borders import require

# (P70 in watts, film ceiling, terminal W at 105 C if applicable).
# Storefront is a stricter nameplate pressure, without inferred life.
CLASS={'HP':(.50,155.,1.50),'storefront':(.125,155.,0.),
       'general':(.14,125.,0.),'power':(.22,155.,0.),'advanced':(.26,175.,.75)}
def allowed(key,t):
    p,film,_=CLASS[key]
    return p*max(0.,min(1.,(film-t)/(film-70.)))

def envelopes():
    for r in rows('../../thermal/branch'):
        if r['arm']!='R415':continue
        for cls,(nameplate,film,pad) in CLASS.items():
            T=float(r['T_C'])
            average=float(r['sustained_W'])
            pk=float(r['peak_W'])
            permit=allowed(cls,T)
            value=float(r['ohm'])
            base=S*S*value
            if cls=='HP':
                require(abs(permit-float(r['ambient_W']))<1.e-9,'HP derating')
            yield dict(mode=r['mode'],R=value,recurrence_ms=r['recurrence_ms'],
                source_uJ=r['pulse_uJ'],T_ambient_C=T,classification=cls,film_limit=film,
                P70_W=nameplate,derated_W=permit,peak_W=pk,avg_W=average,
                avg_room_mW=1000.*(permit-average),
                min_period_ms=float(r['pulse_uJ'])*.001/(permit-base)
                  if permit>base and r['mode']!='static short' else '',
                peak_room_W_if_terminals_at_105=pad-pk if pad else '',
                issued_ambient_room_mW=r['ambient_spare_mW'])

def heat_table():
    for r in rows('../../thermal/spread'):
        if r['ref']!='R415':continue
        pad=float(r['peak_pad_at_60_C'])
        duty=float(r['power_W'])
        for level,peak in [('base',duty),('upper500',.5**2*3.70),('upper525',.525**2*3.70),
                          ('bank500',.402),('bank525',.420),('new500',.218),('new525',.226)]:
            # The 38 K/W typical example is from Vishay 28758 (2023)
            # and 28844. Add 1 K/W nominal joints or 10 K/W stress.
            yield dict(profile=r['profile'],stack=r['stack'],model=r['model'],
              grid_mm=r['grid_mm'],h=r['h_W_m2K'],pad60_C=pad,duty_W=duty,event=level,
              peak_W=peak,solder_allowance_at105_KW=(105.-pad)/peak,
              Z_for_125_KW=(125.-pad)/peak,Z_for_145_KW=(145.-pad)/peak,
              Z_for_155_KW=(155.-pad)/peak,
              Z_for_175_KW=(175.-pad)/peak,
              e3_typical_film_C=pad+peak*39.,e3_if_joint10_C=pad+peak*48.,
              e3_if_twice_C=pad+peak*78.,
              HP_static_proxy_C=pad+170.*duty,thin_static_proxy_C=pad+(85./.22)*duty,
              joint1_total_C=pad+peak,max_ambient_if39_and_film125_C=60.+125.-(pad+peak*39.))

# Conservative self-selected lower readings from continuous pulse plots.
# They intentionally leave the abrupt full input step unresolved.
WIDTH=(100.,1.e3,1.e4,1.e5,1.e6,1.e7)
FLOOR={'HP':(30.,10.,3.,1.2,.4,.22),'thin0805':(8.,5.,2.,.75,.30,.16),
       'thin0603':(3.,2.,1.,.35,.14,.09)}
def contour(vendor,width):
    if width<10.:width=10.
    return next((p for t,p in zip(WIDTH,FLOOR[vendor]) if width<=t),0.)

def exposure(source,name,pk,energy,voltage,scope,base=0.,arm='bulk'):
    # Increment above constant standing heat. Enlarged energy at actual
    # full peak is a conservative duration allocation. Its bandwidth is
    # still that of the original solver. Qualification is separate.
    require(pk>base>=0 and energy>0 and voltage>=0,'wave dimensions')
    width=energy/(pk-base)
    thin='thin0603' if arm=='pair0603' else 'thin0805'
    a=contour('HP',width)
    b=contour(thin,width)
    return dict(source=source,sample=name,arm=arm,scope=scope,peak_W=pk,base_W=base,
        pulse_V=voltage,added_uJ=energy,matched_us=width,
        checked_through_us=next((r for r in WIDTH if width<=r),'outside'),
        voltage_room_to100_V=100.-voltage,HP_floor_W=a,HP_room_W=a-pk,
        thin_floor_W=b,thin_room_W=b-pk,thin_peak_screen=b>pk and voltage<=100.,
        HP_peak_screen=a>pk and voltage<=100.,status='HOLD')

def charts(edge):
    for i,r in enumerate(rows('../../thermal/branch-ramp')):
        yield exposure('initial',str(i),float(r['peak_W']),float(r['heat_uJ']),
                float(r['R415'])*float(r['peak_A']),r['rise_us']+' us ramp')
    for i,r in enumerate(rows('../rearm/recovery')):
        ohm=float(r['R415_ohm'])
        yield exposure('recovery',str(i),float(r['peak_feed_W']),float(r['extra_energy_cap_uJ']),
                ohm*float(r['peak_feed_A']),'isolated, upper energy',S*S*ohm)
    for r,q,I in itertools.product((2.90,3.,3.30,3.70,3.90),
                           (3.24,4.1745*3.78,5.148*3.78,27.72),(.5,.525)):
        width=q/(I-S)
        e=r*(I*I-S*S)*width
        result=exposure('unfiltered',f'{r:.2f}R {I:.3f}A {q:.6f}uC',
                I*I*r,e,I*r,'isolated, no bypass credit',r*S*S)
        require(abs(width-result['matched_us'])<1.e-10,'unfiltered equivalent')
        yield result
    for r in rows('../../thermal/branch-pulses'):
        name=' '.join(r[k] for k in ('width','study','classification'))
        yield exposure('issued',name,float(r['peak_W']),float(r['integrated_uJ']),
            float(r['max_R_ohm'])*float(r['peak_A']),'separate extrema, solver window')
    for label,file in [('rebound','../rebound/resistive'),('reservoir','../reservoir/resistors')]:
        for r in rows(file):
            if r['ref']!='R415':continue
            yield exposure(label,r['sweep'],float(r['peak_mW'])*.001,float(r['event_uJ']),
              float(r['abs_peak_A'])*float(r['series_ohm']),'separate extrema, solver window')
    for label,records in [('rearm',rows('../rearm/slices')),('feed',edge)]:
        for r in records:
            name=r['name']+' '+r['path']+' '+str(r['C409_uF'])
            p=float(r['peak415_A'])
            R=float(r['R415_ohm'])
            yield exposure(label,name,p*p*R,float(r['e415_uJ']),p*R,'separate extrema, solver window')

def direct():
    # Back-to-back pulses recharge only C409. Force the full transferred
    # charge through the feed at I, with no input bypass credit. Sweep
    # repetition and temperature, including impossible recovery times.
    for r,q,i,tau in itertools.product((3.,3.30,3.70),
            (3.24,4.1745*3.78,5.148*3.78,27.72),(.500,.525),
            (25.,50.,100.,250.,500.,1000.,2000.,12000.,28000.,180000.)):
        width=q/(i-S)
        duty=min(1.,width/tau)
        rms=math.sqrt(S*S+(i*i-S*S)*duty)
        avg=r*rms*rms
        d=dict(R=r,pulse_A=i,excess_uC=q,period_us=tau,on_us=width,
             width_fits=width<=tau,duty=duty,rms_A=rms,mean_W=avg,
             adds_uJ=r*(i+S)*q,voltage_V=i*r)
        for key in ('HP','storefront','general','power','advanced'):
            for temp in (70.,105.,125.):
                p=allowed(key,temp)
                d[key+str(int(temp))+'_room_mW']=1000.*(p-avg)
        yield d

def repeated():
    # Exact periodic response for constant Y and two series-R capacitors.
    # Use closed-form linear modes. The transfer of current through R415
    # from a unit step is d + a(1-exp(-u*t)) + b(1-exp(-v*t)).
    for r,c1,c2,a,b in itertools.product((3.,3.3,3.7),(7.70,12.0112681,31.2,34.32),
                                            (7.70,8.40151957,34.32),(.002,.12),(.002,.18)):
        k=a*b+r*(a+b)
        tr=((b+r)/c1+(a+r)/c2)/k
        prod=1./(c1*c2*k)
        fast=(tr+math.sqrt(tr*tr-4*prod))/2.
        slow=prod/fast
        d=a*b/k
        # H(s)=(1+s*a*C1)(1+s*b*C2)/(1+s*tr/prod+s^2/prod)
        # high-frequency expansion has coefficient alpha*u+beta*v.
        slope=(a*c1+b*c2)*prod-d*tr
        alpha=((1.-d)*fast-slope)/(fast-slow)
        beta=1.-d-alpha
        require(min(alpha,beta)>-1.e-11 and 0<d<1,'RC positive modes')
        def loss(rate,t):return -math.expm1(-rate*t)
        def area(z0,floor,span):
            integral=floor*floor*span
            for w,g in z0:
                integral+=2*floor*w*loss(g,span)/g
                for h,f in z0:
                    integral+=w*h*loss(f+g,span)/(g+f)
            return integral
        for q,peak,T in itertools.product((3.24,4.1745*3.78,5.148*3.78,27.72),(.500,.525),
                                         (100.,250.,500.,1000.,2000.,12000.)):
            onset=q/(peak-S)
            off=T-onset
            require(off>0.,'separate pulse')
            up,down=[],[]
            for gain,rate in ((alpha,slow),(beta,fast)):
                up.append((-(peak-S)*gain*loss(rate,off)/loss(rate,T),rate))
                down.append(((peak-S)*gain*loss(rate,onset)/loss(rate,T),rate))
            on_min=peak+sum(w for w,_ in up)
            on_max=peak+sum(w*math.exp(-g*onset) for w,g in up)
            off_max=S+sum(w for w,g in down)
            off_min=S+sum(w*math.exp(-g*off) for w,g in down)
            mean=S+q/T
            charge=(peak*onset+S*off+sum(w*loss(g,onset)/g for w,g in up)
                              +sum(w*loss(g,off)/g for w,g in down))
            mean2=(area(up,peak,onset)+area(down,S,off))/T
            worst=S*S+(peak+S)*q/T
            require(abs(charge-mean*T)<1.e-10 and abs(on_min-off_min-(peak-S)*d)<1.e-10
                    and abs(on_max-off_max-(peak-S)*d)<1.e-10
                    and S-1.e-9<=off_min<=mean+1.e-9<=on_max+2.e-9<=peak+3.e-9
                    and mean*mean-1.e-12<=mean2<=worst+1.e-12,'periodic consistency')
            yield dict(R=r,C408_uF=c1,C411_uF=c2,ESR408=a,ESR411=b,
                excess_uC=q,pulse_A=peak,period_us=T,on_us=onset,charge_error_uC=abs(charge-mean*T),
                feed_peak_A=on_max,feed_mean_A=mean,feed_rms_A=math.sqrt(mean2),
                peak_W=r*on_max*on_max,average_W=r*mean2,unfiltered_average_W=r*worst,
                minimum_V=4.70-r*on_max,pre_enable_V=4.70-r*off_min,
                power_margin_125_mW=1.e3*(allowed('power',125.)-r*mean2),
                storefront_margin_125_mW=1.e3*(allowed('storefront',125.)-r*mean2))

def finite():
    # i = feed, l = load, c = i-l = total bypass current. For any fixed
    # reference v0 use v = Y - v0 at the source. At the bypass port,
    # r*l*l + v*v/r - r*i*i = r*(c-v/r)**2 + 2*(v-r*i)*c.
    # Over a window ∫(v-r*i)c is bounded below by -E_initial for a
    # passive shunt network. No frequency, phase, or period assumption.
    # l in [-reverse,peak] gives l² <= (peak-reverse)l + peak*reverse.
    for r,(lo,hi),peak,reverse,(init,T),mean in itertools.product(
            (3.,3.30,3.70),((4.70,5.10),(4.55,5.10),(4.025,5.10)),
            (.500,.525),(0.,.00025,.010,.100),
            (('periodic',0.), ('within',100.),('within',1000.),('within',12000.),
             ('empty',1000.),('empty',12000.),('empty',28000.),('empty',140000.)),
            (S,.040,.100)):
        reference=(hi+lo)*.5
        swing=(hi-lo)*.5
        e=0. if not T else .5*(68.64*(reference if init=='empty' else swing)**2+.016*.525**2)
        initial=2.*e/T if T else 0.
        var=swing*swing/r
        maxpow=r*((peak-reverse)*mean+peak*reverse)+initial+var
        def ceiling(key,temp):
            return ((allowed(key,temp)-initial-var)/r-peak*reverse)/(peak-reverse)
        yield dict(R=r,Ylo=lo,Yhi=hi,Vref=reference,load_upper_A=peak,reverse_A=reverse,
              mean_bound_A=mean,state=init,window_us=T or '',E_initial_uJ=e,Y_loss_W=var,
              initial_debit_W=initial,average_bound_W=maxpow,
              P125_room_mW=1.e3*(allowed('power',125.)-maxpow),
              P105_room_mW=1.e3*(allowed('power',105.)-maxpow),
              mean_limit_power125_A=ceiling('power',125.),mean_limit_power105_A=ceiling('power',105.),
              mean_limit_general105_A=ceiling('general',105.),mean_limit_store125_A=ceiling('storefront',125.),
              mean_limit_HP125_A=ceiling('HP',125.))

def energy_check():
    # Independent two-capacitor backward Euler witness of the finite-window
    # energy identity. Use signed charger and source perturbations. Include
    # numerical damping explicitly in the energy balance.
    for r,initial,step,c1,c2,es1,es2 in itertools.product(
          (3.,3.7),(0.,4.7,5.1),(.02,.20),(7.7,31.2),(7.7,34.32),(.002,.120),(.002,.180)):
        cap=(c1,c2)
        es=(es1,es2)
        g=tuple(1./(a+step/b) for a,b in zip(es,cap))
        states=[initial-4.90]*2
        def E():
            return .5*sum(z*z*c for z,c in zip(states,cap))
        start=E()
        loss=loads=wire=damp=cross=squares=source=0.
        i_max=0.
        for j in range(701):
            v=.2 if (j//17)%2==0 else -.2
            l=(.525 if (j%71)<14 else -.10 if (j%71)<19 else S)
            u=(v/r+sum(k*z for k,z in zip(g,states))-l)/(1./r+sum(g))
            i=(v-u)/r
            i_max=max(i_max,abs(i))
            currents=[k*(u-z) for k,z in zip(g,states)]
            require(abs(i-l-sum(currents))<1.e-10,'signed energy KCL')
            for n,b in enumerate(currents):
                states[n]+=step*b/cap[n]
                loss+=step*es[n]*b*b
                damp+=.5*(step*b)**2/cap[n]
            loads+=step*r*l*l
            wire+=step*r*i*i
            source+=step*v*v/r
            cross+=step*(v-r*i)*(i-l)
            squares+=step*r*(i-l-v/r)**2
        a=abs(cross-(E()-start+loss+damp))
        b=abs(loads+source-wire-squares-2.*cross)
        require(a<1.e-8 and b<1.e-8 and wire<=loads+source+2.*start+1.e-8,'energy identity')
        yield dict(R=r,initial_V=initial,dt_us=step,C408_uF=c1,C411_uF=c2,ESR408=es1,ESR411=es2,
              max_abs_feed_A=i_max,resistor_uJ=wire,load_debit_uJ=loads,Y_debit_uJ=source,
              initial_uJ=start,final_uJ=E(),ESR_uJ=loss,numeric_damping_uJ=damp,
              bound_uJ=loads+source+2.*start,storage_error_uJ=a,split_error_uJ=b)
