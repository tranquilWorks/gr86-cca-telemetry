"""Independent mitigation and restart checks. A success retains negative controls."""
from collections import Counter
from itertools import product
from math import isfinite,log1p
from pathlib import Path
import csv,io,sys
from inlet import HERE,require
from input_check import close,get,sha,read
from input_pair import errors
import barrier

COUNTS={'guard':418,'follow':324,'keyed':112,'restart':116,'fresh':46,
        'screen':368,'limit':297,'starve':27,'condition':222,'uvbranch':128,
        'bodies':672,'limiter':223,'limit-long':24}
STATIC=('threshold-range','charge-limit','delivery','duty','mitigation','limiter-static')
TAGS=tuple(COUNTS)+STATIC


def minimum(rows,k):return min(float(x[k])for x in rows)
def maximum(rows,k):return max(float(x[k])for x in rows)
def different(rows,k):return {float(r[k])for r in rows}
def true(r):return r=='True'


def limits(ohm,error,r):
    return 12.*(1.-error)/(ohm*(1.+r)),12.*(1.+error)/(ohm*(1.-r))


def bins():
    # IC bounds for the existing resistor apply at a 1 V IN to OUT
    # differential. Other values deliberately have no supplier credit.
    for k,err,life in product((12.,14.,14.3,14.7),(.05,.10,.15),(.0052,.035)):
        lo,hi=limits(k,err,life)
        # 1.084 mA auxiliary allowance for display-side controller,
        # dividers, leakage. Do not give credit for limiting upstream inrush.
        extra=.001084
        room=.89-extra-hi
        yield dict(kohm=k,err=err,R_tolerance=life,
            IC_at_1V='published bin'if k==12. and err==.05 else 'sensitivity only',
            limit_lo_A=lo,limit_hi_A=hi,aux_A=extra,branch_mA_spare=1000*room,
            after_load_700mA=(lo-.70)*1000,after_load_750mA=(lo-.75)*1000,
            trip_typ_lo_A=1.87*lo+.015,trip_typ_hi_A=1.87*hi+.015,
            fast_delay_typ_ns=250,FLT_typ_us=875,
            room_above_750mA_uF=(lo-.75)*1e6*.47*.20/(25.5*5.5)-.156,
            kMin_for_branch=12.*(1.+err)/((.89-extra)*(1.-life)),
            kMax_for_750=12.*(1.-err)/(.75*(1.+life)),
            decision='HOLD')


def charging():
    # E912 ramp hypotheses with the TI maximum slope and minimum
    # rate retained independently. Equivalent full-power load from t=0.
    for b,c,f,box,load in product(bins(),(.47,1.,2.2),(.2,.5,.8,1.,1.56),
                                     (120.,470.,1000.),(.25,.5,.70,.75,.90)):
        cap=c*f
        slope=25.5*5.5/cap
        slow=23.75*4./cap
        rush=(box+.156)*slope*1.e-6
        total=rush+load
        rated=b['limit_lo_A']
        spare=min(rated,.89-b['aux_A'])-total
        need=min(rated,.89-b['aux_A'])-load
        yield dict(kohm=b['kohm'],IC=b['err'],installation=b['R_tolerance'],
              dvdt_nom_uF=c,ratio=f,remote_uF=box,display_A=load,
              fast_V_s=slope,slow_V_s=slow,min7_ms=7000./slope,max16_ms=16000./slow,
              supply_A=total+b['aux_A'],peak_spare_mA=1000.*(.89-total-b['aux_A']),
              current_spare_mA=1000.*(rated-total),RMS_at_load_mA=1000.*(.74-load-b['aux_A']),
              available_uF=need*1.e6/slope-.156,
              required_timing_uF=(box+.156)*25.5*5.5*1.e-6/need if need>0 else 'no DC reserve',
              unclipped=spare>=0,
              thermal_mode='thermal latch',decision='HOLD')


def delivery(s):
    path=HERE.parent.with_name('E912')/'checks/protection/bounds.csv'
    require(sha(path)=='26b80503f3b3bb761867a66dce60f2343702d9e05408a64b50c5bc58ebe809df',
            'E912 threshold reference')
    t={(r['device'],r['quantity']):(float(r['minimum']),float(r['maximum']))for r in read(path)
          if r['case']=='PCB +50nA'}
    for k in ('screen','limit','condition'):
        for i,r in enumerate(s[k]):
            x=lambda n:float(r[n])
            up=min(x('low_rect')-.005-t['U1103','uv_up_high'][1],
                   x('low_switch')-.055-t['U1101','uv_up_high'][1])
            dn=min(x('low_rect')-.005-t['U1103','uv_down_high'][1],
                   x('low_switch')-.055-t['U1101','uv_down_high'][1])
            ov=min(t['U1103','ov_up_low'][0]-x('high_rect')-.005,
                   t['U1101','ov_up_low'][0]-x('high_switch')-.055)
            room=min(x('low_box')-.055-7.,36.-x('high_box')-.055)
            source=min(x('raw_min')-12.,16.-x('raw_max'))
            main=min(x('F101_800mA'),.59-x('F101_RMS'))
            show=min(x('room_1101'),x('therm_1101'))
            volts=min(up,dn,ov,room,x('VIN5_min')-10.)
            yield dict(table=k,index=i,start_V=up,stay_V=dn,over_V=ov,remote_V=room,at_F1_V=source,
               main_A=main,display_A=show,total_A=x('room_both'),
               display_overshoot_mA=(x('F1101')-x('ceiling'))*1e3 if x('ceiling')<10 else 'no limit',
               controller_range=min(up,dn,ov)>0,conditional=min(volts,source,main,show,x('room_both'),
                  .020-x('slew_up'),.25-x('slew_down'))>=0,decision='HOLD')


def fraction(base,peak,limit):
    if base>=limit:return 0.
    if peak<=limit:return 1.
    return (limit**2-base**2)/(peak**2-base**2)


def duty(s):
    for i,r in enumerate(s['condition']):
        x=lambda k:float(r[k])
        amp=x('display_A')
        base=max(x('early_1101'),amp+.001084+x('bias_mA')*.001)
        peak=x('F1101')
        static=x('box_uF')+1.20*1.56
        d=fraction(base,peak,.74)
        main=fraction(.55,x('peak_F101'),.59)
        exceed=max(peak-.89,x('peak_F101')-.79,x('peak_both')-1.79)
        yield dict(index=i,branch=r['branch'],rise_us=x('rise_us'),plateau_us=x('plateau_us'),
           load_A=amp,base_A=base,F1101_A=peak,F101_A=x('peak_F101'),F1101_RMS_A=x('rms_1101'),
           max_square_F1101=d,max_square_F101_550mA=main,
           combined_duty=min(d,main)if exceed<=0 else 0.,peak_spare=-exceed,
           launch_peak_V_ms=1000.*(.89-base)/static,
           continuous_V_ms=1000.*(.74-base)/static,
           pointwise_spare_mA=1000.*(.74-peak),decision='HOLD')


def check_keyed(q):
    require(len(q)==112 and Counter((r['name'],r['attempt'])for r in q)==
          Counter({(n,str(i)):14 for n,i in product(('native','track','slow','current'),(1,2))}),
          'key coverage')
    require(len({(r['name'],r['supply'],r['key'],r['step_us'],r['attempt'],r['persistent_load'])for r in q})==
           len(q),'key duplicate')
    for r in q:
        x=lambda k:float(r[k])
        require(x('starts')==x('stops')==1 and 0.<x('on_ms')<55.<x('off_ms')<69. and
                x('power_W')==6.02875 and x('samples')>100000 and
                close(x('peak_spare'),.79-x('all_F101'))and close(x('F1_spare'),1.79-x('all_F1'))and
                close(x('loaded_spare'),.59-x('loaded_RMS'))and close(x('D101_spare'),.7-x('D101_worst')),
                'key current')
        if not true(r['persistent_load']):
            require(min(x(k)for k in ('peak_spare','F1_spare','loaded_spare','D101_spare','EN_abs','U123_abs'))>=0
                and x('trigger_min')>=12. and x('trigger_max')<=16. and x('loaded_floor')>=10.
                and x('slew_up')<=.020 and x('slew_down')<=.250,'fresh startup')
    require(sum(true(r['persistent_load'])for r in q)==8 and any(true(r['persistent_load'])and
           r['name']=='native'and r['attempt']=='2' and float(r['peak_spare'])<-.05 for r in q),
           'lost forced repeat load')


def checks_main(s):
    for k in ('guard','follow'):
        q=s[k]
        for r in q:
            x=lambda n:float(r[n])
            require(close(.79-x('peak_F101'),x('F101_800mA'))and
                    close(1.79-x('peak_F1'),x('F1_1800mA'))and close(.59-x('F101_RMS'),x('RMS_600mA'))and
                    close(.70-x('D101_drop'),x('D101_margin'))and
                    close(x('F101_RMS')**2*x('source_interval_us'),x('F101_A2s')*1.e6,.002),
                    'inlet uncertainty or RMS')
            if k=='follow':
                # This probe measures switch plus displacement current. Retain
                # observable overshoot at the otherwise ideal clamp.
                require(x('gate_peak')>0. and x('demand_W')>0 and
                        x('gate_reverse')<=x('gate_peak'),'load and direction')
                if r['name']in ('slow','track'):
                    require(min(x(n)for n in ('F101_800mA','F1_1800mA','RMS_600mA','D101_margin'))>=0.
                         and x('slew_up')<=.020 and x('slew_down')<=.25 and x('VIN5_min')>=10 and
                         x('raw_min')>=12. and x('raw_max')<=16. and not true(r['off']),'tracking response')
    require(len({r['name']for r in s['guard']})==11 and len({r['name']for r in s['follow']})==6
            and different(s['follow'],'demand_W')=={1.15,2.15333333,6.02875},'mitigation groups')
    require(any(float(r['gate_peak'])-float(r['ceiling_A'])>.0002 for r in s['follow'])and
            any(r['off']=='True'and r['name']=='L1000'for r in s['guard']) and
            any(r['name']=='Rh'and float(r['peak_F101'])>1.70 for r in s['guard'])and
            any(r['name']=='current'and float(r['slew_up'])>.05 for r in s['follow']) and
            any(r['name']=='high'and float(r['peak_F101'])>.80 for r in s['follow']),'passive adverse')


def check_display(s):
    for k in ('screen','condition','limit'):
        rows=s[k]
        require({r['decision']for r in rows}=={'HOLD'},'status '+k)
        for r in rows:
            x=lambda n:float(r[n])
            require(close(.79-x('peak_F101'),x('F101_800mA'))and
                    close(.89-x('F1101'),x('room_1101'))and
                    close(.74-x('rms_1101'),x('therm_1101'))and
                    close(1.79-x('peak_both'),x('room_both'))and
                    close(x('rms_1101')**2*x('source_interval_us'),x('branch_A2s')*1.e6,.002)and
                    x('peak_both')<=x('F1101')+x('peak_F101')+.00001 and
                    x('op_attempts')>=1 and x('low_box')>=7.055 and x('high_box')<35.945,'display RMS or sum')
            aux=x('bias_mA')*.001 if k=='condition'else 0.
            require(abs(x('early_1101')-x('display_A')-aux)<.001 and
                    x('high_rect')>=x('low_rect') and x('high_switch')>=x('low_switch'),'display startup')
            require(0.<=x('active_peak')<=x('ceiling')+.000001 and
                 close(x('FLT_typ_spare_us'),875.-x('clipped_us'),.0001)and
                 close(x('fast_spare_A'),x('fast_trip_A')-x('active_peak'))and
                 close(x('fast_trip_A'),1.87*limits(x('kohm'),x('accuracy'),.0052)[0]+.015)and
                 0.<=x('U1101_mJ')<=x('U1101_W')*x('source_interval_us')*.001+.00001,
                 'trip and timer estimates')
            if r['scenario']!='delay':
                lo,hi=limits(x('kohm'),x('accuracy'),.0052)
                require(close(x('ceiling'),lo if r['scenario']=='normal'else hi),'resistor lookup')
            else:require(x('ceiling')==999.,'delay control')
    for name in ('native','main','both','cool'):
        q=[r for r in s['screen']if r['mode_name']==name and r['scenario']!='delay'and
                     float(r['display_A'])==.70 and float(r['raw_min'])>=12. and float(r['raw_max'])<=16.]
        require(q and maximum(q,'F1101')>1.0,'retained display surge '+name)
    require(maximum([q for q in s['screen']if q['scenario']=='delay'],'F1101')>4.,
          'unclipped alternate')
    delivery_test=list(delivery(s))
    require(len(delivery_test)==887 and all(r['controller_range']and r['remote_V']>0 for r in delivery_test),
            'display threshold window')
    for r in s['starve']:
        lo,hi=limits(float(r['R1104_k']),float(r['IC_bound']),.0052)
        require(lo<=float(r['load']) and close(lo,r['limit'])and
                close(float(r['load'])+float(r['DC_spare']),lo) and r['decision']=='HOLD',
                'current-limited dc control')
    for v in (14.,14.3,14.7):
        d=[r for r in s['limit']if float(r['kohm'])==v]
        e=[r for r in s['starve']if float(r['R1104_k'])==v]
        require(len(d)+len(e)==108 and e and different(d,'accuracy')=={.05,.10,.15}and
            any(float(r['accuracy'])==.05 and float(r['F1101'])>.89 and float(r['raw_min'])>=12.
                and float(r['raw_max'])<=16. for r in d),'ILIM controls')
    q=s['condition']
    extended=[r for r in q if r['branch']=='none'and float(r['display_A'])==.70]
    slow=[r for r in extended if float(r['rise_us'])>=4000.]
    native=[r for r in extended if float(r['rise_us'])==2000.]
    require(len(slow)==15 and len(native)==3 and maximum(slow,'F1101')<.89 and
          maximum(slow,'rms_1101')<.74 and maximum(slow,'peak_F101')<.79 and
          maximum(slow,'F101_RMS')<.59 and maximum(slow,'peak_both')<1.79 and
          minimum(slow,'raw_min')>=12. and maximum(slow,'raw_max')<=16. and
          maximum(slow,'slew_up')<=.020 and maximum(slow,'slew_down')<=.250 and
          maximum(native,'F1101')>.89,'common feed test')
    require(different(q,'plateau_us')=={20.,2000.,8000.} and
            all(close(float(r['source_interval_us']),120.+2.*float(r['rise_us'])+float(r['plateau_us']),.001)
                   for r in q),'capture length')
    for k in ('sparse','depleted','quick','open'):
        trials=[r for r in q if r['branch']==k and float(r['display_A'])==.7 and float(r['box_uF'])==120.]
        require(len(trials)==12 and maximum(trials,'F1101')<=.89 and maximum(trials,'peak_F101')<=.79
             and maximum(trials,'peak_W')>2.4 and maximum(trials,'rms_1101')>.74,
             'tracking guards '+k)
    require(any(float(r['display_A'])==.75 and float(r['rms_1101'])>.75 for r in q),'load overrun')


def check_uv(uv,pickup):
    def key(r):return tuple(r[k]for k in ('mid_pF','sense_pF','return_pF','sign'))
    expected={key(r)+(r['direction'],):float(r['bound_mV'])for r in pickup}
    require(len({key(r)for r in uv})==128 and len(expected)==256,'cutoff branch coverage')
    for r in uv:
        x=lambda k:float(r[k])
        require(x('group_count')==1008 and 0<x('norm')<1 and x('delta_mV')>0 and
                x('raw_reciprocity_ohm')>1.e-9 and x('recomputed')>=1 and
                x('reciprocity_ohm')<1.e-9 and x('update_error_ohm')<1.e-9 and
                close(x('bound_delta_S'),1./(33200.-errors(.0045)[0])+1./43200.,1.e-12),'transfer update')
        for direction,limit in (('late',40.),('early',42.)):
            before=expected[key(r)+(direction,)]
            require(close(before,r['prior_'+direction+'_mV']) and
                    close(x(direction+'_spare_mV'),limit-before-x('delta_mV'))and
                    x(direction+'_spare_mV')>0.,'pickup budget')


def check_restart(rows,ideal=False):
    if ideal:
        require(len(rows)==46 and different(rows,'requested_ms')=={0.,1.,2.,8.19,9.}and
          different(rows,'ramp_W')=={3.2},'binary restart coverage')
    else:
        require(len(rows)==116 and different(rows,'pull_uA')=={20.,35.,60.}and
           different(rows,'requested_ms')=={0.,.125,.25,.5,1.,2.,4.,6.,8.19,9.}and
           different(rows,'ramp_W')=={3.2,6.02875},'restart coverage')
    for r in rows:
        x=lambda k:float(r[k])
        # 10 mOhm into 10k leaves one part per million of reset
        # current. Its 90 ms charge pole is a measurable departure from
        # the ideal integrator, so require the early-clock replay too.
        expected=x('requested_ms')if ideal else -90.*log1p(-x('requested_ms')/90.)
        require(x('starts')==x('stops')>=2 and x('unpowered_ms')>30 and
                abs(x('command_ms')-expected)<.002 and
                close(x('peak_spare'),.79-x('peak'))and close(x('rms_spare'),.59-x('RMS')),
                'restart measurements')
        if x('requested_ms')>=8.19 and x('ramp_W')==3.2:
            require(x('starts')==x('stops')==2 and x('peak_spare')>=0 and x('rms_spare')>=0 and x('F1_spare')>=0 and
                   x('D101_spare')>=0 and x('at_command_V')>=10.,'loaded pickup')
    require(any(float(r['requested_ms'])==0 and float(r['peak_spare'])<0 for r in rows),'forced early load')


def check_limiter(groups):
    for name,long in (('limiter',False),('limit-long',True)):
        rows=groups[name]
        for r in rows:
            x=lambda k:float(r[k])
            c=r['tag']
            model,k,lo,hi,cold,hot,iq,fast=barrier.STAGES[c]
            duration=(6060. if long else 140.+2.*x('rise_us'))
            require(x('stage_R')==(hot if r['temperature']=='hot'else cold)
                and close(x('ceiling_A'),hi/.9948)and close(x('quiescent_mA'),iq*1.e3)
                and close(x('source_interval_us'),duration,.00001)
                and close(x('F101_800mA'),.79-x('peak_F101'))and
                close(x('RMS_600mA'),.59-x('F101_RMS'))and
                close(x('F1_1800mA'),1.79-x('peak_F1'))and
                x('added_R')==barrier.LEAD[x('extra_uH')]and
                x('fet_mJ')<=x('fet_W')*duration*.001+.00001 and x('op_attempts')>=1 and
                true(r['ideal_relief'])==(x('delay_us')==0)and x('initial_VIN')>10.,
                'candidate limiter response')
        for tag in ('A3','B1'):
            on=[r for r in rows if r['tag']==tag and float(r['raw_min'])>=12 and float(r['raw_max'])<=16]
            late=[r for r in on if float(r['delay_us'])>=1.]
            require(on and late and maximum(late,'peak_F101')>.90 and maximum(late,'slew_up')>.02,
                    'retained slow response')
    tests=list(barrier.current())
    require(len(tests)==1728 and sum(r['setting_in_range']for r in tests)==1152,'published current limits')
    q=[r for r in tests if r['load_A']<.9 and r['method']=='full burden'and r['ripple_A']==.05 and
        r['peak_duty']==.075 and r['accuracy']==.0052 and r['lead_uH']==0.]
    require(len(q)==12 and all(r['reserve_mA']<0 for r in q if r['tag'].startswith('A'))
        and all(r['DC_spare_mA']<0 for r in q if r['tag']=='B0')
        and all(r['optimistic_pass']for r in q if r['tag']=='B1'),'steady burden controls')


def check_bodies(rows):
    source=HERE.parent/'interlock/input-feedthrough-HOLD.csv'
    require(sha(source)=='a5a7b701f7df65a0314b1b45c09a7efee40f1d60fe5444b64ec71ee619bb0456',
            'parasitic transfer input')
    for i,(q,r)in enumerate(zip(rows,read(source),strict=True)):
        x=lambda k:float(q[k])
        require(int(q['index'])==i and all(q[k]==r[k]for k in ('group','selected','sign'))
            and x('waveforms')==1008 and x('min_real_impedance_ohm')>0.
            and 0<=x('reference_error_mV')<.00001,'passive transfer identity')
        require(all(0<x(k)<=x('bound_140fF_mV')<=x('bound_500fF_mV')for k in
              ('test_30fF_mV','test_78fF_mV','test_120fF_mV')),'passive RC envelope')
        for lead,gate,marker in (('lead',42.,'early'),('lag',40.,'late')):
            value=float(r[lead+'_mV'])
            require(close(x(lead+'_mV'),value)and
                close(x('spare_'+marker+'_mV'),gate-value-x('bound_140fF_mV'))and
                close(x('upper_'+marker+'_mV'),gate-value-x('bound_500fF_mV')),
                'signed terminal pickup')
    selected=[r for r in rows if true(r['selected'])]
    require(len(selected)==240 and minimum(selected,'upper_early_mV')>0 and
            minimum(selected,'upper_late_mV')>0 and
            minimum([r for r in rows if r['group']=='low-16'],'spare_early_mV')<0.,
            'parasitic controls')


def validate(s,pickup):
    require(COUNTS=={k:len(v)for k,v in s.items()},'mitigation coverage')
    for q in s.values():
        require(all(r['decision']=='HOLD' for r in q),'manufacturing hold')
        for r in q:
            for v in r.values():
                try:a=float(v)
                except ValueError:continue
                require(isfinite(a),'finite numbers')
    checks_main(s)
    check_display(s)
    check_keyed(s['keyed'])
    check_restart(s['restart'])
    check_restart(s['fresh'],True)
    check_uv(s['uvbranch'],pickup)
    check_limiter(s)
    check_bodies(s['bodies'])


def refuse(s,pickup):
    trials=[
        ('keyed','starts','0'),('restart','command_ms','25'),
        ('screen','ceiling','1.5'),('condition','source_interval_us','0'),
        ('limit','peak_both','1.0'),('starve','DC_spare','.1'),
        ('guard','peak_F101','.01'),('follow','F101_RMS','0'),
        ('uvbranch','recomputed','0'),('uvbranch','reciprocity_ohm','.001'),
        ('uvbranch','bound_delta_S','.0001'),('uvbranch','late_spare_mV','-.01'),
        ('bodies','bound_140fF_mV','0'),('bodies','reference_error_mV','1'),
        ('limit-long','source_interval_us','180'),('limiter','ceiling_A','2'),
        ('screen','decision','pass'),('keyed','D101_spare','nan')]
    for k,field,value in trials:
        altered=dict(s)
        altered[k]=[dict(s[k][0],**{field:value}),*s[k][1:]]
        try:validate(altered,pickup)
        except ValueError:continue
        raise ValueError('mutation accepted '+k+' '+field)
    return len(trials)


def stats(s):
    def show(title,rows,keys,high=True):
        goal=max if high else min
        for k in keys.split():
            i=goal(range(len(rows)),key=lambda n:float(rows[n][k]))
            yield dict(study=title,cases=len(rows),metric=k,extreme=goal.__name__,amount=rows[i][k],index_in_subset=i)
    for study in ('guard','follow'):
        for n in sorted({r['name']for r in s[study]}):
            q=[r for r in s[study]if r['name']==n]
            yield from show(study+' '+n,q,'peak_F101 F101_RMS slew_up slew_down terminal_W terminal_mJ')
            yield from show(study+' '+n,q,'VIN5_min D101_margin',False)
    for n in sorted({r['name']for r in s['keyed']}):
        for persistent in (False,True):
            q=[r for r in s['keyed']if r['name']==n and true(r['persistent_load'])==persistent]
            tag=('forced 'if persistent else 'keyed ')+n
            yield from show(tag,q,'all_F101 all_F1 loaded_RMS slew_up slew_down')
            yield from show(tag,q,'loaded_floor EN_abs U123_abs peak_spare',False)
    for delay in sorted(different(s['restart'],'requested_ms')):
        q=[r for r in s['restart']if float(r['requested_ms'])==delay]
        yield from show('restore '+str(delay),q,'peak RMS starts to10_ms gate_set_ms')
        yield from show('restore '+str(delay),q,'at_command_V D101_spare',False)
    for delay in sorted(different(s['fresh'],'requested_ms')):
        q=[r for r in s['fresh']if float(r['requested_ms'])==delay]
        yield from show('binary '+str(delay),q,'peak RMS starts to10_ms gate_set_ms')
        yield from show('binary '+str(delay),q,'at_command_V D101_spare',False)
    for name,field in (('screen','mode_name'),('limit','kohm'),('condition','branch')):
        for stage in sorted({r[field]for r in s[name]}):
            q=[r for r in s[name]if r[field]==stage and 12.<=float(r['raw_min'])and
                     float(r['raw_max'])<=16. and r['scenario']!='delay']
            for part,data in (('in range',q),('120u .7A',[r for r in q if float(r['box_uF'])==120.
                                                and float(r['display_A'])==.7])):
                tag=' '.join((name,stage,part))
                yield from show(tag,data,'F1101 rms_1101 peak_both peak_F101 F101_RMS slew_up active_peak clipped_us U1101_W')
                yield from show(tag,data,'room_1101 room_both low_rect low_switch low_box',False)
    for rate in sorted(different(s['condition'],'rise_us')):
        q=[r for r in s['condition']if r['branch']=='none'and float(r['rise_us'])==rate and float(r['display_A'])==.7]
        if q:yield from show('common .70 '+str(rate),q,'F1101 rms_1101 peak_both peak_F101 F101_RMS slew_up input_slope')
    for name in ('screen','limit'):
        yield from show('all '+name,s[name],'F1101 peak_bypass_A clipped_us U1101_mJ')
        yield from show('all '+name,s[name],'fast_spare_A FLT_typ_spare_us negative_delta_V',False)
    yield from show('transfer bound',s['uvbranch'],'delta_mV norm update_error_ohm reciprocity_ohm raw_reciprocity_ohm recomputed')
    yield from show('transfer bound',s['uvbranch'],'late_spare_mV early_spare_mV',False)


    for k in ('limiter','limit-long'):
        for tag in ('A3','B1'):
            q=[r for r in s[k]if r['tag']==tag]
            yield from show(k+' '+tag,q,'peak_F101 F101_RMS gate_peak slew_up fet_W pos_max')
    for selected in (True,False):
        tests=[r for r in s['bodies']if true(r['selected'])==selected]
        yield from show('passive '+str(selected),tests,'reference_error_mV bound_140fF_mV bound_500fF_mV')
        yield from show('passive '+str(selected),tests,'spare_early_mV spare_late_mV upper_early_mV upper_late_mV',False)


def capture(dest,name,data,update):
    p=dest/('watch-'+name+'-HOLD.csv')
    buf=io.StringIO()
    rows=list(data)
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for r in rows:
        writer.writerow({k:format(v,'.10g')if isinstance(v,float)else v for k,v in r.items()})
    if update:p.write_text(buf.getvalue())
    require(p.read_text()==buf.getvalue(),'stale mitigation '+name)
    return p


def main(update=False,dest=HERE):
    s={k:get(k,dest,'watch-')for k in COUNTS}
    pickup=get('pickup',dest,'watch-')
    validate(s,pickup)
    rejected=refuse(s,pickup)
    for tag,q in zip(STATIC,(bins(),charging(),delivery(s),duty(s),stats(s),barrier.current()),strict=True):
        capture(dest,tag,q,update)
    print(sum(COUNTS.values()),'inlet cases,',rejected,'mutations refused. Demand and timing remain HOLD.')


if __name__=='__main__':main(sys.argv[1:]==['--write'])
