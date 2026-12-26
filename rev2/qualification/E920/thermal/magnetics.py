"""Independent DC magnetic and fault slopes. Neither is a control-loop simulation."""
from itertools import product
from math import sqrt
from common import HERE,E,require,read
from loads import fitted

# Current comparison points from the manufacturers, not minimum guarantees.
# None of the saturation entries specify dynamic short-circuit SOA.
PARAM={
 'L121':dict(uh=22.,r=.0247*1.10,tref=20.,hot=155.,s10=3.,s30=6.5,
    rated=6.,rise=50.,trip=5.3,trip_min=3.2,v=(8.,10.,12.,16.),out=(4.9005,5.0995),
    load=(fitted(),.930),f=(440.,500.,560.),hs=.150,ls=.085),
 'L151':dict(uh=6.8,r=.0295,tref=25.,hot=165.,s10=3.2,s30=7.3,
    rated=8.2,rise=40.,trip=5.3,trip_min=2.90,v=(4.55,4.67,5.,5.10),
    out=(3.11605,3.3547,3.46),load=(.6616,.990),
    f=(385.,400.,500.,560.,570.,580.,625.,800.,950.,1060.,1090.),hs=.030,ls=.030)}


def dcr(p,t):
    return p['r']*(1.+.00393*(t-p['tref']))


def winding():
    for ref,p in PARAM.items():
        for t,l,v,vo,f,i in product((-40.,25.,125.,p['hot']),(.8*.7,.8*.8,.8,1.,1.2),
                                   p['v'],p['out'],p['f'],p['load']):
            r=dcr(p,t)
            inductance=l*p['uh']
            on=v-vo-i*(p['hs']+r)
            off=vo+i*(p['ls']+r)
            d=off/(on+off)
            require(0<d<1,'DC duty')
            change=d*on*1000/(inductance*f)
            require(abs(change-(1-d)*off*1000/(inductance*f))<1.e-12,'volt second balance')
            rms=sqrt(i*i+change**2/12)
            high=i+change/2
            coil=rms**2*r
            fet=rms**2*(d*p['hs']+(1-d)*p['ls'])
            active=ref=='L121'or(570<=f<=1090 and i<=.6616)
            yield dict(ref=ref,coil_C=t,line_V=v,out_V=vo,DC_A=i,kHz=f,uh=inductance,
                addressed=active and l>=.64 and t<=125,hot_DCR_mOhm=r*1000,
                duty=d,ripple_A=change,RMS_A=rms,peak_A=high,valley_A=i-change/2,
                trip_min_spare_A=p['trip_min']-high,ten_pct_typ_spare_A=p['s10']-high,
                thirty_pct_typ_spare_A=p['s30']-high,
                current_1250mA_spare_A=1.25-high if ref=='L121'else 'n/a',
                power_link_mW=coil*1000,semiconductors_mW=fet*1000,
                maker_test_scale_K=p['rise']*(rms/p['rated'])**2,
                continuous_hot_headroom_K=p['hot']-t)


def conversion():
    # Worst conduction, ripple and switching terms grouped at each
    # operating point with all DC resistance and temperature corners.
    groups={}
    for row in winding():
        if not row['addressed']:continue
        k=tuple(row[j]for j in ('ref','line_V','kHz','DC_A'))
        groups.setdefault(k,[]).append(row)
    for (ref,v,f,i),rows in groups.items():
        for edge,extra in product((10.,40.,50.,80.),(0.,100.,400.,800.)):
            def loss(r):
                return (r['power_link_mW']+r['semiconductors_mW'])*.001+(
                    .5*v*r['peak_A']*edge+extra)*f*1.e-6
            worst=max(rows,key=loss)
            # Independent envelope, including all added energy in the
            # magnetic hot spot as a bounding stress.
            cap=min(i*r['out_V']*.25 for r in rows)
            total=loss(worst)
            fixed=total-extra*f*1.e-6
            power=worst['power_link_mW']*.001+extra*f*1.e-6
            temp=PARAM[ref]['hot']
            useful=cap*4.
            yield dict(ref=ref,input_V=v,kHz=f,dc_A=i,edge_ns=edge,core_plus_other_nJ=extra,
                worst_loss_W=total,at_least_eta=useful/(useful+total),
                eta80_room_mW=1.e3*(cap-total),
                max_extra_nJ_for_eta80=1.e6*(cap-fixed)/f,forced_magnet_W=power,
                max_coil_path_at_105C_K_W=(temp-105.)/power,
                entire_loss_60K_W_at_60_C=60.+total*60.,
                entire_loss_70K_W_at_60_C=60.+total*70.)


def fault():
    # During a bolted short set VO, HS loss and winding loss to zero.
    # The short-time slope is then bounded only for the stated minimum
    # incremental inductance. Do not extrapolate the normal model into
    # uncharacterized saturation or assume asynchronous fault clearance.
    for ref,p in PARAM.items():
        source=(8.,12.,16.,24.,40.,60.)if ref=='L121'else(4.55,5.10,6.,16.)
        for v,retain,delay in product(source,(.8,.7,.5,.2),(0.,150.,300.,600.,1200.)):
            inductance=p['uh']*.8*retain
            slope=v/inductance
            trip=p['trip']
            high=trip+slope*delay*.001
            yield dict(ref=ref,vin_V=v,retain_fraction=retain,floor_uH=inductance,
                  threshold_A=trip,extra_delay_ns=delay,slope_A_us=slope,
                  post_trip_peak_A=high,margin_to_10pct_A=p['s10']-high,
                  margin_to_30pct_A=p['s30']-high,
                  max_delay_to_30pct_ns=1.e3*(p['s30']-trip)/slope,
                  required_min_uH=(v*delay*.001)/(p['s30']-trip),
                  stored_at_peak_uJ=.5*inductance*high**2,
                  instantaneous_copper_W=dcr(p,p['hot'])*high**2,
                  qualified=False)


def derating():
    table=next(q for q in read(E/'buck/gate/thresholds4-HOLD.csv')if q['case']=='run16')
    # Upper power, P70, end temperature. Use the 0.1625 W project
    # limit as well as the component curve where it applies.
    tests={'R126':(float(table['R126_upper_W_max']),.125,155.),
           'R128':(.930**2*.042,.25,170.),'R151':(.800**2*.159,.25,170.),
           'R153':(.6616**2*.108,.40,155.),'R177':(.6616**2*.038,.40,155.),
           'R175':(5.8**2/(232000*.965),.125,155.),'R176':(.45**2*.035,.40,155.),
           'R159':(.001350**2*1130.*1.033,.10,155.),'R166':(.001350**2*619.*1.033,.10,155.),
           'R167':(.001350**2*2320.*1.033,.10,155.),'R164':(5.1**2/(4420*.975),.10,155.),
           'R125':(float(table['R125_W_max']),.25,125.),
           'R132':(float(table['I132_A_max'])**2*10024.,.100,155.),

           'R134':(float(table['INA_V_max'])**2/(2870.*.99575),.10,125.),
           'R135':(float(table['OUTA_V_max'])**2/19.2e6,.10,155.),
           'R139':(float(table['R139_W_max']),.10,155.),
           'R1405':(3.49**2/173700.,.100,155.),'R1406':(3.49**2/(90900.*.9875),.100,155.),
           'R201':(3.49**2/11850.,.1,155.),'R204':(3.49**2/11850.,.1,155.),
           'R203':(3.60**2/995.,.1,155.),'R827':(5.18**2/(1000.*.9875),.1,155.),
           'R1407':(3.49**2/995.,.1,155.),'R1408':(5.1**2/(47000.*.965),.1,155.),
           # Charge 190 mW average for one full discharge per 12 ms.
           # The nominal 5 Hz profile and single-pulse limits are separate.
           'R1409':(.190,.50,155.),
           'R415':(.024106**2*3.70,.50,155.),'R416':(3.49**2/108625.,.10,155.),
           'R829':(5.18**2/(68100.*.975),.10,155.),'R830':(5.18**2/(19600.*.975),.10,155.),
           'R831':(3.49**2/(470000.*.965),.10,155.),
           'R413':(3.83**2/163.8,.25,155.),'R414':(3.83**2/967000,.125,155.),
           'R131':(.45**2*.050,.40,155.),'R136':(.45**2*.050,.40,155.)}
    from divider_heat import powers
    for ref,loss in powers().items():
        # Conservative P70-to-zero line, capped at the PLTU operating
        # temperature. +155 C is its storage endpoint. TE CPF0603 is 63 mW.
        tests[ref]=(loss,{'R812':.250,'R821':.063}.get(ref,.100),125. if ref=='R812' else 155.)
    for ref,(watts,base,stop) in tests.items():
        for ambient in (60.,70.,85.,105.,115.,125.,140.,155.):
            limit=base*max(0.,min(1.,(stop-ambient)/(stop-70.)))
            if ref in ('R128','R151','R176'):limit=min(limit,.1625)
            yield dict(ref=ref,ambient_C=ambient,applied_mW=watts*1000,
                 assumed_P70_mW=base*1000,zero_at_C=stop,limit_mW=limit*1000,
                 margin_mW=(limit-watts)*1000,maximum_ambient_C=stop-(stop-70.)*watts/base)


def discharge():
    for q in read(E/'auxiliary/pulse-HOLD.csv'):
        n=lambda key:float(q[key])
        cap=n('onboard_uF')+n('sd_uF')
        energy=n('total_mJ')
        base=cap*3.46**2*.0005+n('magnetic_plus_overlap_mJ')
        require(energy>=base and energy-base<.01,'discharge energy')
        for period in (140.,500.,2000.):
            mean=energy/period
            pulse=n('peak_W')
            yield dict(onboard_uF=n('onboard_uF'),socket_uF=n('sd_uF'),peak_winding_A=n('IL_A'),
                  cap_plus_overlap_mJ=base,applied_mJ=energy,assumed_period_ms=period,
                  mean_mW=mean*1000,peak_W=pulse,energy_equivalent_us=1000.*energy/pulse,
                  preheat_150K_W_K=150.*(mean+n('tail_W')),
                  Zth_limit_60C_K_W=(60.-150.*(mean+n('tail_W')))/pulse,
                  stuck_theta_limit_60C_K_W=60./pulse,
                  energy_only_spare_us=n('energy_only_spare_us'),
                  freewheel_spare_us=n('freewheel_spare_us'))


def banked():
    """Preheat of both parallel resistors and Q152 under finite board loading."""
    wave=read(E/'auxiliary/paired-HOLD.csv')
    pads=read(HERE/'spread-HOLD.csv')
    for index,q in enumerate(wave):
        x=lambda k:float(q[k])
        energy=x('total_mJ')
        lower=4.7*.92
        ratio=(4.7*1.08+.122)/(4.7*1.08+.122+lower)
        rp=3.46**2/lower
        qp=3.46**2/(4.*(lower/2.))
        en=energy*ratio
        eq=min(energy,.150*qp+energy*.75/(.75+lower/2.))
        require(abs(x('Rlo_ohm')-lower/2.)<1.e-9 and abs(x('Rhi_ohm')-3.410)<1.e-9
                and abs(x('branch_mJ')-en)<1.e-7 and abs(x('Q152_mJ')-eq)<1.e-7 and
                abs(x('branch_peak_W')-rp)<1.e-7 and abs(x('Q152_peak_W')-qp)<1.e-7,
                'discharge imbalance')
        for film,component in product((5.,10.,20.,35.,60.),('R165','R184','Q152')):
            row,=[r for r in pads if r['profile']=='screen' and float(r['grid_mm'])==.5 and
                 r['model']=='strip' and r['stack']=='7628B' and r['ref']==component and
                 float(r['h_W_m2K'])==film]
            switch=component=='Q152'
            heat,watts,theta,tail=(eq,qp,192.,.30**2/(2*lower))if switch else(en,rp,150.,.30**2/lower)
            # Residual sink plus repetition while the island remains off.
            # No credit for pre-fault cooling as the rest of the board dies.
            idle=140.-x('freewheel_ms')
            prior=theta*(tail+heat/idle)
            require(abs(prior-x('prior192K_W_C'if switch else'prior150K_W_C'))<1.e-6,
                    'post-event cooling')
            pad=float(row['peak_pad_at_60_C'])
            room=125.-5.-pad-prior
            yield dict(row=index,required=q['required'],component=component,film=film,pad_C=pad,
                  max_power_W=watts,burst_mJ=heat,mean_repetition_W=heat/.140/1000,tail_W=tail,
                  idle_ms=idle,preheat_K=prior,guard_K=5.,remaining_K=room,
                  maximum_Zth_K_W=room/watts,previous_60C_K_W=(60.-prior)/watts,
                  stuck_room_W=''if switch else 2.-watts,cutoff_us=x('freewheel_ms')*1.e3,
                  timed_spare_us=x('freewheel_spare_us'),energy_spare_us=x('energy_only_spare_us'))
