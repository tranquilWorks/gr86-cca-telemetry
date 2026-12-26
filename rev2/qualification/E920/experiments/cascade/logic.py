"""Uninstalled launch request driven from the existing U1403 output.
Time us, current mA in G/C equations with kOhm, pF and uA explicitly named.
"""
from itertools import product
from math import log

def trigger(upper=180.,lower=56.2,pin_uA=.050,v=3.11605):
    # Ground error .030 at the driving and receiving ends. The 1.70 V
    # control assumes no valid SEN_GOOD or U1403 state before 1.70 V.
    hi,lo,pre,peak,drive,rth=[],[],[],[],[],[]
    for a,b in product((.9875,1.0125),repeat=2):
        u,r=upper*a,lower*b
        beta=r/(u+r)
        z=r*u/(r+u)
        rth.append(z)
        d=.030+z*pin_uA*.001
        hi.append((v-.17)*beta-d)
        pre.append((1.70+.03)*beta+d)
        lo.append(.14*beta+d)
        peak.append(3.49*beta+d)
        drive.append(3490/(u+r)+pin_uA*beta)
    return min(hi),max(pre),max(lo),max(peak),max(drive),min(rth),max(rth)


def discharge(v=3.,k=15.,dt=.001,short=False):
    # Cross all single-edge extremes directly, without invoking the installed
    # 180k/90.9k output comparator. Backward Euler on Cdg. Existing screening
    # law for the BSS123Q in buck/input_shunt.py. No certified g_m here.
    worst,late,imax=0.,0.,0.
    for ciss,cgd in ((22.,2.),(60.,6.)):
        for c2,cdump,bleed,gate,threshold in product((130.,650.),(1410.,1590.),
                (163.085,174.915),(1.187,1.253),(.80,2.)):
            x=5.10
            a,h=0.,x
            b=v-.17
            gg,ss=1/gate,1/bleed
            u,z,w=ciss*.001/dt,(cdump+c2+cgd)*.001/dt,cgd*.001/dt
            A,G=u+gg,z+ss
            det=A*G-w*w
            assert det>0
            for j in range(1,int(15/dt)+1):
                da=a-threshold
                lim=min(50.,1.+k*da if da>=0. else max(0.,1.+da/.20)**2)
                # Simultaneous, implicit VDS for the low-VDS segment.
                r,t=u*a-w*h+gg*b-.00005,z*h-w*a+ss*x+.010
                ph=(A*t+w*r)/det
                current=min(lim,ph*lim/(.20+A*lim/det))
                h=(A*(t-current)+w*r)/det
                a=(G*r+w*(t-current))/det
                imax=max(imax,(b-a)/gate)
                if h<=.15:break
            else:raise AssertionError((v,k,ciss,cgd,c2,cdump,threshold))
            worst=max(worst,j*dt)
            late=max(late,h)
    return worst+dt,imax


def sequencing(full):
    # Crossing first at .490 V, final assert proof at .510+.100 V,
    # release proof at .4704-.100 V, direct 100 mV OD observation.
    qtimes={}
    for v,k in product((3.,3.11605),(15.,0.)):
        q,im=discharge(v,k,.002)
        qtimes[v,k]=q
        if full:
            qr,_=discharge(v,k,.001)
            assert abs(q-qr)<.006
    for v,k,cd,pin,delay in product((3.,3.11605),(15.,0.),
               ((37.,41.),(36.,43.),(32.34,45.66),(32.34,47.)),(.05,.25),(.36,.65,1.0,2.)):
        high,pre,low,peak,drive,z0,z1=trigger(pin_uA=pin,v=v)
        tmin,tmax=cd[0]*z0*.001,cd[1]*z1*.001
        q=qtimes[v,k]
        # No minimum comparator propagation delay is credited for separation.
        earliest=tmin*log((peak-low)/(peak-.49))
        stop=tmax*log((peak-low)/(.3704-low))
        after=None if high<=.610 else tmax*log(high/(high-.610))
        # R204 12k+1.25%, 50pF. 1.35uA prior pull/leak allocation.
        # Bound to previous .78*Vcc plus receiver offset, allow .035us
        # to U1403 switching. Do not double count driver capacitor delay.
        s=v-.030-12.15*.00135
        rel=.035+.050*12.15*log(s/(s-.78*(v+.03)-.030))
        # .150 us flight/control allocation covers U1403 fall after
        # SENSOR_GOOD and comparator output/switch end points over and
        # above separately measured propagation.
        adv=.150
        tdown=1.40+adv+stop+delay
        up=rel+adv+after+delay if after is not None else None
        yield dict(vdd=v,gm_mS=k,pin_leak_uA=pin,Cmin_pF=cd[0],Cmax_pF=cd[1],
             comparator_us=delay,draw_uA=drive,prePOR_V=pre,prePOR_to_low_mV=1000*(.4704-pre),
             peak_V=peak,min_valid_V=high,upOD_spare_mV=(high-.610)*1000,
             low_V=low,downOD_spare_mV=1000*(.3704-low),sensor_good_us=rel,
             first_enable_us=earliest,Q1402_fall_us=q,
             no_overlap_ns=1000*(earliest-q-.035),
             high_us=up if up is not None else '',rise_spare_ns=(10-up)*1000 if up is not None else '',
             low_after_MR_us=tdown,low_spare_ns=1000*(4.10-tdown),
             after_U1403_stop_us=stop+delay+adv,
             allowed_run_to_MR_us=20.-tdown)


def return_gate(seq):
    r=[x for x in seq if x['Cmin_pF']==37. and x['pin_leak_uA']==.050 and
            x['comparator_us']==.65 and x['gm_mS']==15 and x['vdd']==3.11605][0]
    for bleed,leak,initial in product((47.,82.5,100.,169.),(10.,20.),(.040,.150)):
        pull=bleed*(1-.035)
        final=5.1+pull*leak*.001
        soon=1.54*pull*log((final-initial)/(final-.220))
        # Use maximum 2246 pF and opposing source for latest strong shunt.
        pull=bleed*(1+.035)
        end=4.65-pull*leak*.001
        late=None if end<=2.50 else 2.246*pull*log(end/(end-2.50))
        yield dict(Rpull_k=bleed,leak_uA=leak,initial_gate_V=initial,
            off_before_growing_us=r['after_U1403_stop_us'],earliest_Q220_us=soon,
            disable_spare_us=soon-r['after_U1403_stop_us'],
            slow_gate_V=end,latest_Q2500_us=late if late is not None else '',
            dwell_spare_us=12000.-100.-late-11000. if late is not None else '',
            old_Xextra_uA=5100./(bleed*.965))


def budget(logic):
    active=[q for q in logic if q['tag']=='125C' and q['model']=='coherent'
              and float(q['parasitic_pF'])<=2 and float(q['CAN_MHz'])<=4.02 and q['running']=='True']
    spare=min(min(float(q['enabled_spare_uA']),float(q['static_spare_uA'])) for q in active)
    assert 21<spare<21.1 and all(float(q['SENSOR_GOOD_uA'])==15 for q in active)
    for credit,leak,extra in product((0.,15.),(2.,5.,25.),(0.,10.,75.)):
        draw=trigger()[4]
        # No credit for removed gate VDD overhead. Assign historic 1.35 uA to
        # retained pull/leak. Input hysteresis/rail motion are separate.
        new=draw+1.35+leak+extra
        yield dict(prior_spare_uA=spare,credit_uA=credit,EN_leak_uA=leak,extra_uA=extra,
            command_uA=draw,increment_uA=new-credit,remaining_uA=spare+credit-new,
            command_release_spare_uA=20.-draw,
            TLV4041drive_uA=5100/(33.2*.9875)+2*2+1,
            clamp_open_mV=(1+2*2)*33.2*1.0125+30,
            output_high_low_V=4.905-.100-.030,output_low_high_V=.100+.030,
            already_high_1V70_mV=(.4704-trigger()[1])*1e3)
