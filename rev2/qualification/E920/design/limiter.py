"""Is current limiting on both protected feeds a viable alternative?

These devices are absent from the PCB. No score here clears any fitted gate.
Compare an energized bus step and its reversal with the same D105 and harness
fixture as the live board. Keep the active reverse blocks, the fitted U1101
and all capacitor charging paths. Use a separate extra limiter on each feed.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import math
import csv
from prereg import E,digest,save

TABLE='limiter-HOLD.csv'
FIELDS=('family0 path0 loss0 high_V edge_us box_test_uF draw_A power_W eta dt0_us '
        'option lag_us lead_uH added_C_uF rds_ohm shift_main shift_box').split()

def setting(nominal,shift):
    # End-point movement is inverse in the programming resistance.
    return nominal*(1.+shift)/(1.-math.copysign(.0052,shift)) if shift else nominal

def direct():
    # Necessary conditions, not a forecast of the resulting supply voltage.
    # Include settings at which initialization with the specified steady
    # display load would be impossible (the dynamic solver needs an ON state).
    for error,load in product((0.,.05,.10,.15),(.45,.70,.75)):
        aux_min=setting(.819,-error)
        aux_max=setting(.819,error)
        main_min=setting(.671,-error)
        main_max=setting(.671,error)
        # Even with no shunt current, what local VIN does the existing
        # constant-power stage need? The extra device bias is upstream.
        vin=6.02875/(main_min-.01)
        yield dict(program_error=error,display_A=load,main_low_A=main_min,main_high_A=main_max,
            display_low_A=aux_min,display_high_A=aux_max,main_min_static_V=vin,
            static_load_margin_A=aux_min-load,main_peak_margin_A=.79-main_max,
            display_peak_margin_A=.89-aux_max,display_rms_margin_A=.74-load,
            max_nominal_A=.89*(1.-(.0052 if error else 0.))/(1.+error),
            min_nominal_A=load*(1.+(.0052 if error else 0.))/(1.-error),
            status='HOLD')


def registry():
    # Uncertainty on the actual 28141 demand remains open. A 2.25 W
    # constant-power sensitivity is independent of the contractual loads.
    for edge,(load,cap,watts,eta),stage in product(
            (12.2,16.),((.70,120.,0.,1.),(.75,470.,0.,1.),(.70,20.1,0.,1.),
                         (.70,20.1,2.25,.80),(.70,120.,2.25,.80)),
            ('native','ideal','slow')):
        yield ('anchor','full','hot',edge,20.,cap,load,watts,eta,.05,stage,
               .25 if stage=='slow'else 0.,.005,0.,.18,0.,0.)
    for edge,(lag,local,lead) in product((16.,12.2),(
            (0.,0.,.005),(.02,0.,.005),(.05,0.,.005),(.25,0.,.005),
            (.25,.1,.005),(.25,1.,.005),(.25,1.,10.),(.25,1.,50.),
            (.25,0.,100.),(1.,1.,10.),(1.,1.,100.),(.25,.1,470.))):
        yield ('impedance','full','hot',edge,20.,120.,.70,0.,1.,.025,'trial',lag,lead,local,.18,0.,0.)
    for edge,a,b,lag in product((12.2,16.),(-.05,.05),(-.05,.05),(0.,.25)):
        yield ('tolerance','full','hot',edge,20.,120.,.70,0.,1.,.05,'trial',lag,.005,.1,.11,a,b)
    for edge,sign,exc in product((12.2,16.),(-1,1),(.10,.15)):
        # Use a lighter load on both signs to allow even the low limit to
        # start. The corresponding heavier DC demand is retained in direct.
        yield ('spread','full','hot',edge,20.,120.,.50,0.,1.,.05,'trial',.25,.005,.1,.18,sign*exc,sign*exc)
        if sign>0:
            yield ('upper','full','hot',edge,20.,120.,.70,0.,1.,.05,'trial',0.,.005,0.,.18,exc,exc)
    for (path,loss),edge,opt in product((('short','normal'),('fast','delay')),(12.2,16.),('native','ideal','slow')):
        yield ('harness',path,loss,edge,20.,120.,.70,0.,1.,.05,opt,.25 if opt=='slow'else 0.,.005,0.,.18,0.,0.)
    for edge,lag in product((12.2,16.),(0.,.02,.05,.25)):
        yield ('refine','full','hot',edge,20.,120.,.70,0.,1.,.00625,'trial',lag,.005,0.,.18,0.,0.)

def trial(spec):
    from limit_model import evaluate
    import score
    import numpy as np
    family,path,loss,h,t,c,a,w,eta,dt,option,lag,lead,local,res,x,y=spec
    cmd=('step',family,path,loss,h,t,a,c,dt)
    chosen=option!='native'
    u,v=setting(.671,x),setting(.819,y)
    result=evaluate(cmd,raw=not chosen,main=u,aux=v,ohm=res,lag=lag,ind=lead,
                    local=local,watts=w,eta=eta)
    # Apply the complete live-event arithmetic, not only the three peaks.
    scorecard=next(score.checks([result]))
    row=dict(zip(FIELDS,spec,strict=True))
    row.update(main_set_A=u if chosen else '',aux_set_A=v if chosen else '',**result)
    row.update({'gate_'+k:v for k,v in scorecard.items() if k not in ('profile','index','scenario','family','status')})
    return {k:int(z) if isinstance(z,(bool,np.bool_)) else float(z) if isinstance(z,np.number) else z
            for k,z in row.items()}

def save_all(rows,write):
    names=list(dict.fromkeys(k for r in rows for k in r))
    save(TABLE,[{k:r.get(k,'') for k in names}for r in rows],write)

def audit(rows):
    jobs=list(registry())
    assert len(rows)==len(set(jobs))==len(jobs)==102
    current_misses={}
    misses={}
    residuals={}
    max_tracking=0.
    for i,(r,test) in enumerate(zip(rows,jobs,strict=True)):
        f=lambda k:float(r[k])
        for k,v in zip(FIELDS,test,strict=True):
            assert (r[k] if isinstance(v,str) else f(k))==v,(i,k)
        for k in r:
            if k not in (*FIELDS[:3],'option','shape','family','profile','scenario','seed','status','gate_missed') and r[k]!='':
                assert math.isfinite(f(k)),(i,k)
        assert r['status']=='HOLD' and r['shape']=='step'
        assert r['family']==r[FIELDS[0]] and r['profile']==r[FIELDS[1]] and r['scenario']==r[FIELDS[2]]
        assert f('points')>1.e4 and f('cycles_checked')==1 and f('op_attempts')>=1
        assert f('dt_us')==f(FIELDS[9]) and f('box_uF')==f(FIELDS[5])
        assert f('high_or_amp_V')==f('high_V') and f('edge_us')==f('rise_or_half_us')
        assert abs(f('source_interval_us')-4060.)<.005 and abs(f('cycle_ms')-4.04)<1.e-7
        if f('power_W')>0.:
            assert abs(f('display_A')*f('box_first_V')*f('eta')-f('power_W'))<1.e-4
            assert abs(f('max_display_A')*f('low_box')*f('eta')-f('power_W'))<1.e-6
        else:
            assert f('max_display_A')==f('display_A')==f('draw_A')
        if r['option']=='native':
            assert r['main_set_A']==r['aux_set_A']==r['main_peak_A']==r['aux_peak_A']==''
        else:
            assert f('dc_error_V')<.001 and f('main_max_W')>0. and f('aux_max_W')>0.
            for channel,shift,nominal in (('main','shift_main',.671),('aux','shift_box',.819)):
                limit=f(channel+'_set_A')
                assert abs(limit-setting(nominal,f(shift)))<1.e-9
                assert f(channel+'_mJ')>0. and f(channel+'_maxdrop_V')>0.
                # SPICE solves the series voltage probe independently of
                # the clipped B source. Keep its numerical error visible.
                # Score both fuse probes using the unrounded solution.
                if f('lag_us')==0.:
                    max_tracking=max(max_tracking,f(channel+'_peak_A')-limit)
                    assert max_tracking<1.e-5
        for k,energy,peak in (('F101_RMS','F101_uA2s','peak_F101'),('rms_1101','F1101_uA2s','F1101')):
            assert abs(f(k)**2-f(energy)/f('source_interval_us'))<2.e-8
            assert .1<f(k)<=f(peak)
        for fuse in ('F101','F1101','F1'):
            assert abs(f(fuse+'_cycle_A')**2-f(fuse+'_cycle_uA2s')/(f('cycle_ms')*1000.))<2.e-8
        assert abs(f('F101_initial_A')+f('F1101_initial_A')-f('F1_initial_A'))<2.e-9
        assert f('F1_max')==f('peak_both')<=f('F1101')+f('peak_F101')+1.e-8
        gates=dict(source_V=min(f('raw_min')-12.,16.-f('raw_max')),
            local_V=min(f('VIN5_min')-10.,16.-f('peak_U121')),
            display_V=min(f('low_box')-7.,36.-f('high_box')),
            EN_active=min(f('EN_low'),f('EN_below_VIN'),f('active_min')-.5),
            rise_V_us=.020-f('slew_up'),fall_V_us=.250-f('slew_down'),
            main_peak_A=.790-f('peak_F101'),remote_peak_A=.890-f('F1101'),
            F1_peak_A=1.790-f('peak_both'),
            main_RMS_A=.590-max(f('F101_cycle_A'),f('F101_RMS')),
            remote_RMS_A=.740-max(f('F1101_cycle_A'),f('rms_1101')),
            D101_V=.700-f('D101_V'),FLT_typ_us=f('FLT_typ_spare_us'),fast_trip_A=f('fast_spare_A'))
        for key,target in gates.items():
            assert abs(f('gate_'+key)-target)<2.e-9,(i,key)
        failures=[k for k,a in gates.items() if a<0.]
        assert r['gate_missed']==' '.join(failures) and f('gate_within')==int(not failures)
        over=any(k in failures for k in ('main_peak_A','remote_peak_A','F1_peak_A','main_RMS_A','remote_RMS_A'))
        assert over==(min(f('gate_peak_clear'),f('gate_RMS_clear'))==0.)
        drift=max(abs(f('cycle_box_delta_mV')),abs(f('cycle_VIN_delta_mV')))
        assert abs(drift-f('gate_cycle_residual_mV'))<2.e-8 and f('gate_below_1mV')==int(drift<1.)
        tag=r['option']
        current_misses[tag]=current_misses.get(tag,0)+int(over)
        misses[tag]=misses.get(tag,0)+int(bool(failures))
        residuals[tag]=residuals.get(tag,0)+int(drift>=1.)
    def at(i,k):return float(rows[i][k])
    for i,k,a in ((0,'peak_F101',1.02779),(0,'F1101',1.00103),(0,'peak_both',1.95366),
                  (15,'peak_F101',5.07603),(31,'F1101',.86981),(32,'F1101',.90098),
                  (33,'peak_F101',.99553),(33,'F1101',1.06669),(41,'VIN5_min',9.78736)):
        assert abs(at(i,k)-a)<.001,(i,k)
    assert at(9,'gate_main_peak_A')<-.2 and at(9,'gate_remote_peak_A')>.4
    assert at(16,'gate_within') and not at(17,'gate_within')
    assert at(31,'gate_within') and not at(32,'gate_within')
    delta={}
    for i in range(8):
        a,b=30+i%4+12*(1-i//4),94+i
        assert all(rows[a][k]==rows[b][k]for k in FIELDS if k not in (FIELDS[0],FIELDS[9]))
        for k in ('F1101','peak_F101','peak_both','F101_RMS','rms_1101','slew_up','VIN5_min'):
            delta[k]=max(delta.get(k,0.),abs(at(a,k)-at(b,k)))
    assert max(delta.values())<.0001
    return dict(max_ideal_residual_A=max_tracking,scenarios=len(rows),any_miss=misses,current_miss=current_misses,
                residual_at_least_1mV=residuals,step_differences=delta)

def validate(write):
    fixed=list(direct())
    save('limiter-static-HOLD.csv',fixed,write)
    assert len(fixed)==12 and fixed[10]['static_load_margin_A']<0.
    assert fixed[10]['min_nominal_A']>fixed[10]['max_nominal_A']
    with (E/'checks'/TABLE).open() as f:rows=list(csv.DictReader(f))
    result=audit(rows)
    changes=[(0,'peak_F101','.78'),(5,'F1101_cycle_A','.59'),(16,'lag_us','.25'),
             (24,'power_W','0'),(32,'gate_missed',''),(33,'aux_peak_A','nan'),
             (41,'VIN5_min','10.2'),(55,'F101_uA2s','50'),(92,'gate_within','3')]
    for i,k,v in changes:
        test=rows.copy()
        test[i]={**test[i],k:v}
        try:audit(test)
        except (AssertionError,ValueError):continue
        raise AssertionError(('unrejected control',i,k))
    files=('cad/GR86_Rev1.kicad_pcb','parts.json','design/limiter.py','design/limit_model.py',
           'design/tracker_model.py','case/source.py','case/score.py','buck/input_protected.py',
           'buck/input_display.py','checks/'+TABLE,'checks/limiter-static-HOLD.csv')
    save('limiter-HOLD.json',dict(**result,negative_controls=len(changes),
         hashes={name:digest(name)for name in files},decision='HOLD'),write)
    print('Limiter study',result['scenarios'],'current failures',result['current_miss'],
          'controls',len(changes),'HOLD')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--simulate',action='store_true')
    p.add_argument('--write',action='store_true')
    p.add_argument('--jobs',type=int,default=2)
    args=p.parse_args()
    if not __debug__ or args.jobs<1 or (args.write and not args.simulate):
        p.error('require assertions, positive worker count and simulation before writing')
    if args.simulate:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            save_all(list(pool.map(trial,registry())),args.write)
    validate(args.write)

if __name__=='__main__':
    main()
