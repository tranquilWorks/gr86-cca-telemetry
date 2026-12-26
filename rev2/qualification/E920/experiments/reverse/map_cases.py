"""Reduce command alternatives without discarding a prebiased or failed turn-on."""
from dataclasses import asdict
from pathlib import Path
from simulate_reverse import CHECKS,require,HERE,tap,read,write,sha
import variants

TRIAL='prebias-HOLD.csv'
PASSIVE='choices-HOLD.csv'
PINS='alternate-HOLD.csv'
PADS='prebias-tap-HOLD.csv'

def stagecheck(dest,workers,root=None,limit=None,arm=variants):
    extension=arm!=variants
    prefix='monitor-'if extension else ''
    plan=list(arm.jobs())[:limit]
    rows=[] if root else read(HERE/(prefix+TRIAL))
    if not root: require(len(rows)==len(plan),'trial membership')
    signed=[]
    receipts=[]
    for i,test in enumerate(plan):
        src,pins=arm.stage(dest/(prefix+'probe'),i,test,False)
        trial=CHECKS[test.ref]
        receipts.append(dict(index=i,**pins))
        if root is not None:
            q=root/str(i%workers)/str(i)/'0'
            for key in ('test.csv','paths','study','variations','plan','pre','tps','after','taps','kernel.bin','feed','charge'):
                require((src/key).read_bytes()==(q/key).read_bytes(),f'trial {i} {key}')
            base='firmware' if trial.firmware else 'legacy'
            run,=list((q.parent.parent/base).glob('*/test.cpp'))
            require(sha(run)==pins['cpp_sha256'],'probe source drift')
            m,=read(q/'runs-HOLD.csv');n,=read(q/'limits.csv');h,=read(q/'prebias.csv')
            cols=tap.COLS+['offY','offCharge','max_shutdown3V3_V','Three_at_RUN_return_V','all128_A',
                    'corrected_A','termination','maxKCL','GPS_valid_min','gps15_V','peak128_A','peak151_A',
                    'peak_A','negative_A','limit_hits','core_spare_mV','startRaw_A','startload_A','minStartY']
            row=dict(index=i,test_arm=trial.arm,test_tag=trial.tag,**n,**h,**{k:m[k]for k in cols})
            early=next(r for r in read(q/'terms.csv')if float(r['us'])>=599.99999)
            row.update(startMin=early['reserve_R164'],until_us=early['us'])
            rows.append(row)
        else:row=rows[i]
        require(int(row['index'])==i and row['test_arm']==trial.arm and row['test_tag']==trial.tag,'variant identifiers')
        f=lambda k:float(row[k])
        require(row['termination']=='completed' and f('end_resume')>f('run_us')>f('pwm_us')>f('warning_us'),
                'full restart '+str(i))
        for a,b in [('joined_uC','s_onCharge'),('blocked_uC','s_offCharge'),('reverse_uC','offCharge')]:
            require(abs(f(a)-f(b))<1.e-6,'independent reverse comparison')
        require(abs(f('qX')+f('qY')+f('qL')-f('draw_X')-f('draw_Y'))<2.e-8 and
                max(f('errX'),f('errY'))<2.e-8,'KCL in both storage branches')
        # all128_A includes the absolute value and the divider. The additional
        # positive/negative recorders are directional measurements of the shunt.
        margin=930.-1000.*max(f('all128_A'),f('corrected_A'))
        m=lambda k:f(k)-f('run_us') if f(k)>=0 else ''
        choice=test.choice()
        signed.append(dict(index=i,**asdict(test),arm=trial.arm,stress=trial.tag,ratio=choice.scale,
            ENoff_V=choice.low,ENon_V=choice.high,tau_us=(1.-1./choice.scale)*choice.en_nF,
            C168_nF=test.capacitor_nF*test.scale,VSNS_fall_V=choice.fall,VSNS_rise_V=choice.rise,
            PWM_to_RUN_us=f('run_us')-f('pwm_us'),warning_to_RUN_us=f('run_us')-f('warning_us'),
            first_EN_us=m('first_EN'),first_SNS_us=m('first_SNS'),open_us=m('first_off'),resume_us=m('first_rejoin'),
            release_us=m('first_release'),first_bias_drop_us=m('first_lowBIAS_us'),first_bias_drop_EN_V=f('then_EN'),
            under_2V5_without_VIL_us=f('in_hysteresis_us'),under_2V5_with_VIH_us=f('guaranteed_high_us'),
            PWM_return_us=m('start_again_us'),X_at_PWM_V=f('then_X'),Y_at_PWM_V=f('then_Y'),
            full_recovery_us=m('end_resume'),retries=f('rejoin_count'),prebias_V=f('rejoin_initial_delta_V'),
            max_reverse_join_A=f('exposure_rejoin_A'),max_reverse_low_A=f('max_neg_low_A'),
            negative_shunt_A=f('max_negative128_A'),positive_shunt_A=f('max_positive128_A'),
            shunt_spare_mA=margin,charge_on_uC=f('joined_uC'),charge_off_uC=f('blocked_uC'),
            total_reverse_uC=f('total_reverse_uC'),reverse128_uC=f('reverse128_uC'),
            Y_min_V=f('min_Y'),logic_4ms_mV=1000.*f('max_shutdown3V3_V'),at_return_mV=1000.*f('Three_at_RUN_return_V'),
            winding_A=f('peak_A'),inrush_A=f('startRaw_A'),restart_during_prebias=f('rejoin_initial_delta_V')>0.,
            hysteresis_only=f('in_hysteresis_us')>0. and f('guaranteed_high_us')==0.,
            current_miss=margin<0.,low_side=f('min_Y')<2.738))
        if extension:
            signed[-1].update(test.node())
            signed[-1].update(trigger_relative_us=m('assert_us'),released_us=m('unclamp_us'),
                        peak_extra_mA=f('extra_monitor_A')*1.e3,OD_peak_mA=f('OD_A')*1.e3,
                        off_lead_us=f('run_us')-f('first_off'),
                        before_discharge_uC=f('early_reverse_uC'))
    sub=dest/(prefix+'probe')
    pad=tap.projected(rows,sub)
    (sub/'tap-HOLD.csv').replace(dest/(prefix+PADS))
    for key,table in [(TRIAL,rows),(PINS,receipts),(PASSIVE,signed)]:write(dest/(prefix+key),table)
    return rows,signed,pad
