"""Replay links and signed measurements from the added observer and the base solver."""
from dataclasses import asdict
import controller,window
from controller import HERE,read,write,require,sha,CHECKS
from simulate_reverse import tap
from itertools import groupby

DECKS=['test.csv','paths','study','variations','plan','pre','tps','after','taps','kernel.bin','feed','charge']
KEYS=tap.COLS+('VIN f_kHz dt_max_ns peak_A negative_A prebias_V reset_count limit_hits '
              'HS_off_floor min_pair_ns min_off_ns short_pairs minimum_effective_off_spare_ns '
              'PG5_ms first_guard_ms RUN_ms CORE_ms traffic_ms traffic_after_return_ms '
              'peak128_A all128_A first128_A core_probe_A write_probe_A corrected_A '
              'maxKCL max_resid_nA peak151_A pre_CORE_violations core_spare_mV '
              'GPS_valid_min gps15_V GPS_dip_min GPS_peak startload_A startRaw_A minStartY '
              'offY offCharge max_shutdown3V3_V Three_at_RUN_return_V recording '
              'return_valid_us return_fault_us strict_misses strict_eligible_samples '
              'EN_above_VIN_V Y_peak_V minRUN_Y polyY_uF cerY_uF termination '
              'minRegX minX minY minU1401 minGps minAnalog sd_X sd_Y sd_load_mA '
              'gpsFull postFull loadMax pinActive GPS_fill_min '
              'startCeiling serviceFloor activeFloor activeCeiling beforeShunt '
              'startRail_V cycle_probe_A aux128_A peak175_A '
              'beforePeak peak415_A disabled415_A sd_rail_mV sd_peak '
              'write_fault_us avg25_fall_mV blocked write_valid_us').split()

def harvest(meta,index,origin,plans,folder):
    station=origin/'0'
    device='firmware'if meta.firmware else 'legacy'
    code,=list((origin.parent/device).glob('*/test.cpp'))
    require(sha(code)==plans['cpp_sha256'],'probe source drift '+str(index))
    for name in DECKS:
        require((folder/name).read_bytes()==(station/name).read_bytes(),f'deck {index} {name}')
    row=dict(index=index,test_arm=meta.arm,test_tag=meta.tag)
    files=['limits.csv','prebias.csv','advance.csv','runs-HOLD.csv']
    files.extend(k for k in ('channel.csv','island.csv','soft.csv') if (station/k).is_file())
    for f in files:
        a,=read(station/f)
        if f=='runs-HOLD.csv':a={k:a[k]for k in KEYS}
        require(not (set(a)&set(row)),'duplicate field in '+f)
        row.update(a)
    early=[r for r in read(station/'terms.csv')if float(r['us'])>=599.99999]
    trans=read(station/'transitions-HOLD.csv')
    enabled=[r for r in trans if r['event']=='RUN'and r['state']=='1']
    require(enabled,'RUN events')
    row.update(YenableMin=min((r['Y']for r in enabled),key=float),
               YenableMax=max((r['Y']for r in enabled),key=float),
               XenableMin=min((r['X']for r in enabled),key=float),
               enableCount=len(enabled))
    t0=next(float(r['us'])for r in trans if r['event']=='TRAFFIC' and r['state']=='1')+10000.
    post=[r for r in trans if float(r['us'])>=t0-1e-6]
    def events(what,state):
        return [r['us']for r in post if r['event']==what and r['state']==str(state)]
    row.update(startMin=early[0]['reserve_R164'] if early else '',
               until_us=early[0]['us'] if early else '',observe_us=format(t0,'.17g'))
    for item in ('PWM_ENABLE','PG5','ISO','CORE','CPU','RUN','TRAFFIC'):
        a=events(item,0);b=events(item,1)
        row[item+'_losses']=len(a)
        row[item+'_first_off_us']=a[0] if a else ''
        row[item+'_first_on_us']=b[0] if b else ''
        row[item+'_last_on_us']=b[-1] if b else ''
    return row

def audit(index,row,trial):
    f=lambda k:float(row[k])
    require(int(row['index'])==index and row['test_arm']==trial.arm and row['test_tag']==trial.tag,
            'variant identifiers')
    require(row['termination']=='completed','stop condition')
    for a,b in [('joined_uC','s_onCharge'),('blocked_uC','s_offCharge'),('reverse_uC','offCharge'),
                ('qTotal','total_reverse_uC'),('beforeRUN','early_reverse_uC')]:
        require(abs(f(a)-f(b))<1.e-6,'independent comparison '+str(index)+' '+a)
    require(abs(f('qJoined')+f('qTail')+f('qAfter')-f('qTotal'))<1e-7,'reverse ledger')
    require(abs(f('qX')+f('qY')+f('qL')-f('draw_X')-f('draw_Y'))<2.e-8 and
            max(abs(f('errX')),abs(f('errY')))<2.e-8,'KCL '+str(index))
    require((f('run_us')<0.)==(f('s_sum')==0.),'trigger ledger')
    if f('run_us')>0.:
        require(abs(f('RUN_first_off_us')-f('run_us'))<3.,'RUN '+str(index))
    if f('pwm_us')>=0.:
        require(abs(f('PWM_ENABLE_first_off_us')-f('pwm_us'))<3.,'PWM '+str(index))
    require(f('rawLate')<0. or f('rawLate')>=f('warning_us')>0.,'ordered warning')
    require(f('rawDeep')<0. or f('rawDeep')>=f('rawLate')>0.,'pressure warning')
    if 'soft_KCL' in row:
        require(max(f('soft_KCL'),f('soft_pin_KCL'))<1.e-9,'SS KCL')
        require(f('soft_start')>0. and f('soft_X')>f('soft_start') and f('soft_1013')>f('soft_start'),'SS acquisition')
    if 'source_uC' in row:
        eq=f('Qend_uC')-f('Qstart_uC')-f('source_uC')+f('source_sunk_uC')+f('auxiliary_uC')+f('switch_uC')
        require(abs(eq-f('imbalance_uC'))<2.e-7 and abs(eq)<2.e-5 and f('step_error_uC')<2.e-9,'inlet KCL '+str(index))
        require(abs(f('posSW_uC')-f('negSW_uC')-f('switch_uC'))<2.e-5,'inlet switch '+str(index))
        require(f('Qstart_uC')>0. and f('end_us')>f('begin_us'),'inlet event')
    require(f('qTotal')>=0. and f('beforeRUN')>=0. and f('peakNeg')>=0.,'nonnegative charges')

def first(values):
    present=[x for x in values if x>=0.]
    return min(present)if present else -1.

def ledger(index,row,p,trial):
    f=lambda k:float(row[k])
    T=1000./f('f_kHz')
    service_exit=first(f(k) for k in ('rawX','rawY','first5','first3','first_off','run_us','pwm_us'))
    commanded=first(f(k)for k in ('first_off','run_us','pwm_us'))
    vwarn=f('rawLate')
    across=lambda a,b:a-b if min(a,b)>=0. else ''
    def times(a,b):return across(f(a),f(b))
    def event(k):return f(k) if row[k]!='' else -1.
    # Marker after first traffic, plus the selected phase of withdrawal.
    drop=f('observe_us')+(p.hit+getattr(p,'offset_us',0.)*T if p.mode else 0.)
    def after(k):return across(f(k),drop)
    ready=event('TRAFFIC_last_on_us')
    reset=f('run_us')>=0.
    r128=.930-max(f('all128_A'),f('corrected_A'))
    measured=f('peakNeg')
    y=f('min_Y')
    baseline_pre=f('first_X_V')
    choice=p.choice()
    d=dict(index=index,arm=trial.arm,stress=trial.tag,**asdict(p))
    if hasattr(p,'source'): d['body_Rnom_ohm']=d.pop('rd')
    for k,v in p.node().items():
        require(k not in d or d[k]==v,'name collision '+k)
        d[k]=v
    d.update(T_us=T,triggerVIN=f('VIN'),trigger_us=drop,card_window_us=across(commanded,vwarn),
       lowSpare_us=across(service_exit,vwarn),PG_only=vwarn<0.,latePressure_us=across(service_exit,f('rawDeep')),
       Y_droop_us=after('rawY'),X_droop_us=after('rawX'),PG5_off_us=after('first5'),
       U123_us=after('uvOff'),U121_us=after('pwm_us'),U152_us=after('first_off'),
       RUN_us=after('run_us'),warning_us=after('warning_us'),lagged_warn_us=after('rawLate'),
       MRtrip_us=after('tripFall'),MRsink_us=after('edgeFall'),MRqualified_us=after('mrRecognized'),
       Xclamp_us=after('assert_us'),primary_via_MR=f('mrRecognized')>=0. and
          f('mrRecognized')<=f('assert_us')+T+.01,
       U123_to_off_us=times('first_off','uvOff'),U121_to_off_us=times('first_off','pwm_us'),
       PWM_to_RUN_us=times('run_us','pwm_us'),isolated_before_RUN_us=times('run_us','first_off'),
       U123_to_trip_us=times('tripFall','uvOff'),MR_to_RESET_us=times('assert_us','MRLow'),
       first_negative_us=after('firstRet'),first_100mA_us=after('first100'),
       MR_high_pre_V=f('preMR'),releaseSense_V=f('senseAtTrip'),MRassert_V=f('mrAtClamp'),
       BIAS_low_us=after('first_lowBIAS_us'),reclose_us=after('first_rejoin'),
       restart_full_us=across(f('end_resume'),f('run_us')) if f('end_resume')else '',
       last_traffic_after_ms=across(ready,drop)/1000. if ready>=drop else '',
       cold_X_us=f('coldRise'),cold_MR_us=f('coldMR'),cold_iso_us=f('coldY'),
       cold_gap_us=times('coldY','coldRise'),cold_at_join_V=baseline_pre,
       prebias_V=f('deltaWorst') if f('restarts')else '',
       prebias_positive=f('restarts')>0. and f('deltaWorst')>0.,
       total_reverse_uC=f('qTotal'),peak_reverse_A=measured,
       reverse_first42_uC=f('reverse_uC')if reset else '',
       reverse_before_RUN_uC=f('beforeRUN'),reverse_on_uC=f('qJoined'),reverse_tail_uC=f('qTail'),
       reverse_after_uC=f('qAfter'),peak_before_RUN_A=f('early_reverse_A'),
       before_join_A=f('rejoin_rev_A'),rev_R128_A=f('max_negative128_A'),
       storage_low_V=y if reset else '',low_Y=reset and y<2.738,
       logic_mV=1000.*f('max_shutdown3V3_V')if reset else '',
       X_budget_mA=1.e3*f('extraMax'),VSENSE_reset_mA=1.e3*f('OD_A'),
       U156_mr_uA=f('odPeak')*1e6,crossings=f('toggle'),resets=f('reset_count'),
       winding_spare_mA=(1.25-f('peak_A'))*1000.,shunt_spare_mA=r128*1e3,
       shunt_fail=r128<0.,switch_near=f('peak_A')>1.25,
       active_spare_uV=(f('GPS_valid_min')-4.60)*1e6,
       reacquired=f('run_us')<0. or ready>f('run_us'),
       ENoff_V=choice.low,ENon_V=choice.high,VSNS_fall_V=choice.fall,VSNS_rise_V=choice.rise,
       negative_gt100=measured>.1,over_1u73=f('qTotal')>.1*(5+10+1/.44))
    # Preserve the earlier aggregate comparisons. No modeled test is an
    # acceptance override. Reverse stress and the 4.2 ms budget are independent.
    commanded_peak=max(f(k)for k in ('all128_A','corrected_A','gpsFull','loadMax'))
    charged=max(f(k)for k in ('beforeShunt','startload_A'))
    raw=max(f(k)for k in ('peak128_A','all128_A','cycle_probe_A','aux128_A',
                          'write_probe_A','core_probe_A'))
    inclusive=max(raw,commanded_peak,charged,f('sd_load_mA')*.001)
    rails=min(f('minRegX')-4.87,f('minX')-4.87,f('minY')-4.70,
                 f('minGps')-4.83,f('minAnalog')-4.65,f('minU1401')-4.68,
                 f('minStartY')-4.58,f('YenableMin')-4.67,5.10-f('YenableMax'),
                 5.10-f('startCeiling'),f('serviceFloor')-4.70,
                 f('sd_X')-4.65,f('sd_Y')-4.60)
    pulse=min(f('gps15_V')-4.62,f('postFull')-4.62,f('pinActive')-2.72)
    switch=min(.1625-r*f(k)**2 for k,r in [('peak128_A',.042),('peak151_A',.159),('peak175_A',.035)])
    scope2=min(f('gps15_V')-4.62,f('GPS_fill_min')-2.72,f('startRail_V'))
    d.update(power_spare_mW=switch*1e3,step_spare_mV=1000.*scope2,
       launch_peak_mA=charged*1e3,stressed_mA=commanded_peak*1e3,
       inclusive_spare_mA=930.-1000.*inclusive,raw_spare_mA=930.-1000.*raw,
       service_rails_mV=1000.*rails,load_GPS_mV=1000.*pulse,
       Yenable_low_V=f('YenableMin'),Yenable_high_V=f('YenableMax'),
       loaded_Y_V=f('serviceFloor'),all_active_Y_V=f('activeFloor'),
       enabled_clock=f('YenableMin')>=4.67 and f('YenableMax')<=5.10,
       interrupted_Y_low=f('activeFloor')<4.70,period_miss=f('minimum_effective_off_spare_ns')<0.
            or f('min_pair_ns')<1001.+2.*f('dt_max_ns')or f('short_pairs')>0.,
       input_limit_hit=f('limit_hits')>0. or f('blocked')>0.,
       logic_return_mV=1000.*f('Three_at_RUN_return_V')if reset else '',
       loss_write=f('write_fault_us')>0. or f('strict_misses')>0.)
    winding=max(abs(f('negative_A')),abs(f('peak_A')))
    d.update(worst_winding_A=winding,negative_winding_A=f('negative_A'),
             both_winding_spare_mA=1000.*(1.25-winding),
             sink_violation=f('min_X')<-.3 or f('min_Y')<-.3,
             wire_outside=winding>1.25 or f('min_X')<-.3 or f('min_Y')<-.3,
             reverse_minus_allowance_uC=f('qTotal')-.1*(5+10+1/.44))
    if hasattr(p,'series'):
        w=f('first_width_us')
        d.update(pin_off_uA=f('tip_off_A')*1.e6,release_mA=1.e3*f('OUT_peak_A'),
           first_present=f('first_start_us')>=0.,first_complete=w>=0.,
           first_low_us=''if w<0. else w,first_skip=w>=0. and w<p.down_us,
           first_extra_us=''if w<0. else w-p.down_us,
           pin_first_to_OUT_us=times('edgeFall','first_start_us'),
           OUT_to_MR_us=times('mrRecognized','edgeFall'),skip100=w>=0. and w<100.)
    if hasattr(p,'parallel'):
        d.update(coldSS_us=times('soft_1013','soft_start'),SS_full_us=times('soft_1200','soft_start'),
            Xstart_us=times('soft_X','soft_start'),seen_at_X=f('soft_at_X'),
            FET_time_us=times('soft_back','soft_off'),ss_effective_worst_mVus=1000.*f('soft_slope'),
            max_off_backfeed_uA=1.e6*f('soft_clamp_A'),sense_min=f('soft_pin_min'),
            SS_low_delay_us=times('soft_low','soft_off'),SS_out_delay_us=times('soft_detect','soft_off'),
            SS_events=int(row['soft_sink_N']),output_silent=f('soft_sink_N')==0.,
            SS_clear_delay_us=times('soft_clear','soft_back'),
            SS_step_to_open_us=times('first_off','soft_off'),
            SS_low_us=f('soft_wide'),vs_release_124us=times('firstRet','first_off'))
    if hasattr(p,'source'):
        peak=max(f('source_A'),f('restore_A'),f('sink_A'))
        d.update(island_body_uC=f('diode_uC'),island_abs_max_A=max(-f('IL_nadir_A'),f('IL_crest_A')),
           return_into_source_uC=f('source_sunk_uC'),estimated_recovery_A=f('restore_A'),
           t_bank_body_us=f('first_body_us')-p.hit-T*p.offset_us if f('first_body_us')>=0. else '',
           earlier_peak_A=f('source_A'),forced_sink_A=f('sink_A'),inlet_peak_A=peak,
           inlet_spare_mA=1000.*(.79-peak),recovery_overcurrent=f('restore_A')>.79,
           inlet_overcurrent=peak>.79,guarded_bank=f('min_bank_V')>=-.3,
           bank_low_V=f('min_bank_V'),end_seen_us=f('end_us'),bank_edge_down_Vus=f('dv_min_Vus'),
           bank_edge_up_Vus=f('dv_max_Vus'),bank_mean_fall_Vus=f('mean_fall_Vus'))
    return d

def timing(rows):
    for row in rows:
        f=lambda k:float(row[k])
        def marker(k):return f(k)if row[k]!=''else -1.
        starts=[('bare',f('warning_us')),('loaded',f('rawLate')),('lower_logic',f('rawDeep')),
                ('CORE_witness',marker('CORE_first_off_us'))]
        gates=['rawX','rawY','first3','first_off','run_us','pwm_us','first5']
        cut=first(f(k) for k in gates)
        T=1000./f('f_kHz')
        edge='+'.join(k for k in gates if cut>=0. and abs(cut-f(k))<.0001)
        for source,trip in starts:
            for lag in (1.3,2.2,2.45,3.):
                both=cut>=0. and trip>=0.
                given=cut-trip if both else ''
                rowsign=dict(index=row['index'],source=source,lag_us=lag,cycle_us=T,
                  source_seen=trip>0.,exit_seen=cut>0.,first_departure=edge,interval_us=given,
                  sample_spare_us=given-lag if both else '',
                  one_period_spare_us=given-lag-T-.025 if both else '',
                  sd_switch_25us=given-lag-25.-T-.025 if both else '')
                yield rowsign

INDEX=('raw','decks','choices','timing','tap')
def stagecheck(dest,key,arm,root=None,workers=1,limit=None):
    plan=list(arm.pilot() if key=='pilot'else arm.jobs())[:limit]
    raw=[] if root else read(HERE/(key+'-raw-HOLD.csv'))
    stash=dest/(key+'-probe')
    signed=[];decks=[]
    for i,p in enumerate(plan):
        src,pins=arm.stage(stash,i,p,False)
        trial=CHECKS[p.ref]
        decks.append(dict(index=i,**pins))
        if root is not None:
            raw.append(harvest(trial,i,root/str(i%workers)/str(i),pins,src))
        audit(i,raw[i],trial)
        signed.append(ledger(i,raw[i],p,trial))
    require(len(raw)==len(plan),'raw membership')
    for_release=[r for r in raw if float(r['s_sum'])>0.]
    pads=tap.projected(for_release,stash)
    require(len(pads)==12*len(for_release),'gnd sweep')
    (stash/'tap-HOLD.csv').replace(dest/(key+'-tap-HOLD.csv'))
    for name,rows in zip(INDEX,(raw,decks,signed,list(timing(raw))),strict=False):
        write(dest/(key+'-'+name+'-HOLD.csv'),rows)
    return raw,signed,pads

