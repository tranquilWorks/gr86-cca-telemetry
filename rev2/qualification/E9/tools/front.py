"""State-dependent feed sensitivity. Resistance and diode assumptions require captures."""
from pathlib import Path
from itertools import product
import csv,json,math,sys
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home/'bench/first-article'))
from input_path import d101_ok, illustrative_return
pins=json.load(open(home/'checks/pins.json'))
parts=json.load(open(home/'parts.json'))
for ref,value in {'R102':'3.3M','R103':'169k','R115':'20M','R116':'20M','R1121':'590k',
        'R1122':'24.3k','R1123':'14.7k','R1131':'3.01k','R133':'180k','R134':'10k','R135':'1.5M'}.items():
    assert parts[ref]['Value'].startswith(value)
assert pins['R1131']=={'1':'DISPLAY_DIV_RTN','2':'GND'}
assert pins['F101']['1']==pins['F1101']['1']=='RAW_12V'
def diode(i,temp,stress):
    # S5J Fig.3 inspired log-I sensitivity, with assumed temperature coefficient.
    # 1.15 V at 5 A / 25 C is a separate stress, no hot/cold guarantee.
    return 1.15 if stress else .80+.055*math.log(i)-.0017*(temp-25)
def sweep():
    for e,temp,stress in product([-1,0,1],[-20,25,85],[0,1]):
        # aligned high and low threshold stresses. Resistances in kOhm.
        hi,lo=1+e*.001,1-e*.001
        rt,rb,rf=3300*hi,169*lo,40000*(1+.01*e)
        fall=.5+.0075*e
        rise=fall+{-1:.020,0:.025,1:.032}[e]
        dt=590*hi
        db=(24.3+14.7+3.01)*lo
        gate={-1:13.1,0:11,1:7.2}[e]
        for mode,retained,run in [('cold',0,False),('running dropout',0,True),('partial',5,False)]:
            v=fall if run else rise
            # KCL at UV. In operation VG = Vrect - IQ*RQ + boost.
            main=.80 if run else .01
            screen=1 if run else .01
            main_uv=(v*(1+rt/rb+rt/rf)+rt*e*1e-5-rt/rf*(gate-main*.10 if run else retained))/(1+rt/rf if run else 1)
            screen_uv=v*(1+dt/db)+e*dt*1e-5
            main_ov=fall*(1+576*lo/(14.7*hi))
            screen_ov=fall*(590*lo+24.3*lo+17.71*hi)/(17.71*hi)
            # U123 / 5V_EN. 2.2k pullup loaded by R125+R126.
            vt=(.400 if run else .4055)*(1+e*.01)
            uv5=vt*(1+180*hi/(10*lo)+180*hi/1500)/(1+(180*hi/1500*20/22.2 if run else 0))
            efuse=1.2*(1+e*.05)*(1+137*hi/(26.9*lo))
            common=(main+screen)*.10
            d1=diode(main,temp,stress)
            d2=diode(screen,temp,stress)
            # Main fuse .12, MOSFET .10, R110 + filter .05. Screen fuse .12,
            # pass .10, eFuse .18 and cable .20. All are trial loss allocations.
            min1=common+main*.12+d1+max(main_uv,uv5+main*.15)
            min2=common+screen*.12+d2+max(screen_uv,efuse+screen*.10,7+screen*.48)
            for supply in (8.3594815,10,12,14,16):
                a=supply-common-d1-main*.12
                b=supply-common-d2-screen*.12
                local=a-.15*main
                remote=b-.48*screen
                ignition=supply*.33-.015
                yield dict(mode=mode,corner=e,temp_C=temp,stress=stress,F1_V=supply,common_drop_V=common,
                    D101_V=d1,D1111_V=d2,post_D101_V=a,post_D1111_V=b,main_uv_V=main_uv,display_uv_V=screen_uv,
                    main_ov_V=main_ov,display_ov_V=screen_ov,gate_V=a-.10*main+gate if run else retained,
                    main_transition_F1_V=min1,display_transition_F1_V=min2,U123_V=uv5,U121_if_on_V=local,
                    efuse_uv_V=efuse,J705_remote_if_on_V=remote,ignition_div_V=ignition,
                    main_static=ignition>1.2 and supply>=min1 and a<main_ov,
                    screen_static_if_enabled=ignition>1.2 and supply>=min2 and b<screen_ov,
                    gate_delay_ms=0 if run else {-1:22,0:32,1:45}[e],display_qualification_ms=500)
rows=list(sweep())
with (home/'checks/46c/front.csv').open('w') as f:
    w=csv.DictWriter(f,list(rows[0]))
    w.writeheader()
    for r in rows:w.writerow({k:round(v,7) if type(v)==float else v for k,v in r.items()})
for mode in ('cold','running dropout','partial'):
    r=next(r for r in rows if r['mode']==mode and r['temp_C']==25 and r['corner']==0 and not r['stress'])
    print(mode,*(round(r[k],4) for k in ('main_uv_V','display_uv_V','main_transition_F1_V','display_transition_F1_V')))
    if mode=='cold':
        assert abs(r['main_uv_V']-10.81979)<.0001 and abs(r['display_uv_V']-7.90)<.01
assert not any(r['main_static'] for r in rows if r['mode']=='cold' and r['F1_V']<9)
assert any(r['main_static'] for r in rows if r['mode']=='cold' and r['F1_V']==14)

# Time-ordered threshold screen. Switch to a conservative full-load dropout
# bound after gate turn-on. That bound does not authorize the diode drop to
# change before SENSE. The final return is checked separately below.
def replay(cold,loaded,target,rise_ms,repeat):
    main=screen=False
    good=display_good=0
    starts=losses=0
    steps=[(14,650),(6,100)]
    if repeat:steps.extend([(14,80),(7,120),(14,700),(6,100)])
    steps.extend([(target,rise_ms),(target,1200)])
    old=14
    last_main=last_display=None
    time=0
    for j,(volts,span) in enumerate(steps):
        for step in range(1,span+1):
            time+=1
            supply=old+(volts-old)*step/span
            gate=loaded if main else cold
            if supply<gate['main_transition_F1_V']:
                losses+=int(main)
                good=display_good=0
                main=screen=False
            elif not main:
                good+=1
                if good>=cold['gate_delay_ms']:
                    main=True
                    starts+=1
                    last_main=time
            if main and supply>=loaded['display_transition_F1_V']:
                display_good+=1
                if not screen and display_good>=500:
                    screen=True
                    last_display=time
            else:display_good=0;screen=False
        old=volts
    return dict(corner=cold['corner'],temp_C=cold['temp_C'],fixed_diode=cold['stress'],
        return_V=target,rise_ms=rise_ms,repeated=repeat,starts=starts,dropouts=losses,
        main_on=main,display_qualified=screen,main_ms_from_ramp_end=last_main-time+1200 if main else '',
        display_ms_from_ramp_end=last_display-time+1200 if screen else '')
cases=[]
for c,r in zip([x for x in rows if x['mode']=='cold' and x['F1_V']==12],
               [x for x in rows if x['mode']=='running dropout' and x['F1_V']==12],strict=True):
    for v,ms,repeat in product([10,12,14],[1,100,1000],[False,True]):
        cases.append(replay(c,r,v,ms,repeat))
assert len(cases)==324
for v,miss in [(12,3),(14,0)]:
    at=[x for x in cases if x['return_V']==v]
    assert sum(not x['main_on'] for x in at)==6*miss
    print('F1 return',v,'V, main holds',6*miss,'of',len(at))
with (home/'checks/882/recovery.csv').open('w') as f:
    w=csv.DictWriter(f,list(cases[0]))
    w.writeheader()
    w.writerows(cases)

# Bound the actual low-current drop needed for restart at 12 V. Reapply
# the fixed 1.15 V stress at full load immediately after main turn-on.
recover=[]
for c,r in zip([x for x in rows if x['mode']=='cold' and x['F1_V']==12],
               [x for x in rows if x['mode']=='running dropout' and x['F1_V']==12],strict=True):
    for v,ms,repeat in product([12,12.5],[1,100,1000],[False,True]):
        limit=.75 if v==12 else 1.15
        cold=dict(c,main_transition_F1_V=c['main_transition_F1_V']-c['D101_V']+limit)
        run=dict(r,main_transition_F1_V=r['main_transition_F1_V']-r['D101_V']+1.15,
                 display_transition_F1_V=r['display_transition_F1_V']-r['D1111_V']+1.15)
        case=replay(cold,run,v,ms,repeat)
        case.pop('fixed_diode')
        case.update(D101_start_upper_V=limit,D101_run_upper_V=1.15,D1111_run_upper_V=1.15,
            rise_margin_V=round(v-cold['main_transition_F1_V'],6),
            run_margin_V=round(v-run['main_transition_F1_V'],6))
        if case not in recover:recover.append(case)
assert len(recover)==108 and all(x['main_on'] and x['display_qualified'] and
       min(x['rise_margin_V'],x['run_margin_V'])>0 for x in recover)
with (home/'checks/234/restart.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(recover[0]))
    w.writeheader()
    w.writerows(recover)
print('PASS 108 threshold-only restarts at 12 and 12.5 V, minimum threshold reserve',min(x['rise_margin_V'] for x in recover))

# Independent resistance / TCR, comparator, hysteresis and leakage signs.
# Endpoints maximize the affine / monotonic terms at fixed temperature.
bounds=[]
for temp,state in product((-20,25,60,85),('discharged','retained','running')):
    span=abs(temp-25)
    cases=[]
    for signs in product((-1,1),repeat=9):
        a,b,c,d,e,f,g,h,i=signs
        rt=3300*(1+.001*a)*(1+25e-6*d*span)
        rb=169*(1+.001*b)*(1+25e-6*e*span)
        rf=40000*(1+.01*c)*(1+100e-6*f*span)
        on=state=='running'
        main=.8 if on else .01
        total=1.8 if on else .02
        v=.5+.0075*g+(0 if on else .026+.006*h)
        gate=7.2-.1*main if on else 5 if state=='retained' else 0
        uv=(v*(1+rt/rb+rt/rf)+rt*i*1e-5-gate*rt/rf)/(1+rt/rf if on else 1)
        pre=uv+total*.10+main*.12
        cases.append((pre,rt,rb,rf,v,gate,i))
    for drop in ([1.15] if on else [.75,1.15]):
        low=min(cases)[0]+drop
        high,rt,rb,rf,v,gate,i=max(cases)
        high+=drop
        bounds.append(dict(temp_C=temp,state=state,d101_V=drop,sign_cases=len(cases),
            top_k=rt,bottom_k=rb,feedback_k=rf,comparator_V=v,gate_or_boost_V=gate,
            leakage_nA=i*10,low_V=low,high_V=high,reserve_12_mV=(12-high)*1000))
        if drop==.75 and state=='discharged':
            print('Discharged',temp,'C adverse margin mV',round((12-high)*1000,3))
            if temp==-20:assert abs((12-high)*1000-49.49)<.01
profiles=[]
for temp,volts,ms,repeat in product((-20,25,60,85),(12,12.5,14),(1,100,1000),(False,True)):
    def highest(state,drop):
        return next(r['high_V'] for r in bounds if r['temp_C']==temp and r['state']==state and r['d101_V']==drop)
    for start_drop in (.75,1.15):
        cold,loaded=[max((r for r in rows if r['mode']==mode and r['F1_V']==12),key=lambda r:r['main_transition_F1_V']) for mode in ('cold','running dropout')]
        cold=dict(cold,main_transition_F1_V=highest('discharged',start_drop),temp_C=temp)
        loaded=dict(loaded,main_transition_F1_V=max(highest('running',1.15),loaded['main_transition_F1_V']),
                    display_transition_F1_V=max(r['display_transition_F1_V'] for r in rows if r['mode']=='running dropout'))
        case=replay(cold,loaded,volts,ms,repeat)
        # The historical 'claimed' column is only a threshold prediction.
        supported=volts>=12.5 or start_drop==.75
        assert (case['main_on'] and case['display_qualified'])==supported
        case.update(start_drop_V=start_drop,loaded_drop_V=1.15,claimed=supported,
                    f1_good_from_end_ms=math.ceil(ms*6/(volts-6))-ms)
        profiles.append(case)
for name,study in [('thresholds',bounds),('ramps',profiles)]:
    with (home/f'checks/82e/{name}.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,list(study[0]))
        w.writeheader()
        w.writerows(study)
print('PASS independent-sign threshold controls',len(profiles),'unsupported',sum(not x['claimed'] for x in profiles))

# Test the same instrument limits as the bench inspector on illustrative
# traces. Check each instantaneous F1 bound, even in a slow ramp to 14 V.
# Do not infer SENSE timing from gate feedback. No actual waveform is verified.
screens=[]
for case,load in product(profiles,('sense','after_gate')):
    gate=case['main_ms_from_ramp_end']
    lag=3  # synthetic interval used in the delayed-SENSE regression
    prior_gate=False
    violation=None
    crossing=None
    for t,f1,on,sense,drop in illustrative_return(case,load,lag):
        if f1>=12 and crossing is None:crossing=t
        if (f1>=12 or on) and not d101_ok(f1,drop,prior_gate,sense) and violation is None:
            violation=(t,f1,'gate_to_sense' if on else 'before_gate')
        prior_gate=on
    assert crossing==case['f1_good_from_end_ms']
    outcome=('NO_START' if not case['claimed'] else
             'DROP_OUTSIDE_LIMIT' if violation else 'WITHIN_MODEL')
    record={k:case[k] for k in ('temp_C','return_V','rise_ms','repeated','start_drop_V','loaded_drop_V')}
    record.update(load_edge=load,threshold_pass=case['claimed'],f1_good_ms=crossing,gate_ms=gate,
                  synthetic_sense_ms='' if gate=='' else gate+lag,
                  first_bad_ms=violation[0] if violation else '',
                  first_bad_F1_V=violation[1] if violation else '',
                  first_bad_phase=violation[2] if violation else '',result=outcome)
    screens.append(record)
for load in ('sense','after_gate'):
    group=[r for r in screens if r['load_edge']==load]
    counts=[sum(r['result']==k for r in group) for k in ('WITHIN_MODEL','DROP_OUTSIDE_LIMIT','NO_START')]
    print('D101 synthetic transition',load,'within model, drop outside limit, no start',*counts)
    assert counts==([88,32,24] if load=='sense' else [48,72,24])
    assert all((r['result']=='WITHIN_MODEL')==(r['threshold_pass'] and r['first_bad_ms']=='') for r in group)
folder=home/'checks/631'
folder.mkdir(exist_ok=True)
with (folder/'restart.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(screens[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(screens)
