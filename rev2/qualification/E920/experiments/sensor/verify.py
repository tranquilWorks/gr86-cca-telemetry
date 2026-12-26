"""Audit the startup experiment. An exact numerical match never qualifies the rail."""
import argparse
import csv
from io import BytesIO,StringIO
import json
import lzma
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
import integral as I
import measure
from drive import E,HERE,digest,validate
from engine import run
from snapshot import stream,data,BLOCK,COLUMNS
from sweep import cases,EXPORT


def read(buf):
    rows=list(csv.DictReader(StringIO(buf.decode())))
    assert rows and all(None not in r and None not in r.values() for r in rows)
    out={r['trial']:r for r in rows}
    assert len(out)==len(rows)
    return out


def check_stalls():
    # These are human-interrupted diagnostics, outside the set of
    # deterministic replays. Recompute the final progress run length
    # directly from the archived stream of printed time markers.
    from itertools import groupby
    from sweep import stalled
    with (HERE/'markers-HOLD.csv').open() as fd:
        source=list(csv.DictReader(fd))
    sets=stalled()
    assert not set(sets).intersection(cases())
    groups={key:list(block) for key,block in groupby(source,key=lambda r:r['trial'])}
    assert list(groups)==list(sets) and sum(map(len,groups.values()))==len(source)
    expected=[]
    for k,(p,t) in sets.items():
        times=groups[k]
        last=times[-1]['reference_s']
        assert [int(r['line']) for r in times]==list(range(1,len(times)+1))
        assert all(re.fullmatch(r'\d\.\d{5}e[+-]\d{2}',r['reference_s']) for r in times)
        assert float(last)==t and 0<t<(p.end+p.lead)*1.e-6
        length=next(j for j,r in enumerate(reversed(times)) if r['reference_s']!=last)
        assert length>=200
        expected.append(dict(**measure.identity(k,p),markers=len(times),last_s=last,
                             repeated=length,status='INTERRUPTED'))
    assert measure.render(expected)==(HERE/'stall-HOLD.csv').read_bytes()
    print('Checked',len(expected),'interrupted diagnostics. No waveform credit.')


def tables():
    return {k:(HERE/(k+'-HOLD.csv')).read_bytes() for k in ('decks','integration','startup')}


def check(reports):
    params=cases()
    stopped=measure.STOPPED
    assert set(params)>stopped
    configs=[dict(**measure.identity(k,p),status='TIMESTEP ABORT' if k in stopped else 'COMPLETE')
             for k,p in params.items()]
    assert reports['decks']==measure.render(configs)
    raw=read(reports['integration'])
    obs=read(reports['startup'])
    assert list(raw)==list(params)
    assert list(obs)==[k for k in params if k not in stopped]
    for k,p in params.items():
        rec=raw[k]
        assert re.fullmatch('[a-f0-9]{64}',rec['raw']) and int(rec['rows'])>100
        err=float(rec['reached_us'])-(p.lead+p.end)
        if k in stopped:
            assert err<0 and rec['status']=='TIMESTEP ABORT'
            continue
        assert rec['status']=='COMPLETE' and abs(err)<1.e-6 and rec['repeated_or_back']=='0'
        r=obs[k]
        assert r['hold']=='HOLD'
        for f,v in r.items():
            if f not in ('trial','raw_comparison','with5_comparison','hold') and v:
                assert math.isfinite(float(v))
        c,w=map(float,(r['max_cycle_mA'],r['max_1us_nC']))
        for name,test in [('cycle_spare_mA',480.-c),('cycle_spare_with5_mA',475.-c),
                          ('spare_nC',480.-w),('spare_with5_nC',475.-w)]:
            assert math.isclose(float(r[name]),test,rel_tol=1.e-10,abs_tol=2.e-7)
        assert r['raw_comparison']==measure.sign(c,w)
        assert r['with5_comparison']==measure.sign(c+5.,w+5.)
        assert c+1.e-6>=float(r['first_cycle_mA']) and w+1.e-6>=float(r['first_1us_nC'])
        assert float(r['osc_highest_mA'])==c
        assert int(r['osc_count'])>=2 and float(r['active_max_step_ns'])<=p.tmax*1.0001
        assert bool(float(r['flagged_points']))==bool(r['first_flag_us'])
        assert bool(p.inspect)==bool(r['clock1_ic_V'])
    def value(k,col='first_cycle_mA'):
        return float(obs[k][col])
    for k in ('nominal','refined','trap'):
        assert 643.<value(k)<645. and 500.<value(k,'external_L1_highest_mA')<512.
        assert 535.<value(k,'max_1us_nC')<543. and value(k,'flagged_points')==0
        assert 330.<value(k,'L1_below_minus300mV_longest_ns')<360.
    for k in ('high','upperGear','upper'):
        assert 818.<value(k)<822. and 495.<value(k,'max_1us_nC')<497.
        assert value(k,'us_before_flag')==1
    assert value('upper','min_mA')< -4.e6 and value('upper','max_L1_V')>200.
    assert value('upperGear','flagged_points')==0.
    assert value('lower')>740 and 460<value('lower','max_1us_nC')<470
    assert value('solver7')>640 and value('solver7','flagged_abs_nC')>1000.
    assert value('corner05','min_mA')< -5.e7
    # No early credit from a passive that merely moves the excess to
    # a later clock. No filtered milestone in place of a raw current.
    for j in range(18):
        assert value(f'corner{j:02d}','max_cycle_mA')>480.
    for j in range(5):
        assert value(f'loss{j}','max_cycle_mA')>480.
        assert value(f'warm{j}','max_cycle_mA')>480.
    for j in range(6):
        assert value(f'feed{j}')>480.
    assert all(value(f'edge{j:02d}','vin_spare_mV')<0 for j in (0,1,4,5,8,9))
    for a,b in (('h13','h20'),('h14','h21')):
        for col in ('first_cycle_mA','max_1us_nC','clock1_out_mV'):
            assert abs(value(a,col)-value(b,col))<1.e-6
    for k in ('h20','h21','h22','h23'):
        assert 0.09<value(k,'clock1_out_mV')<.10
    assert value('h20')<2 and value('h23')<2
    for k in ('h21','h22'):
        assert .516<value(k,'clock1_ic_V')<.517 and 644.<value(k)<645.
        assert 325.<value(k,'max_1us_nC')<327. and 369.<value(k,'external_L1_highest_mA')<370.
        assert value(k,'cycle_before_flag')==1
    assert value('h20','clock1_ic_V')<.041 and value('h23','clock1_ic_V')<.28
    assert value('h6','max_1us_nC')>506 and value('h8','max_1us_nC')<382
    # Vary the clock command history without changing the exposed rails.
    for j in range(8):
        arm='arm'+str(j)
        leg='leg'+str(j)
        assert 644.<value(arm)<645. and .50<value(arm,'clock1_ic_V')<.55
        assert 325.<value(arm,'max_1us_nC')<330.
        assert (value(leg,'max_cycle_mA')>480.)==(j<6)
        assert value(leg,'external_L1_highest_mA')<471.
    for j in range(10):
        assert value('bias'+str(j))<2 and value('bias'+str(j),'max_cycle_mA')<8.
    assert value('trap0')<2 and value('board0')<2
    return raw,obs


def inspect_exports(raw,obs):
    need=set()
    for k in EXPORT:
        batch=[]
        count=int(raw[k]['rows'])
        for j in range((count+BLOCK-1)//BLOCK):
            path=HERE/f'{k}-{j+1:03d}.csv.xz'
            need.add(path)
            # Read the complete external voltage and current histories
            # independently of the decoder for the supply coupling study.
            contents=lzma.decompress(path.read_bytes())
            assert contents.split(b'\n',1)[0]==','.join(COLUMNS).encode()
            row=np.loadtxt(BytesIO(contents),delimiter=',',skiprows=1,ndmin=2)
            assert row.shape==(min(BLOCK,count-j*BLOCK),len(COLUMNS))
            batch.append(row)
        t,vin,en,out,im,ic,l1,l2,clk=np.concatenate(batch).T
        assert np.all(np.diff(t)>0.) and len(t)==count
        assert abs(t[-1]*1.e6-EXPORT[k].end)<1.e-6
        times=I.edge(t,clk,.5)
        lhs=I.direct(t,im,times[0],times[1])*1.e3
        peak,at=I.moving(t,im,batch=32768)
        assert abs(lhs-float(obs[k]['first_cycle_mA']))<1.e-6
        assert abs(peak*1000.-float(obs[k]['max_1us_nC']))<1.e-6
        assert abs(at*1.e6-float(obs[k]['at_1us_us']))<1.e-6
        print('Profile',k,count,round(lhs,3),round(peak*1000.,3),flush=True)
    assert need==set(HERE.glob('*.csv.xz')) and len(need)==24


def controls(reports,obs):
    for a,b in ((480.,480.),(480.,480.0001),(480.0001,480.),(480.0001,480.0001)):
        assert ('EXCEEDED' in measure.sign(a,b))==(max(a,b)>480.)
    # Pulse already in progress and one cut by the end. A threshold
    # vertex separates two subintervals. Neither earns a waiver.
    t=np.array([0.,2.,4.,5.,7.,9.,12.])*1.e-9
    v=np.array([-.4,0.,-.6,-.6,-.3,0.,-.6])
    row=measure.low(t,v,-.3)
    assert row['events']==3 and abs(row['longest_ns']-4.)<1.e-10 and abs(row['total_ns']-6.)<1.e-10
    for f in (.999,1.,1.001):
        v=measure.low(np.array([0.,10.])*f*1.e-9,np.array([-.5,-.5]),-.3)
        assert abs(v['longest_ns']-10*f)<1.e-10
    probes=[('nominal','first_cycle_mA','400'),('nominal','max_1us_nC','400'),
            ('nominal','cycle_spare_mA','0'),('nominal','spare_with5_nC','0'),
            ('nominal','external_L1_highest_mA','0'),('refined','raw_comparison','SAFE'),
            ('refined','hold','PASS'),('lower','with5_comparison','NONE'),
            ('h22','clock1_ic_V','0'),('h13','clock1_out_mV','0.111'),
            ('arm7','max_1us_nC','360'),('leg7','external_L1_highest_mA','495'),
            ('bias9','first_cycle_mA','2.2'),('h20','first_cycle_mA','644'),('upper','max_L1_V','5.1'),
            ('upper','first_flag_us',''),('solver7','flagged_abs_nC','0.0'),
            ('high','us_before_flag','0'),('warm1','max_cycle_mA','nan'),
            ('trap','L1_below_minus300mV_longest_ns','9.9')]
    def reject(variant):
        try:
            check(variant)
        except (ValueError,AssertionError,KeyError):
            return
        raise ValueError('corrupt evidence accepted')
    for key,col,fake in probes:
        variant=[r if k!=key else dict(r,**{col:fake})for k,r in obs.items()]
        reject(dict(reports,startup=measure.render(variant)))
    reject(dict(reports,startup=measure.render(list(obs.values())[1:])))
    reject(dict(reports,decks=reports['decks'].replace(b'COMPLETE',b'PASS',1)))
    reject(dict(reports,integration=reports['integration'].replace(b'TIMESTEP ABORT',b'COMPLETE',1)))
    print('Rejected',len(probes)+3,'altered reports. Low excursions and charge boundaries checked.')


def repeat(where,archive,jobs):
    params=cases()
    folder=where/'runs'
    run(folder,jobs,archive,params)
    raw=measure.compile_reports({k:folder/k for k in params})
    for name,ref in tables().items():
        assert raw[name]==ref,name
    for k,p in EXPORT.items():
        z=data(folder/k,p)
        for label,contents in stream(k,z):
            assert contents==lzma.decompress((HERE/label).read_bytes()),label
    for key in ('initial','gates','drains','diagnosis'):
        out=where/(key+'.csv')
        # Preserve the pinned Python/NumPy loader, including a launcher
        # supplying its own libc in a relocatable verification kit.
        subprocess.run([os.getenv('CAM',sys.executable),'-B',HERE.parent/'soft/explore.py',key,archive,out],
                       check=True,env={**os.environ,'SOFT_SENSOR':str(HERE)})
        assert out.read_bytes()==(HERE.parent/'soft'/(key+'.csv')).read_bytes(),key


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--full',action='store_true')
    ap.add_argument('--jobs',type=int,default=2)
    ap.add_argument('--scratch',type=Path,help='Keep each original deck and raw in a new directory')
    opt=ap.parse_args()
    if not __debug__ or not 1<=opt.jobs<=6 or opt.scratch and not opt.full:
        ap.error('Enable assertions, select 1–6 workers, use --scratch only with --full.')
    validate()
    I.validate()
    check_stalls()
    reports=tables()
    raw,obs=check(reports)
    controls(reports,obs)
    inspect_exports(raw,obs)
    if opt.full:
        archive=Path(os.environ['TI_63070_MODEL']).resolve()
        if opt.scratch:
            assert not opt.scratch.resolve().is_relative_to(E)
            opt.scratch.mkdir()
            repeat(opt.scratch,archive,opt.jobs)
        else:
            with tempfile.TemporaryDirectory() as d:
                repeat(Path(d),archive,opt.jobs)
    print('Matched',len(raw),'U1401 experiments including',len(measure.STOPPED),
          'rejected incomplete trials. Both lots HOLD.')


if __name__=='__main__':
    main()
