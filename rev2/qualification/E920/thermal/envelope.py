"""Worst inlet thresholds, duration-dependent fuse burden and hot source margins."""
from itertools import product
from math import sqrt
from common import HERE,E,BASE,read,require,sha
from loads import fitted,upstream

FUSES={'F101':(1.,.600,.800,.078,.8),'F1101':(1.25,.750,.900,.063,1.25)}
PROTECTED=('Q101 Q1103 U101 U1103 U1101 F101 F1101 F1 D101 D1111 R101 R102 R103 R104 R114 '
           'R115 R116 R112 R113 R105 R1124 R1128 R1130 R1120 R1121 R1122 R1123 R1131 R1101 '
           'R1102 R1103 R1104 R1105 R1106 R1107 C1101 C102 C1112 R107 R1126').split()


def inlet():
    require(sha(BASE/'bounds.csv')=='26b80503f3b3bb761867a66dce60f2343702d9e05408a64b50c5bc58ebe809df',
            'E912 thresholds')
    original=read(BASE/'bounds.csv')
    table={(r['device'],r['case'],r['quantity']):(float(r['minimum']),float(r['maximum'])) for r in original}
    r=upstream()
    for leak,g,common,drop,display in product((0,50,200),(1.,1.65),(.1,.2),
                                             (.720,.750,1.15),(.01,.70,.90)):
        tag='E912'if not leak else f'E912+{leak}nA'
        uv=table['U101',tag,'cold_rectified_V'][1]
        fall=table['U101',tag,'fall_rectified_V']
        step=table['U101',tag,'partial_to_loaded_V'][0]
        pre=.12+g*(r['D101.2']+r['Q101.2'])
        post=.24+.050+.035+g*(r['R109.1']+r['R110.1']+r['U121.21'])
        shared=common+g*r['F101.1']
        # Keep the E912 10 mA pre-gate load for current handoff.
        pickup=uv+drop+(.01+display)*shared+.010*pre
        # Compare actual D101 window with its 1.15 V stress.
        needed=fall[1]+.005+1.15+1.8*shared+.8*pre
        floor=fall[0]-.005-.8*post
        hold=step-(1.8*(shared-.100)+.8*(pre-.120))-.005
        supported=leak<=50 and drop<=.72 and common<=.10 and display<=.90
        voltage=12.-.005-drop-1.8*shared-.8*(pre+post)
        yield dict(leak_nA=leak,stress=g,shared_ohm=common,diode_V=drop,display_A=display,
                pickup_V=pickup,cold_spare_mV=1e3*(12-pickup),sustain_V=needed,local_at_trip_V=floor,
                at_F1_floor_V=voltage,transition_spare_mV=1e3*hold,
                operating=supported,within=min(12.-pickup,12.-needed,floor-8.,hold)>0)


def display():
    table={(r['device'],r['case'],r['quantity']):(float(r['minimum']),float(r['maximum']))
           for r in read(BASE/'bounds.csv')}
    r=upstream()
    for leak,g,amps in product((0,50),(1.,1.65),(.01,.6,.70,.75,.90,1.)):
        def high(d,tag):return table[d,f'PCB +{leak}nA',tag][1]
        def low(d,tag):return table[d,f'PCB +{leak}nA',tag][0]
        pre=.1*1.8+g*(1.8*r['F1101.1']+amps*r['D1111.2'])+.12*amps+1.15
        fet=amps*(.24+g*(r['Q1103.2']+r['U1101.1']))
        post=fet+amps*(.25+.20+g*r['J705.1'])
        vmin=max(high('U1103','uv_up_high')+.005,high('U1101','uv_up_high')+.055+fet,7+post+.055)
        run=max(high('U1103','uv_down_high')+.005,high('U1101','uv_down_high')+.055+fet,7+post+.055)
        yield dict(leak_nA=leak,stress=g,display_A=amps,drop_V=fet,
             turn_on_V=pre+vmin,maintain_V=pre+run,remote_V=low('U1103','uv_down_low')-post-.055,
             rising_gap_V=low('U1103','uv_up_low')-high('U1101','uv_up_high')-.055-fet,
             falling_gap_V=low('U1103','uv_down_low')-high('U1101','uv_down_high')-.055-fet,
             overvoltage_gap_V=low('U1101','ov_up_low')-high('U1103','ov_up_high')-.055,
             room_16V=min(low('U1103','ov_down_low')-.005,low('U1101','ov_down_low')-.050)-16,
             operating=amps<=.9)


def demand():
    # Direct input transfer. .10 W extra fixed draw, .010 A fixture
    # allowance and .001 A monitor. Keep independent 50 mA AC and
    # 100/200 mA adverse sensitivities. AC is the RMS of zero-mean ripple.
    floor=min(r['at_F1_floor_V']for r in inlet()if r['operating'])
    for load,eta,ripple,vin in product((.38,fitted(),.930),(.75,.8,.85,.90),
            (.05,.1,.2),(8.,10.,10.25,floor,11.,12.,14.,16.)):
        supply=load*5.10
        dc=(supply/eta+.1)/vin+.011
        rms=sqrt(dc*dc+ripple*ripple)
        allowance=sqrt(.6**2-ripple**2)-.011
        minimum=(supply/eta+.1)/allowance
        duty=max(0.,min(1.,(.6**2-rms**2)/(.8**2-rms**2)))if rms<.8 else 0.
        alt_rms=sqrt(rms*rms*(1-.075)+.8*.8*.075)
        yield dict(Vin_V=vin,at_guarded_floor=vin==floor,load_A=load,eff=eta,ripple_RMS_A=ripple,
          average_A=dc,RMS_A=rms,RMS_spare_mA=(.6-rms)*1e3,minimum_VIN_V=minimum,
          min_eta_for_RMS=supply/(vin*allowance-.1),RMS_150ms_per_2s_A=alt_rms,
          pulse_spare_mA=1e3*(.60-alt_rms),max_800mA_duty=duty,
          peak_spare_before_ripple_mA=(.8-dc)*1e3,sinusoidal_spare_mA=1e3*(.8-dc-sqrt(2)*ripple),
          aggregate_spare_before_ripple_mA=1e3*(1.8-.9-dc))


def fuse():
    # Keep the actual hot curve an independent gate, and derive
    # the minimum factor for the inherited limits. Do not replace it
    # with a nominal equal-current load or a nominal time-to-blow.
    for ref,values in FUSES.items():
        rating,owner,peak,cold,melt=values
        for factor,base in product((1.,.97,.94,.90,.80,.75),
                    ((.55,.58,.60)if ref=='F101'else(.60,.70,.75))):
            limit=min(owner,.75*rating*factor)
            duty=max(0.,(limit**2-base**2)/(peak**2-base**2))
            yield dict(ref=ref,nameplate_A=rating,at_factor=factor,base_A=base,
                       curve_A=rating*.75*factor,hot_limit_A=limit,required_factor=owner/(.75*rating),
                       continuous_margin_mA=1000*(limit-base),peak_A=peak,max_duty=duty,
                       cold_at_peak_mW=cold*peak**2*1e3,hot_at_peak_mW=.12*peak**2*1e3,
                       I2t_nominal_A2s=melt,
                       two_times_A=rating*2,two_times_max_s=120,ten_times_A=rating*10,
                       ten_times_max_s=1)


def pulses():
    # Repeat RMS against the tighter owner and presumed temperature
    # ceiling. The pulse integral is a separate generic comparison.
    for ref,(rated,limit,peak,cold,melt) in FUSES.items():
        for duration,period,base in product((.002,.069,.15,1.4,2.),(.14,2.,5.,10.,30.,60.),
                        ((.55,.58,.60)if ref=='F101'else (.60,.70,.75))):
            if duration>period:continue
            duty=duration/period
            actual=sqrt(peak**2*duty+base**2*(1-duty))
            frac=peak**2*duration/melt
            yield dict(ref=ref,pulse_s=duration,period_s=period,rest_s=period-duration,hot_limit_A=limit,
               base_A=base,peak_A=peak,duty=duty,RMS_A=actual,reserve_mA=1.e3*(limit-actual),
               repeat_min_s=duration*(peak**2-base**2)/(limit**2-base**2)if base<limit else 'never',
               integral_A2s=peak**2*duration,share_nominal=frac,
               spare_100k_A2s=.22*melt-peak**2*duration,
               rest_at_least_10s=(period-duration)>=10,
               hot_duty_ok=actual<=limit,pulse_life='unqualified')


def events():
    # Aggregate quantities are measured in the 69 ms conditional
    # numerical runs. Recompute true RMS and include display overlap.
    studies=('display','coupled','ceiling','inlet')
    for study,i,row in ((label,i,row)for label in studies
                        for i,row in enumerate(read(E/f'buck/{label}-HOLD.csv'))):
        num=lambda k:float(row[k])
        raw=num('all_peak_A')
        integral=num('integral_A2s')
        rms=sqrt(integral/.069)
        require(abs(rms-num('fuse_69ms_RMS'))<1e-6,'event integral')
        display=float(row.get('display_A',.9))
        yield dict(study=study,index=i,condition=row['condition'],case=row['row'],
             source_V=num('source_V'),load_W=float(row.get('power_W',5.8)),
             display_A=display,monitor_mA=float(row.get('monitor_mA',1.)),
             peak_A=raw,F1_margin_A=1.80-raw-display-.010,
             F101_peak_spare_A=.800-raw-.010,RMS_69ms_A=rms,
             RMS_55to64ms_A=num('fuse_RMS_55_64'),event_I2t_A2s=integral,
             fraction_100k=integral/(.22*.8),
             Q101_mJ=num('Q101_mJ'),D101_V=num('D101_drop_V'),
             DC_allowance_mA=10.,spare_to_guarded_drop_mV=num('D101_spare_mV')-20.,
             loaded_RMS_spare_mA=1.e3*(.600-num('fuse_RMS_55_64')-.010),
             RMS_with_margin_A=rms+.010,installation_spare_V=num('F1_spare_V'))


def equilibria(c=.011,levels=None,offset=.1):
    # The 0.72 V D101 operating screen does not imply a 0.72 V drop
    # for a real part. Keep the 1.15 V legacy control after SENSE.
    # Include voltage-dependent current and all DC branch losses.
    r=upstream()
    for v,drop,duty,load,ripple,eta,g in product((12.,12.5,16.),(.720,.75,1.15),
            (0.,.075),levels or (.38,fitted(),.930),(.05,.10),(.8,.90),(1.,1.65)):
        common=.10+g*r['F101.1']
        copper=sum(r[x] for x in ('D101.2','Q101.2','R109.1','R110.1','U121.21'))
        main=.12+.24+.05+.035+g*copper
        # 900 mA display and the complete spare to 1.8 A as DC load.
        resistance=main+common
        p=load*5.1/eta+offset
        a=v-.005-drop-common-c*resistance
        local=.5*(a+sqrt(a*a-4*resistance*p))
        dc=c+p/local
        require(abs(v-.005-drop-common-dc*resistance-local)<1.e-9,'constant-power current')
        adverse=v-.005-drop-1.8*common-.8*main
        demand=sqrt((dc*dc+ripple*ripple)*(1-duty)+.8**2*duty)
        want=sqrt((.6**2-.8**2*duty)/(1-duty)-ripple**2)
        atlimit=p/(want-c)
        required=atlimit+.005+drop+1.8*common+.8*main
        yield dict(F1_V=v,drop_V=drop,stress=g,load_A=load,eta=eta,
            ripple_RMS_A=ripple,peak_duty=duty,equilibrium_VIN_V=local,
            equilibrium_DC_A=dc,equilibrium_rms_A=demand,spare_mA=(.6-demand)*1.e3,
            peak_loaded_VIN_V=adverse,required_min_VIN_V=atlimit,
            required_min_F1_V=required,installation_spare_mV=1.e3*(v-required),
            reserve_on_floor_mA=1.e3*(.6-sqrt(((c+p/adverse)**2+ripple*ripple)*(1-duty)+.8**2*duty)))


def reverse():
    # Retain the E912 leakage stresses, including an implausibly
    # stable 150 V reverse and a runaway differential feedback case.
    for v,a,slope,theta,ambient in product((16,32,116,150),(.00008,.001,.020),
                  (10e-6,100e-6,.001),(88.,150.),(60.,85.)):
        absolute=ambient+v*a*theta
        gain=v*slope*theta
        yield dict(reverse_V=v,leakage_mA=1000*a,increment_uA_K=slope*1e6,theta_C_W=theta,
            reference_C=ambient,power_W=v*a,Tj_if_steady_C=absolute,feedback=gain,
            limit_increment_uA_K=1.e6/(v*theta),screen_only=absolute<=125 and gain<1)


def additional():
    # The original test assumes 1 mA monitor current. Charge the larger
    # monitor and explicit pickup. Separately stack all worst-case trigger
    # draw without using the 100 mW converter margin for these losses.
    static=next(r for r in read(E/'buck/gate/thresholds4-HOLD.csv')if r['case']=='run16')
    sensor=float(static['OUTA_V_max'])/1920.+.2e-6
    bias=float(static['I132_A_max'])+12.e-6
    from divider_heat import UV,MON
    threshold=UV
    monitor=.001084+MON
    control=.0004
    gate=sensor+bias+threshold+control
    fixture=.010
    extra=next(float(r['total_A'])for r in read(E/'buck/load-HOLD.csv')
            if r['population']=='leakage + R413 stress'and r['bound']=='simultaneous load')
    require(extra>fitted()+.001,'extra charging')
    for label,c,extraPower in (('monitor',fixture+monitor,.1),
                               ('gate',fixture+monitor+gate,.1),
                               ('full burden',fixture+monitor+gate,.2)):
        for q in equilibria(c,(fitted(),extra,.930),extraPower):
            loaded=q['peak_loaded_VIN_V']
            ripple=q['ripple_RMS_A']
            demand=c+(q['load_A']*5.1/q['eta']+extraPower)/loaded
            floor=demand**2+ripple**2
            duty=max(0.,(.6**2-floor)/(.8**2-floor)) if floor<.6**2 else 0.
            # Bound the longest repeated .8 A interval. Pulse lifetime,
            # load simultaneity, fault clearing and derating remain separate.
            yield dict(method=label,gate_A=gate,monitor_A=monitor,fixture_A=fixture,
                    total_aux_A=c,extra_power_W=extraPower,DC_at_floor_A=demand,
                    max_duty=duty,allowed_per_2s_ms=2000.*duty,**q)
