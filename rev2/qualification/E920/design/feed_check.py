"""Audit an unfitted, regulated display-feed option with simultaneous direct F1 measurements."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import argparse
import math
import csv

from prereg import E,save,digest

COLUMNS='study path loss event_V edge_us out_A box_test_uF dt0_us conversion lag_us lead_uH efficiency vin_bank_uF'.split()
TABLE='feed-option-HOLD.csv'
PROFILES=(('full','hot'),('short','normal'),('fast','delay'))


def registry():
    for (p,k),event,limit in product(PROFILES,(12.2,16.),('none','main','pair','lagged')):
        lag=.25 if limit=='lagged'else 0.
        yield ('anchor',p,k,event,20.,.75,470.,.05,limit,lag,.005,.85,2.2)
    for t,l in product((0.,.25),(5.,25.,100.)):
        yield ('added L','full','hot',16.,20.,.75,470.,.05,'lagged' if t else 'pair',t,l,.85,2.2)
    for t,c in product((.02,.05,.1,.25),(1.,2.2,4.7)):
        yield ('bandwidth','full','hot',16.,20.,.75,470.,.025,'lagged',t,.005,.85,c)
    for (p,k),a,eta in product(PROFILES,(.7,.75),(.8,.9)):
        yield ('duty',p,k,16.,20.,a,120.,.05,'lagged',.25,.005,eta,2.2)
    for t in (0.,.02,.05,.10,.25):
        yield ('resolution','full','hot',16.,20.,.75,470.,.00625,'lagged' if t else 'pair',t,.005,.85,2.2)


def trial(job):
    import feed_trial as ft
    import numpy as np
    what,p,k,event,t,a,c,dt,device,lag,lead,eta,cin=job
    params=dict(lag=lag,ind=lead,cin=cin,eta=eta,
                main=0. if device=='none' else .650,pair=.745 if device in ('pair','lagged')else 0.)
    result=ft.observe(('step',what,p,k,event,t,a,c,dt),**params)
    gates=next(ft.score.checks([result]))
    new=dict(zip(COLUMNS,job,strict=True))
    new.update(result)
    new.update({'test_'+k:v for k,v in gates.items() if k not in ('index','status','profile','scenario','family')})
    print(what,p,event,device,lag,lead,a,eta,cin,dt,
          *(round(float(result[q]),6) for q in ('peak_F101','F1101','headroom_V')),gates['missed'],flush=True)
    return {k:int(x) if isinstance(x,(bool,np.bool_)) else float(x) if isinstance(x,np.number) else x for k,x in new.items()}


def generate(jobs,write):
    with ProcessPoolExecutor(jobs)as pool:
        rows=list(pool.map(trial,registry()))
    names=list(dict.fromkeys(k for r in rows for k in r))
    save(TABLE,[{k:r.get(k,'') for k in names} for r in rows],write)

def audit(rows):
    # Repeat the direct fuse and rail decisions from the native probes.
    # This import is intentionally usable without the simulation packages.
    import sys
    sys.path.insert(0,str(E/'case'))
    try:
        from score import checks
    finally:
        sys.path.pop(0)
    jobs=list(registry())
    assert len(rows)==len(set(jobs))==len(jobs)==59
    dropout=[]
    miss={}
    fuse_miss={}
    nonperiodic={}
    tracking={}
    strings={'study','path','loss','conversion','shape','family','profile','scenario','seed','status','test_missed'}
    for i,(r,key) in enumerate(zip(rows,jobs,strict=True)):
        assert None not in r and None not in r.values()
        f=lambda name:float(r[name])
        for k,x in zip(COLUMNS,key,strict=True):
            assert (r[k] if isinstance(x,str) else f(k))==x,(i,k)
        assert all(math.isfinite(f(k)) for k in r if k not in strings and r[k]!=''),i
        assert r['status']=='HOLD' and r['shape']=='step'
        assert (r['study'],r['path'],r['loss'])==(r['family'],r['profile'],r['scenario'])
        assert f('loop_ohm')==.1 and f('loop_uH')==1.
        assert f('dt_us')==f('dt0_us') and f('box_uF')==f('box_test_uF')
        assert f('event_V')==f('high_or_amp_V') and f('edge_us')==f('rise_or_half_us')
        assert abs(f('source_interval_us')-4060.)<.005 and abs(f('cycle_ms')-4.04)<1.e-7
        assert f('points')>4.e3/f('dt_us') and f('cycles_checked')==1
        assert f('alternate_seed') in (0,1) and 1<=f('op_attempts')<=8
        guesses=(0.,.01,-.01,.025,-.025,.05,-.05,.10,-.10,.15,-.15)
        assert int(r['dc_tries']) in range(1,12) and guesses[int(r['dc_tries'])-1]==f('guess_V')
        assert 0<=f('step_error_mV')<1. and 0<=f('charge_uC')<.005
        assert abs(f('input_low_V')-.4-7.8-f('headroom_V'))<2e-8
        assert 0<f('startup_input_A')<=f('F1101_initial_A')<.740
        assert abs(f('startup_output_A')-f('display_A'))<2e-5 and f('display_A')==f('out_A')
        assert f('startup_output_A')<=f('peak_A')<=1.00001
        v=7.8-.06*f('out_A')
        assert 7.<f('low_box')<=f('high_box')<v
        assert 7.<f('local_low_V')<=f('local_high_V')<=7.80001
        if f('headroom_V')<0.:
            # The 100 uH trials interrupt regulation. Keep the resulting
            # waveforms and box recharging even where all fuse gates hold.
            dropout.append(i)
            assert f('local_low_V')<v
            if r['conversion']=='pair':
                # At 100 uH the trial ends while charge is still missing.
                # No credit for steady output at the next edge.
                assert f('cycle_box_delta_mV')< -300. and f('peak_A')<=f('out_A')+1.e-6
            else:
                assert f('peak_A')>f('out_A') and f('cycle_VIN_delta_mV')>1.
        else:
            assert abs(f('local_low_V')-v)<1e-5 and abs(f('local_high_V')-v)<1e-5
            assert abs(f('peak_A')-f('out_A'))<1.e-5
            loss=f('regulator_loss_W')-v*f('out_A')*(1./f('efficiency')-1.)
            assert f('input_low_V')*.001-.00001<=loss<=f('input_high_V')*.001+.00001
        assert 0.<f('regulator_loss_W')<=f('local_high_V')*f('peak_A')*(1./f('efficiency')-1.)+.001*f('input_high_V')+1.e-5
        assert f('Rdc_loss_W')>0.
        for channel,limit,options in (('main',.650,('pair','lagged','main')),('display',.745,('pair','lagged'))):
            peak=channel+'_peak_A'
            active=r['conversion'] in options
            for k in ('peak_A','hi_V','lo_V','max_W','energy_mJ'):
                assert bool(r[channel+'_'+k])==active,(i,k)
            if active:
                assert f(channel+'_hi_V')>=f(channel+'_lo_V')>0.
                assert min(f(channel+'_max_W'),f(channel+'_energy_mJ'))>0.
                if f('lag_us')==0.:
                    tracking[channel]=max(tracking.get(channel,0.),f(peak)-limit)
                    assert tracking[channel]<1.e-5,(i,channel)
        for path,rms,peak in (('F101','F101_RMS','peak_F101'),('F1101','rms_1101','F1101'),('F1','rms_both','peak_both')):
            if path!='F1':
                assert abs(f(rms)**2-f(path+'_uA2s')/f('source_interval_us'))<2.e-8
            assert .1<f(rms)<=f(peak)
            assert .1<f(path+'_cycle_A')<=f(path+'_periodic_peak_A')<=f(peak)+1.e-8
        assert abs(f('F101_initial_A')+f('F1101_initial_A')-f('F1_initial_A'))<2.e-9
        assert f('peak_both')<=f('F1101')+f('peak_F101')+1.e-8
        gates=next(checks([r]))
        for k,x in gates.items():
            if k in ('index','status','profile','scenario','family'):continue
            if isinstance(x,str):assert r['test_'+k]==x,(i,k)
            else:assert abs(f('test_'+k)-float(x))<2e-8,(i,k)
        device=r['conversion']
        for ledger,fail in ((miss,not gates['within']),(fuse_miss,not (gates['peak_clear'] and gates['RMS_clear'])),
                            (nonperiodic,not gates['below_1mV'])):
            ledger[device]=ledger.get(device,0)+int(fail)
    # Coarse and refined trajectories must be the same physical test.
    delta={}
    for a,b in zip((6,31,34,37,40),range(54,59),strict=True):
        assert all(rows[a][k]==rows[b][k] for k in COLUMNS if k not in ('dt0_us','study'))
        assert rows[a]['test_missed']==rows[b]['test_missed']
        for k in ('peak_F101','F1101','peak_both','F101_RMS','rms_1101','slew_up','VIN5_min'):
            delta[k]=max(delta.get(k,0.),abs(float(rows[a][k])-float(rows[b][k])))
    assert max(delta.values())<.0001
    assert rows[4]['test_peak_clear']=='0' and rows[5]['test_peak_clear']=='0'
    assert rows[6]['test_within']=='1' and rows[7]['test_peak_clear']=='0'
    assert all(r['test_peak_clear']=='0' for r in rows[42:54])
    assert dropout==[26,29]
    return dict(dropout_zero_based=dropout,scenarios=len(rows),any_miss=miss,fuse_miss=fuse_miss,cycle_residual_ge_1mV=nonperiodic,
                ideal_deviation_A=tracking,step_differences=delta,
                max_charge_error_uC=max(float(r['charge_uC']) for r in rows),
                minimum_box_V=min(float(r['low_box']) for r in rows),
                max_estimated_loss_W=max(float(r['regulator_loss_W']) for r in rows))


def validate(write):
    with (E/'checks'/TABLE).open() as f:
        rd=csv.DictReader(f)
        rows=list(rd)
        assert rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames)
    result=audit(rows)
    changes=[(0,'peak_F101','.78'),(1,'step_error_mV','1'),(4,'test_missed',''),
             (5,'F1101_cycle_A','.1'),(6,'test_peak_clear','0'),(7,'charge_uC','.005'),
             (18,'regulator_loss_W','.5'),(21,'peak_both','nan'),(26,'cycle_box_delta_mV','0'),
             (29,'headroom_V','.1'),(39,'vin_bank_uF','0'),
             (42,'out_A','.75'),(53,'test_within','1'),(56,'dt0_us','.025'),(58,'status','OK')]
    for i,k,v in changes:
        test=rows.copy()
        test[i]={**rows[i],k:v}
        try:audit(test)
        except (AssertionError,ValueError):continue
        raise AssertionError(('accepted alteration',i,k))
    files=('cad/GR86_Rev1.kicad_pcb','parts.json','design/feed_check.py','design/feed_trial.py',
        'design/tracker_model.py','design/limit_model.py','case/source.py','case/score.py',
        'buck/input_protected.py','buck/input_display.py','buck/input_clamp.py','checks/'+TABLE)
    save('feed-option-HOLD.json',dict(**result,negative_controls=len(changes),
         hashes={k:digest(k) for k in files},decision='HOLD'),write)
    print('Unfitted display supply',len(rows),'fuse misses',result['fuse_miss'],
          'refusals',len(changes),'HOLD')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--jobs',type=int,default=2)
    args=parser.parse_args()
    if not __debug__ or args.jobs<1 or (args.write and not args.simulate):
        parser.error('require assertions, positive worker count and simulation before writing')
    if args.simulate:generate(args.jobs,args.write)
    validate(args.write)


if __name__=='__main__':
    main()
