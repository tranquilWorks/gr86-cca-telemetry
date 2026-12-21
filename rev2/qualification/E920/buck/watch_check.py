"""Independent checks on the installed U121 gate, loss timing and pulse exposures."""
from collections import Counter
import csv,io,math,sys
from pathlib import Path
from inlet import HERE,require
import verify,monitor_check,guard_check
from input_check import read,get,sha,close,edge,positive

GATE={'dense':105,'independent-EN':540,'intermediate':96,'pull':58,'slew':203,'tolerance':64,
      'thresholds':9,'thresholds4':9,'slew-trace':6131}
FORCED=('dense','independent-EN','intermediate','pull','slew','tolerance')
SIZES={'age':42,'bandwidth':1008,'collapse':128,'controls':2640,'coupled':18,'direct':96,
       'enable':528,'ingress':24685,'ingress-edges':12,'inlet':720,'kink':17280,'leak':30,
       'levels':288,'low':1728,'resolution':84,'ripple':4608,'slow':186,'spice':36,
       'stationary':18240,'surge':300,'thresholds':2016,'time':1860,'trip':127,'vin-route':96,
       'clamp-pilot':69,'clamp-damping':36,'zener':120,'tvslead':6,'risefloor':720,'protected':372,'trim':80,'monitor':504,'pickup':256}


def mm(data,key):return min(float(r[key])for r in data)
def high(data,key):return max(float(r[key])for r in data)
def values(data,key):return {float(r[key])for r in data}


def forced(t):
    require({k:len(v)for k,v in t.items()}==GATE,'force coverage')
    for k in FORCED:
        for r in t[k]:
            if float(r['VIN'])>16.:continue
            verify.slew_limits(r)
            if float(r['fall_rate'])<=.25:verify.recommended(r)
            require(close(r['absolute_spare_V'],min(.3-float(r['above_VIN_V']),.3+float(r['EN_low']))),
                    'absolute EN arithmetic')
    a=t['independent-EN']
    require(any(float(v['R126_ohm'])==2255. for v in a),'former 2.2k corner')
    for name in ('thresholds','thresholds4'):
        q=t[name]
        require(all(float(r['VDD_V_max'])<36 and float(r['OUTA_V_max'])<25
                    and float(r['INA_V_max'])<6.5 for r in q),'static bias')
    require(any(float(r['VIN'])==60 and float(r['EN_before_release'])>.3 for r in t['slew']),
            'retained 60 V challenge')


def life(q):
    for r in q:
        x=lambda k:float(r[k])
        calculated=x('initial')+x('ppm_K')*x('delta_K')*1.e-6+x('life_budget')+x('contact_ohm')/x('ohm')+x('extra')
        require(close(calculated,x('total'),1.e-9) and close((x('installed')-calculated)*1.e6,x('spare_ppm'),.0001)
             and str(calculated<=x('installed'))==r['inside'],'life allowance')
        if x('extra')==0:require(x('spare_ppm')>0,'installed ageing')
    require(any(r['inside']=='False'for r in q),'excess ageing')


def direct(q):
    require(Counter(float(r['VIN'])for r in q)=={16:24,24:24,40:24,60:24},'upper pulse coverage')
    for r in q:
        if float(r['VIN'])<=24:
            verify.slew_limits(r)
        else:
            require(float(r['EN_before_release'])>.30,'lost early gate failure')
    require(any(float(r['INA_min'])<-.3 for r in q),'lost INA failure')


def stationary(q):
    selected=[]
    for r in q:
        x=lambda k:float(r[k])
        low=x('warning_OD_V')-x('cut_V')-(x('DC_tap_mV')+x('PWM_lag_mV'))*.001
        top=8.-x('high_warning_V')-(x('DC_tap_mV')+x('PWM_lead_mV'))*.001
        require(close(x('low_spare_mV'),low*1.e3,.0001)and close(x('high_spare_mV'),top*1.e3,.0001),
                'static warning')
        if (r['network']=='candidate' and r['spread']=='selected43'and x('leg_age_ppm')==2000
            and x('R125')==19100 and x('Vgs')==2.4 and x('EN_floor')==1.25 and x('KP')==0 and x('offset_mV')==5):
            selected.append(r)
    require(len(selected)==3 and positive(selected,'high_spare_mV low_spare_mV')and
            high(selected,'min_logic_V')<3.11605 and mm(selected,'low_3V_spare_mV')<0,
            'installed warning and 3 V adverse')
    return selected


def candidates(q):
    return [r for r in q if r['network']=='candidate'and float(r['logic_V'])==3.11605 and
            float(r['C134_nom_nF'])==5.1 and float(r['C141_nom_nF'])==2.2]


def kink(q):
    rows=candidates(q)
    require(len(rows)==1024 and positive(rows,'spare_3_us sense_at3_mV gate_at3_mV')and
        values(rows,'gate_feed_pF')=={0.,6.,12.,60.}and
        values(rows,'fall_V_us')=={.00025,.02,.10,.25},'fixed network solution')
    for r in q:
        require(close(r['spare_3_us'],float(r['instant_us'])-3.,2.e-4)and
            close(r['spare_22_us'],float(r['instant_us'])-2.2,2.e-4),'extinction time')
    require(any(float(r['spare_3_us'])<0 for r in q if r['network']=='prior'),'former circuit')


def collapse(q):
    for r in q:
        age,event=min((float(r[k+'_us']),k)for k in ('PAST','XY','CORE','overcurrent','guardedXY','EN','sense')
                      if float(r[k+'_us'])>=0)
        require(age>0 and close(age,r['first_us'])and event==r['cause']and float(r['unresolved'])==0,
                'first loss')


def timing(rows,slow):
    require(Counter(r['network']for r in slow)==dict(prior=14,interpolated=4,candidate=84,stack=84),
            'timing families')
    require(len(rows)==10*len(slow),'timing cross')
    sign=next(a for a in monitor_check.assembled() if a['series']=='independent' and
              a['PLTU_ppm']==a['KOA_ppm']==2000)
    keys=set()
    for r in rows:
        i=int(r['case'])
        q=slow[i]
        n=lambda k:float(q[k])
        x=lambda k:float(r[k])
        action=(i,x('delay_us'),x('logic_V'))
        require(action not in keys and x('delay_us')in (1.3,2.2,2.45,3.,10.)and
                x('logic_V')in (3.,3.11605),'timing coverage')
        keys.add(action)
        if r['network']!='prior':
            require(x('lag_mV')==40. and close(x('late_warning_V'),sign['OD_V'if x('logic_V')>3. else 'low_V'],1e-8),
                      'warning basis')
        else:
            require(x('lag_mV')==35.,'legacy basis')
        threshold=x('late_warning_V')-(x('tap_penalty_mV')+x('lag_mV'))*.001
        t=max(0.,(n('initial_V')-threshold)/n('fall_V_us'))
        a=min(n(k+'_us')for k in ('PAST','XY','CORE','overcurrent','guardedXY')if n(k+'_us')>=0)
        a-=1000./n('primary_kHz')+.025
        b=min(n('EN_us'),n('sense_us'))-.05
        margin=min(a,b)-x('trigger_us')-x('delay_us')
        require(r['network']==q['network'] and r['cause']==q['cause']and x('tap_penalty_mV')==8 and
            close(x('rate_V_us'),n('fall_V_us'))and close(x('threshold_V'),threshold)and
            close(x('trigger_us'),t,8.e-5/max(n('fall_V_us')*100,1.))and
            close(x('earliest_switch_us'),a,1.e-4)and close(x('earliest_enable_us'),b,1.e-4)and
            close(x('spare_us'),margin,.0002)and
            close(x('six_V_us'),(threshold-6.)/n('fall_V_us')-x('delay_us'),.0002),
            ('timing arithmetic',action))
        if r['network']!='prior'and x('logic_V')==3.11605 and x('delay_us')<=3:
            require(x('spare_us')>0,'first rail departure')
    require(any(r['network']=='prior'and float(r['spare_us'])<0 for r in rows)and
            any(r['network']=='stack'and float(r['logic_V'])==3.11605 and
                float(r['delay_us'])==3 and float(r['six_V_us'])<0 for r in rows)and
            any(r['network']=='stack'and float(r['delay_us'])==10 and float(r['spare_us'])<0 for r in rows),
            'adverse timing controls')


def trip(q):
    for r in q:
        clear=float(r['HS_off_floor'])==0 and float(r['minimum_effective_off_spare_ns'])>=0
        require(str(clear)==r['clear'],'HS floor')
        if r['name']=='rated':
            require(clear and float(r['delay_us'])==20 and float(r['IN_nA'])==50 and
                    float(r['peak_A'])<=1.25,'delay limit')
        x=lambda k:float(r[k])
        require(close(x('R133')+x('R185'),x('R133_total'))and x('R185')==9976.45 and
           x('mid_pF')=={'mid00':0,'mid15':15}.get(r['name'],1),'R185 network')
    require(len([r for r in q if r['name']=='extendedKOA'])==58 and
            all(r['clear']=='True'for r in q if r['name']=='extendedKOA'),'late extended KOA')
    require(len([r for r in q if r['name']=='rated'])==58 and
            any(r['name']=='long'and r['clear']=='False'for r in q),'late control')


def route(q):
    require(Counter(v['matrix']for v in q)==dict(fine=48,process=48),'VIN matrices')
    require(positive(q,'absolute_mV powered_mV warning_spare_us low_logic_spare_us')and
            high(q,'R812_lag_mV')<=8 and high(q,'max_local_V')<=16 and
            values(q,'explicit_ohm')=={120014.3} and values(q,'mid_pF')=={1} and values(q,'input_pF')=={25}and values(q,'monitor_mA')=={1.084},'physical route')
    for r in q:
        x=lambda k:float(r[k])
        require(close(x('warning_spare_us'),x('first_6V_us')-x('R812_latest_us')-3)and
            close(x('low_logic_spare_us'),x('first_6V_us')-x('R812_low_latest_us')-3),
            'route timing')
    require(high(q,'max_rise_V_us')>.020 and high(q,'max_fall_V_us')>.25,'slew misses')


def surge(q):
    require(Counter(a['mode']for a in q)==dict(normal=204,off=24,low=24,stuck=24,open=24),
            'pulse coverage')
    for r in q:
        x=lambda k:float(r[k])
        require(close(x('TVS_spare_A'),38.6-x('TVS_A'))and close(x('U121_voltage_room'),60.-x('peak_U121_V'))
              and close(x('U121_abs_spare'),65.-x('peak_U121_V'))and
              close(x('sense_absolute'),min(.3+x('INA_min'),6.5-x('INA_max')))and
              close(x('EN_abs_spare'),min(.3+x('EN_min'),.3-x('EN_aboveVIN'))),'pulse arithmetic')
    require(any(v['mode']=='low'and float(v['peak_U121_V'])>40 and float(v['TVS_A'])>38.6 for v in q)
      and any(v['mode']=='normal'and float(v['peak_VDS_V'])>200 for v in q),'unqualified pulse')


def validate(s):
    require({k:len(q)for k,q in s.items()}==SIZES,'watch coverage')
    require(max(float(q['lag_mV'])for q in s['ripple']if float(q['VIN'])<=7.)<=40.,
            'warning allowance')
    life(s['age'])
    monitor_check.check(s['monitor'],s['pickup'],s['levels'])
    direct(s['direct'])
    stationary(s['stationary'])
    trim(s['trim'],s['stationary'])
    kink(s['kink'])
    for k in ('slow','collapse'):collapse(s[k])
    timing(s['time'],s['slow'])
    route(s['vin-route'])
    trip(s['trip'])
    surge(s['surge'])
    require(positive(s['leak'],'margin_to_30mV')and
            any(r['stack']=='selected43'and float(r['source'])==16 and
                float(r['minimum_parallel_Mohm'])==640 for r in s['leak']),'board leakage')
    require(positive(s['coupled'],'EN_abs_spare terminal_VIN_spare terminal_U123_spare EN_low_VIN_ge3V5')
            and high(s['coupled'],'EN_minus_VIN_ge3V5')<0 and high(s['coupled'],'active_rise_V_us')<=.020
            and high(s['coupled'],'active_fall_V_us')<=.25,'coupled input')
    require(positive(s['enable'],'EN_operating_mV EN_absolute_mV EN_moving_mV moving_1V25_spare_mV '
                 'AG_PG_abs_mV warning_min_mV'),'moving rail')
    require(all(high(s['spice'],k)<1.e-5 for k in ('pvin_ohm','tap_ohm','sense_ohm','Q121_ohm')),
            'harmonic cross-check')
    for k in ('inlet','low','controls','resolution'):edge(s[k])
    require(mm(s['inlet'],'rise_V_us')>.020 and high(s['inlet'],'fall_V_us')>.25 and
            high(s['inlet'],'pvin_max_V')>16 and mm(s['inlet'],'return_rec_mV')<0,
            'instantaneous misses')
    require(any(float(r['Ipp_spare'])<0 for r in s['clamp-pilot'])and
            any(float(r['VDS_V'])>200 and float(r['local_nF'])==100 for r in s['clamp-damping']),
            'negative damping')
    zener(s['zener'])
    ingress(s['ingress-edges'],s['ingress'])
    lead(s['tvslead'])
    protected(s['protected'],s['tvslead'])
    passive(s['risefloor'],s['inlet'])
    for key in ('clamp-pilot','clamp-damping'):
        for r in s[key]:
            limit={'110/max':8.5,'110/min':8.5,'90/max':10.3,'60/max':15.5,'48/max':19.4}[r['TVS']]
            require(close(200.-float(r['VDS_V']),r['VDS_spare'])and
                    close(limit-float(r['I_D105']),r['Ipp_spare']),'pulse gate')


def zener(q):
    keys=set()
    for r in q:
        x=lambda k:float(r[k])
        high=x('corner')>0
        kind=r['grade']
        base={'A':(23.76,24.24),'C':(22.8,25.6)}[kind][high]
        delta=x('ambient')-25.
        alpha=22. if delta*x('corner')>=0 else 18.4
        anchor=base+delta*.001*alpha
        rdif={1.:220.,5.:30.}[x('slope_at_mA')]
        key=(kind,delta,x('point'),high,rdif)
        require(key not in keys and x('corner')in (-1.,1.)and delta in (-80.,0.,125.)and
                x('point') in (60,96,97,98,99) and close(anchor,x('Vz_at_5mA'))and
                rdif==x('Rdif_ohm') and x('leakage_uA')==(.05 if delta==0 else 1.) and
                close(x('intercept_V'),anchor-rdif*.005)and x('Cd_pF')==55.,'Zener coverage')
        keys.add(key)
        if x('VIN')<=24.:
            verify.slew_limits(r)
            verify.recommended(r)
        else:
            require(x('EN_before_release')>.3,'lost early turn-on stress')
    for grade in ('A','C'):
        require(Counter(float(r['VIN'])for r in q if r['grade']==grade)=={16:24,24:12,40:12,60:12},
                'Zener voltages')


def ingress(edges,points):
    keys={(g,i)for g in ('fast','cold')for i in (16,17,19,21,22,23)}
    index=lambda r:(r['group'],int(r['row']))
    require({index(r)for r in edges}==keys,'inlet families')
    dark={k:[]for k in keys}
    for row in points:dark[index(row)].append(row)
    counts=Counter(index(r)for r in points)
    for r in edges:
        n=lambda k:float(r[k])
        require(counts[index(r)]==int(r['samples_saved'])and n('monitor_mA')==1.084 and
                n('power_W')==6.02875 and n('C134_pF')==5100 and n('R133')==43200,
                'inlet trace')
        from input_ingress import MARKERS
        saved=dark[index(r)]
        time=lambda q:float(q['time_after_source_edge_us'])
        pairs=list(zip(saved,saved[1:]))
        require(float(saved[0]['VIN5_V'])>10. and float(saved[-1]['VIN5_V'])<5.88 and
                all(time(q)<time(w)for q,w in pairs)and
                close(mm(saved,'F1_V'),n('minimum_F1_during_edge_V')),'edge order')
        def reconstruct(level,col='VIN5_V'):
            a,b=next(((a,b)for a,b in pairs if float(a[col])>=level>float(b[col])),(None,None))
            require(a is not None,'missing bracket')
            slope=float(a[col])-float(b[col])
            ratio=(float(a[col])-level)/slope
            return time(a)+ratio*(time(b)-time(a)),time(b)-time(a)
        origin=0. if int(r['row'])in (16,17)else reconstruct(12.,'F1_V')[0]
        require(close(origin,n('event_us'),1.e-4),'F1 origin')
        for level in (*MARKERS,6.,5.88):
            instant,dt=reconstruct(level)
            require(close(instant-origin,n(f'VIN5_{level}_us'),1.e-4)and
                        close(dt,n(f'bracket_{level}_us'),1.e-4),'threshold receipt')
        for v in map(str,MARKERS):
            spare=n('VIN5_6.0_us')-n('VIN5_'+v+'_us')-n('bracket_6.0_us')-n('bracket_'+v+'_us')
            require(close(spare,n('to6V_from_'+v+'_us'),1.e-4),'bracket arithmetic')


def lead(q):
    for r in q:
        x=lambda k:float(r[k])
        require(close(x('image_nH'),x('trace_nH')+x('via_nH'))and x('nearest_GND_mm')>0,
                'lead arithmetic')
        if r['candidate']=='candidate':
            require(x('lead_mm')<5. and x('via_nH')==0. and x('image_nH')<1. and
                    x('second_GND_mm')<4.,'secondary suppression loop')
        else:
            require(r['candidate']=='117 and 152' and x('lead_mm')>32 and x('image_nH')>8.,
                    'prior D105 loop')
    for w in (1.,.90,.80):
        require(sum(float(r['width'])==w for r in q)==2,'D105 widths')


def trim(q,reference):
    from input_trim import trials
    for r,expected in zip(q,trials(reference),strict=True):
        require(r=={k:format(v,'.9g') if isinstance(v,float)else str(v)
                    for k,v in expected.items()},'trim capture')
    choice=[r for r in q if r['extra_ohm']=='56']
    require(len(choice)==8 and mm(choice,'rise_spare_mV')>0 and
            high(choice,'to6V_3_ns')<0<high(q,'to6V_3_ns')and
            mm(q,'rise_spare_mV')<0 and high(q,'low3_spare_mV')<0,'series risks')


def within(q,rise):
    return [r for r in q if float(r['source'])<=16 and float(r['Z'])<=.10 and
            float(r['rise_us'])==rise and float(r['raw_min'])>=12 and float(r['raw_max'])<=16]


def protected(q,leads):
    from itertools import product
    matrix={r['candidate']:r for r in leads if r['width']=='0.8'}
    profiles={'short':(.10,1.,.35,6.,22.,30.),'long':(.25,10.,1.56,6.,26.99,220.),
              'fast':(.1,1.,.35,20.,26.99,220.),'full':(.1,1.,1.56,6.,22.,30.),
              'loss':(.10,10.,.35,20.,26.99,220.),'slow':(1.,10.,1.56,20.,22.,30.)}
    expected={(v,p,b,k,.1,0.,.025)for v,p,b,k in product((24,36,40,60,101,177),profiles,(4,24),matrix)}
    expected.update((v,p,4,k,.1,0.,.005)for v,p,k in product((40,101,177),('long','loss'),matrix))
    expected.update((v,p,4,'candidate',t,i,.025 if t<50 else .125 if t<=500 else .25)
        for v,p,t,i in product((14,16),profiles,(.1,20,200,500,1000,2000),(0.,.75,.90)))
    require(len(q)==len(expected),'pulse profile')
    for r in q:
        x=lambda k:float(r[k])
        key=(x('source'),r['profile'],x('body_return_nH'),r['route'],x('rise_us'),x('display_A'),x('step_us'))
        require(key in expected,'pulse duplicated')
        expected.remove(key)
        leg=matrix[r['route']]
        k='Z wire_uH Cscale delay_us D122_ref_V D122_slope'
        require(tuple(x(a)for a in k.split())==profiles[r['profile']]and
                r['projection']==leg['projection']and x('image_nH')==float(leg['image_nH'])and
                close(x('lead_nH'),x('image_nH')+x('body_return_nH'))and
                x('local_nF')==0 and r['decision']=='HOLD','pulse route')
        for margin,upper,current in (
             ('VDS_spare',200.,'VDS_V'),('Ipp_spare',8.5,'I_D105'),
             ('F101_800mA',.79,'peak_F101'),('F1_1800mA',1.79,'peak_F1'),
             ('RMS_600mA',.59,'F101_RMS'),('D101_margin',.700,'D101_drop'),
             ('D101_720',.72,'D101_drop'),('D101_rev',150.,'reverse_D101'),
             ('VIN5_max_spare',16.,'peak_U121'),('VIN5_recommended',60.,'peak_U121'),
             ('VIN5_absolute',65.,'peak_U121'),('D103_spare',38.6,'I_D103')):
            require(close(x(margin),upper-x(current)),'pulse '+margin)
        width=80. if r['profile']=='fast'and x('source')>16. else 20.
        require(x('pulse_us')==width and close(x('source_interval_us'),120.+width+2.*x('rise_us'))and
            close(x('F101_RMS')**2*x('source_interval_us')*1.e-6,x('F101_A2s'),1.e-7),'pulse integral')
    require(not expected,'missing profiles')
    for rise in (20.,200.,500.,1000.,2000.):
        cases=within(q,rise)
        require(cases,'valid F1 witnesses')
        if rise==20.:
            require(mm(cases,'F101_800mA')<0 and mm(cases,'F1_1800mA')<0 and
                    mm(cases,'D101_margin')<0 and high(cases,'slew_up')>.020,'in-service adverse')
        if rise>=1000.:
            require(len(cases)==24 and positive(cases,'F101_800mA F1_1800mA D101_margin RMS_600mA')
                 and high(cases,'slew_up')<.020 and high(cases,'slew_down')<.250,'slow ramps')
    fault=[r for r in q if r['route']=='candidate' and float(r['source'])>=40.]
    require(mm(fault,'Ipp_spare')<0 and mm(fault,'D103_spare')<0 and
             mm(fault,'VDS_spare')<0,'suppression fault witnesses')


def passive(q,events):
    conflicts=Counter()
    for r,e in zip(q,events,strict=True):
        x=lambda k:float(r[k])
        rise=2.*x('edge_ns')
        peak=float(e['ILpk_A'])
        shared,common={'short':(.5,30.),'middle':(1.,150.),'long':(3.,600.),'resonant':(.5,600.)}[e['profile']]
        room=rise*rise*x('moment')
        loss=shared*rise*x('square_floor')
        peak2=peak+(x('VIN')-5.-(.150+.042)*x('load_A'))/14.08*rise*.001
        stored=.5*common*((peak+peak2)*.5)**2
        supported=peak2<=1.25 and float(e['off_ns'])-rise>=130. and float(e['pvin_min_V'])>3.5
        require(all(close(x(k),e[k])for k in ('bank','VIN','load_A','edge_ns','kHz'))and
                r['profile']==e['profile']and x('shared_pH')==common and close(x('continued_peak_A'),peak2)and
                close(x('resistive_floor_pJ'),loss)and close(x('allowed_pJ'),.270*room,1.e-4)and
                close(x('magnetic_pJ'),stored,1.e-4)and close(x('required_delta_V_us'),(loss+stored)/room)and
                r['supported_timing']==str(supported)and r['conflict']==str(supported and loss+stored>.270*room),
                'passive commutation')
        if r['conflict']=='True':conflicts[x('edge_ns')]+=1
    require(conflicts=={3.:180,10.:135,30.:66},'commutation conflicts')


def challenge(s,t):
    mutations=[('monitor','lag_mV','-10'),('pickup','bound_mV','100'),
        ('pickup','R812','100000'),('pickup','R821','14.3'),('trip','mid_pF','0'),
        ('trip','R185','10000'),('age','total','1'),('direct','EN_before_release','1'),
        ('enable','EN_operating_mV','-1'),('ingress-edges','to6V_from_6.748322_us','1000'),
        ('kink','spare_3_us','-10'),('leak','margin_to_30mV','-1'),
        ('coupled','active_rise_V_us','.020001'),('vin-route','R812_lag_mV','9'),
        ('trip','minimum_effective_off_spare_ns','-1'),('time','spare_us','1000'),('time','lag_mV','5'),
        ('ingress','VIN5_V','0'),('ingress-edges','event_us','200'),('ripple','lag_mV','99'),
        ('surge','TVS_A','1000'),('clamp-pilot','VDS_V','0'),
        ('trim','to6V_3_ns','3'),('protected','lead_nH','9'),('protected','F101_800mA','3'),('protected','projection','unrouted'),
        ('risefloor','required_delta_V_us','0'),('zener','Vz_at_5mA','20'),('tvslead','image_nH','9'),('stationary','low_spare_mV','0'),
        ('slew','above_VIN_V','.301'),('thresholds4','INA_V_max','9')]
    for name,field,value in mutations:
        check,data=(forced,t)if name in t else(validate,s)
        seq=data[name]
        require(field in seq[0] and seq[0][field]!=value,name+' mutation setup')
        probe=[dict(seq[0],**{field:value}),*seq[1:]]
        try:check(dict(data,**{name:probe}))
        except ValueError:continue
        raise ValueError('accepted displaced '+field)
    return len(mutations)


def stats(s,t):
    def emit(key,rows,fields,upper=False):
        for field in fields.split():
            pick=max if upper else min
            i=pick(range(len(rows)),key=lambda j:float(rows[j][field]))
            yield dict(study=key,count=len(rows),measure=field,extreme=pick.__name__,
                       amount=rows[i][field],index_in_subset=i)
    forceds=[r for key in FORCED for r in t[key]if float(r['VIN'])<=16]
    yield from emit('all EN',forceds,'absolute_spare_V')
    yield from emit('active EN',[r for r in forceds if float(r['fall_rate'])<=.25],'active_margin_V')
    yield from emit('late turn-off',[r for r in s['trip']if r['name']=='rated'],'minimum_effective_off_spare_ns')
    yield from emit('turn-off kink',candidates(s['kink']),'spare_3_us gate_at3_mV sense_at3_mV')
    yield from emit('steady',stationary(s['stationary']),'high_spare_mV low_spare_mV low_3V_spare_mV')
    yield from emit('moving',s['enable'],'EN_operating_mV AG_PG_abs_mV warning_min_mV')
    for delay in (1.3,2.2,2.45,3.,10.):
        q=[r for r in s['time']if float(r['delay_us'])==delay and r['network']!='prior'and float(r['logic_V'])==3.11605]
        yield from emit('timing '+str(delay),q,'spare_us guarded_raw_period_us six_V_us')
    yield from emit('coupled',s['coupled'],'active_rise_V_us active_fall_V_us',True)
    yield from emit('native input',s['vin-route'],'absolute_mV powered_mV warning_spare_us low_logic_spare_us')
    yield from emit('native input',s['vin-route'],'max_rise_V_us max_fall_V_us R812_lag_mV',True)
    for field in ('rise_margin','fall_margin','peak16_spare_mV','return_rec_mV','return_abs_mV','first_bound'):
        q=s['inlet']
        count=sum(float(r[field])>.020 if field=='first_bound'else float(r[field])<0 for r in q)
        yield dict(study='pointwise slew',count=len(q),measure=field,extreme='misses',amount=count,index_in_subset='')
    for dt in (3.,10.,30.,80.):
        q=[r for r in s['risefloor']if float(r['edge_ns'])==dt and r['supported_timing']=='True']
        yield from emit(f'passive edge {dt}',q,'zero_R_ceiling_pH with_R_ceiling_pH')
    for grade in ('A','C'):
        q=[r for r in s['zener']if r['grade']==grade and float(r['VIN'])<=16]
        yield from emit('D122 '+grade,q,'absolute_spare_V active_margin_V')
    for k in ('normal','low','stuck','off','open'):
        for v in sorted(values(s['surge'],'source_V')):
            q=[r for r in s['surge']if r['mode']==k and float(r['source_V'])==v]
            if q:yield from emit(f'{k} {v} V',q,'peak_U121_V peak_VDS_V TVS_A',True)
    for direction in ('late','early'):
        yield from emit('signed pickup '+direction,[r for r in s['pickup']if r['direction']==direction],
                        'bound_mV interp_mV',True)
    for rise in (20.,200.,500.,1000.,2000.):
        q=within(s['protected'],rise)
        yield from emit('12-16 V at F1 '+str(rise),q,
                'F101_800mA F1_1800mA RMS_600mA D101_margin VIN5_max_spare')
        yield from emit('12-16 V at F1 '+str(rise),q,
                'peak_F101 peak_F1 D101_drop F101_RMS slew_up slew_down',True)
    for v in sorted(values(s['protected'],'source')):
        q=[r for r in s['protected']if r['route']=='candidate' and float(r['source'])==v]
        if v<=16:
            yield from emit(f'input ramp {v}',q,'F101_800mA F1_1800mA RMS_600mA VIN5_max_spare D101_margin VIN5_min')
        yield from emit(f'front {v}',q,'peak_U121 VDS_V I_D105 I_D103 slew_up slew_down',True)
    for k in ('117 and 152','candidate'):
        yield from emit('D105 '+k,[r for r in s['tvslead']if r['candidate']==k],'lead_mm image_nH',True)


def capture(name,data,update):
    p=HERE/('watch-'+name+'-HOLD.csv')
    buf=io.StringIO()
    rows=list(data)
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    if update:p.write_text(buf.getvalue())
    require(p.read_text()==buf.getvalue(),'stale '+name)
    return p


def main(update=False):
    s={k:get(k,prefix='watch-')for k in SIZES}
    t={k:get(k,HERE/'gate','')for k in GATE}
    validate(s)
    forced(t)
    refused=challenge(s,t)
    guard_check.main(update)
    summary=capture('summary',stats(s,t),update)
    tracking=capture('installed',monitor_check.assembled(),update)
    files=[HERE/'bindings-HOLD.csv',HERE/'pwm-manifest-HOLD.csv',summary,tracking]
    files.extend(HERE/('watch-'+k+'-HOLD.csv')for k in (*s,*guard_check.TAGS))
    files.extend(HERE/'gate'/(k+'-HOLD.csv')for k in t)
    capture('manifest',(dict(path=p.relative_to(HERE),sha256=sha(p))for p in files),update)
    print(sum(SIZES.values()),'warning and inlet rows,',sum(GATE.values()),'gate rows,',refused,
          'mutation refusals. Pointwise slew and surge remain HOLD.')


if __name__=='__main__':main(sys.argv[1:]==['--write'])
