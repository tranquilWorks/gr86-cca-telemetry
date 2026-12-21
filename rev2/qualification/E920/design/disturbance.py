"""Challenge the paired tracker and its native control with small disturbances.

Use the same harness, source and display commands as case/source.py. Cross
the independent tracker design choices with the full-trajectory and final
period limits. A fitted failure remains a failure if an alternative succeeds.
"""
from concurrent.futures import ProcessPoolExecutor
import argparse
import csv
from itertools import product
import math
import sys
import tempfile
from pathlib import Path

from prereg import E, digest, save
import tracker


def stimuli():
    for level in (12.2,13.,15.8):
        yield 'step',level,20.,.05
    yield 'repeat',12.2,20.,.1
    for amplitude,half in product((.05,.25),(500.,50.,5.)):
        yield 'sine',amplitude,half,min(.1,half/500.)

def registry():
    for job,(path,display),stage in product(stimuli(),(('full','hot'),('short','normal'),('fast','delay')),
                                              ('native','trial','damped')):
        yield (*job,path,display,stage,'mid',.70,120.)
    for job,(path,display),fet,stage in product((('step',12.2,20.,.0125),('sine',.25,50.,.0125)),
                                                  (('full','hot'),('short','normal')),
                                                  ('slow','fast'),('trial','damped')):
        yield (*job,path,display,stage,fet,.70,120.)

def simulate(spec):
    import tracker_model as model
    import numpy as np
    if str(E/'case') not in sys.path:
        sys.path.insert(0,str(E/'case'))
    from source import program
    shape,level,half,step,path,display,stage,fet,load,cap=spec
    vbat,stop,start=program(shape,level,half)
    assert start>0 and stop>=500
    summary={}
    solver=model.orig
    ctl=stage!='native'
    def harness(*channels,adjust,observe,**kw):
        def excitation(s):
            s=adjust(s)
            target,=[v for v in s.splitlines() if v.startswith('VBAT BAT breturn ')]
            assert target.startswith('VBAT BAT breturn PWL(0 12.6 20u 12.6')
            assert '6.02875/max(3.5,v(VIN5))+.01' in s and 'Cbox display_box' in s
            assert ('C103 mqout 0' in s)==('Rdpass drect pre1101' in s)==ctl
            return s.replace(target,'VBAT BAT breturn '+vbat)
        def capture(*v):
            result=observe(*v)
            t,raw,_,_,vin,_,_,_,_,_,_,main,_,_,_,_,_,box,remote,_,_,_,_=v
            assert abs(stop-t[-1]*1.e6)<.0001 and all(np.diff(t)>0.)
            assert np.max(np.diff(t))<1.001*step*1.e-6
            at=start*1.e-6
            use=t>at
            assert use.sum()>250
            ts=np.r_[at,t[use]]
            def segment(w):return np.r_[np.interp(at,t,w),w[use]]
            def rms(w):return np.sqrt(np.trapezoid(segment(w)**2,ts)/(ts[-1]-ts[0]))
            summary.update(
                cycle_start_us=start,cycle_end_us=stop,cycle_F101_A=rms(main),cycle_F1101_A=rms(remote),
                cycle_F1_A=rms(main+remote),cycle_F101_peak=max(abs(segment(main))),
                cycle_F1101_peak=max(abs(segment(remote))),cycle_F1_peak=max(abs(segment(main+remote))),
                cycle_box_drift_mV=1000.*(box[-1]-segment(box)[0]),
                cycle_U121_drift_mV=1000.*(vin[-1]-segment(vin)[0]))
            return result
        return solver(*channels,adjust=excitation,observe=capture,**kw)
    try:
        model.orig=harness
        with tempfile.TemporaryDirectory() as work:
            z=model.test(Path(work),tracker.params(stage,fet),ctl,path,16.,1.,step,load,cap,stop-122.,0.,display)
    finally:
        model.orig=solver
        model.pp.solve=solver
    # Report both complete-cycle RMS and full-trajectory RMS. The 10 mA
    # error is already withheld from each limit. Do not subtract it again.
    extra={}
    if ctl:
        for name in ('main','display'):
            for key in ('CM_hi_V','CM_lo_V','VCC_min','VCC_max','VGS_V','pass_W','pass_mJ','reverse_A','reverse'):
                k=name+'_'+key
                extra[k]=z[k]
    common={k:z[k] for k in ('raw_min','raw_max','VIN5_min','peak_U121','EN_ground_V','EN_supply_V',
           'slew_up','slew_down','low_box','high_box','peak_F101','F101_RMS','F1101','rms_1101','peak_both',
           'main_A','initial_display_A','op_VIN_delta_V','clipped_us','U1101_W','turned_off')}
    row=dict(zip(COLS,spec),**common,**summary,**extra,decision='HOLD')
    row.update(margins(row))
    return {k:float(v) if isinstance(v,np.number) else v for k,v in row.items()}

COLS='shape level_or_amplitude_V edge_or_half_us step_us path display stage fet load_A cap_uF'.split()
NAME='tracker-disturbance-HOLD.csv'

def margins(r):
    f=lambda k:float(r[k])
    return dict(
        current_A=min(.79-f('peak_F101'),.59-max(f('F101_RMS'),f('cycle_F101_A')),
                      .89-f('F1101'),.74-max(f('rms_1101'),f('cycle_F1101_A')),1.79-f('peak_both')),
        envelope_V=min(f('raw_min')-12.,16.-f('raw_max'),f('VIN5_min')-10.,16.-f('peak_U121'),
                       f('EN_ground_V'),f('EN_supply_V'),f('low_box')-7.,36.-f('high_box')),
        rise_V_us=.020-f('slew_up'),fall_V_us=.250-f('slew_down'))

def verify(rows):
    specs=list(registry())
    assert len(rows)==len(set(specs))==106
    bad={}
    for i,(row,expected) in enumerate(zip(rows,specs)):
        f=lambda name:float(row[name])
        for k,v in zip(COLS,expected):
            assert (row[k] if isinstance(v,str) else f(k))==v,(i,k)
        assert row['decision']=='HOLD'
        for k in row:
            if k not in ('shape','path','display','stage','fet','decision') and row[k]!='':
                assert math.isfinite(f(k))
        assert 0.<=f('op_VIN_delta_V')<.001 and .3<f('main_A')<.59
        assert 0.<f('cycle_start_us')<f('cycle_end_us') and int(row['turned_off'])==0
        assert f('cycle_F101_peak')<=f('peak_F101')+1e-9
        assert f('cycle_F1101_peak')<=f('F1101')+1e-9
        assert f('cycle_F1_peak')<=f('peak_both')+1e-9
        for k,v in margins(row).items():
            assert abs(v-f(k))<2.e-9,(i,k)
        if row['stage']=='native':
            assert row['main_pass_W']==''
        else:
            assert f('main_pass_W')>0. and f('display_pass_W')>0.
        bad.setdefault(row['stage'],[]).append(f('current_A')<0.)
    assert float(rows[0]['rise_V_us'])>0.007 and float(rows[0]['envelope_V'])>.074
    for k,v in (('peak_F101',1.02779),('F1101',1.00103),('peak_both',1.95366)):
        assert abs(float(rows[0][k])-v)<.0001
    assert float(rows[1]['current_A'])>.02 and float(rows[2]['current_A'])>.02
    assert float(rows[72]['current_A'])<-.12 and float(rows[72]['rise_V_us'])>.009
    return {k:sum(vals) for k,vals in bad.items()}

def formatted(rows,write):
    keys=dict.fromkeys(k for r in rows for k in r)
    save(NAME,[{k:r.get(k,'') for k in keys} for r in rows],write)

def validate(write):
    with (E/'checks'/NAME).open() as f:
        rows=list(csv.DictReader(f))
    bad=verify(rows)
    mutations=[(0,'step_us','20'),(1,'cycle_F101_A','1'),
               (27,'shape','step'),(72,'current_A','.02'),(4,'display_pass_W','')]
    for i,k,v in mutations:
        edited=list(rows)
        edited[i]={**edited[i],k:v}
        try:
            verify(edited)
        except (AssertionError,ValueError):
            continue
        raise AssertionError((i,k,'control failed'))
    files=['checks/'+NAME,'checks/tracker-HOLD.json','design/disturbance.py','case/source.py']
    save('tracker-disturbance-HOLD.json',dict(
        simulations=len(rows),current_misses=bad,mutations=len(mutations),
        sha256={name:digest(name)for name in files},decision='HOLD'),write)
    print('Paired small disturbance screen',len(rows),'current misses',bad,'mutations',len(mutations))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if not __debug__ or args.jobs<1 or (args.write and not args.simulate):
        parser.error('require assertions and positive worker count, regenerate only with --simulate')
    if args.simulate:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            formatted(list(pool.map(simulate,registry())),args.write)
    validate(args.write)

if __name__=='__main__':
    main()
