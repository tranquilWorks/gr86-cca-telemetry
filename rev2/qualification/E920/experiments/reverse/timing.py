"""Warning lead, electrical residuals and changed charge relative to the same commands."""
from panel import HERE,CHECKS,read,write,require
from itertools import product

def markers(dest,raw):
    profiles=read(HERE/'../../buck/watch-time-HOLD.csv')
    levels={}
    for s in profiles:
        if s['network']=='prior':continue
        v=float(s['logic_V'])
        group=tuple(float(s[k])for k in ('late_warning_V','threshold_V','lag_mV','tap_penalty_mV'))
        require(levels.setdefault(v,group)==group,'shared warning')
    require(set(levels)=={3.,3.11605} and all(r[2:]==(40.,8.)for r in levels.values()),'marker conditions')
    ref=6.78010997951
    T=1./.44
    out=[]
    for r in raw:
        f=lambda k:float(r[k])
        u=.10 if CHECKS[int(r['ref'])].late else 5.
        rate=(16.-u)/1000.
        for v,delay in product((3.11605,3.),(1.3,2.2,2.45,3.)):
            trigger,local,lag,tap=levels[v]
            # The first sampled ref crossing lags the true one by 0..T.
            # No lag credit. Debit another whole tick plus 25 ns on the
            # sampled disable point. Coverage here ends at modeled events.
            debit=(ref-local)/rate+delay
            margin=f('warning_to_pwm_us')-debit-T-.025
            run=f('warning_to_run_us')-debit-T-.025
            q=f('charge_on')+f('charge_off')
            out.append(dict(index=r['index'],trial=r['name'],ref=r['ref'],end_V=u,slope_V_us=rate,
                rail_V=v,trigger=trigger,lag_mV=lag,tap_mV=tap,local_V=local,inhibit_us=delay,
                sample_to_stop_us=debit,reserve_PWM_us=margin,reserve_RUN_us=run,
                reserve_command_us=47./20.1-delay,energy6_us=(local-6.)/rate-delay,
                reserve_after_tail_us=margin-25.,reverse_uC=q,joined_uC=f('charge_on')))
    write(dest/'markers-HOLD.csv',out)
    return out

def gates(dest,sections):
    out=[]
    for label,items,probes in sections:
        grouped=[[] for _ in items]
        for item in probes:grouped[int(item['index'])].append(item)
        for r,parts in zip(items,grouped,strict=True):
            earliest=float(r['startMin'])
            at=float(r['until_us'])
            final=min(float(r['s_floor0']),float(r['s_floor1']))
            require(600.-1.e-6<=at<=705. and earliest>=final-1.e-7,'early aperture')
            require(len(parts)==12,'tap cases')
            for mode in ('mesh','motion','bounce'):
                rows=[p for p in parts if p['kind']==mode]
                require(len(rows)==4,'independent ground and pitch')
                def stage(row,a,g):
                    delta=float(row['FET_mV'])*.001
                    shifted=a-float(row['ground_mV'])*.001
                    R=4420.*1.0125
                    gate=(shifted+delta-R*11.e-6)/(1.+R*g*1.e-6)-delta
                    return 1.e3*(gate-2.5)
                y=min(float(p['R164_mV'])for p in rows)
                l=min(float(p['Q152_20uS_mV'])for p in rows)
                early=min(stage(p,earliest,51.)for p in rows)
                joined=min(l,early)
                require(abs(min(stage(p,final,20.)for p in rows)-l)<3.e-5,'gate margin')
                out.append(dict(study=label,index=r['index'],arm=r['test_arm'],type=mode,
                           through_us=at,min_first_V=earliest,min_any_V=final,
                           local_Y_mV=y,Q152_first_mV=early,Q152_all_mV=l,combined_mV=joined,
                           excess51_mV=min(stage(p,final,51.)for p in rows),
                           Y_miss=y<0.,gate_miss=joined<0.,V3_after_mV=1.e3*float(r['max_shutdown3V3_V'])))
    write(dest/'gate-HOLD.csv',out)
    return out

def alert_test(dest,monitor_rows):
    records=[]
    for i in range(84,len(monitor_rows),3):
        prior=monitor_rows[i]
        f0=lambda k:float(prior[k])
        for row in monitor_rows[i:i+3]:
            f=lambda k:float(row[k])
            t=f('marker_us')
            records.append(dict(index=row['index'],prior=prior['index'],arm=row['test_arm'],
               marker_us=t,after_marker_us=f('cleared_us')-t if t>0 else '',
               commanded_card_us=f('hold_end_us')-f('cleared_us') if t>0 else '',
               PWM_lead_us=f('pwm_us')-f('cleared_us') if t>0 else '',
               request_to_PWM_us=f('pwm_us')-f('hold_end_us') if t>0 else '',
               dRUN_us=(f('run_us')-f('warning_us'))-(f0('run_us')-f0('warning_us')),
               RUN_Y_V=f('Y0'),dstart_Y_mV=(f('Y0')-f0('Y0'))*1000.,
               Y_V=f('min_Y'),dmin_Y_mV=(f('min_Y')-f0('min_Y'))*1000.,
               reverse_uC=f('reverse_uC'),difference_uC=f('reverse_uC')-f0('reverse_uC'),
               peak_A=f('max_rev_A'),dpeak_A=f('max_rev_A')-f0('max_rev_A'),
               min3_after_V=f('Three_at_RUN_return_V')))
    write(dest/'alert-HOLD.csv',records)
    return records
