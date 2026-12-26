"""Rebuild the clock scenarios, isolate trade-offs and test for missing signs."""
import csv
from hashlib import sha256
from io import StringIO
import math
from pathlib import Path
import sys

import clock_cut as cut
import clock_receiver as rx
import clock_trace as trace

HERE=cut.HERE


def read(stem):
    with (HERE/(stem+'-HOLD.csv')).open() as stream:
        return list(csv.DictReader(stream))


def close(x,y,tol=1.e-8):
    assert math.isfinite(float(x)) and math.isclose(float(x),float(y),rel_tol=2e-10,abs_tol=tol),(x,y)


def review(rows,rebuild=True):
    cases=list(cut.plan())
    assert len(rows)==len(cases)==475
    for r,(category,params) in zip(rows,cases,strict=True):
        given=cut.complete(params)
        assert r['series']==category and r['status']=='HOLD'
        for k,v in given.items():
            if type(v) in (float,int):
                close(r[k],v)
            else:
                assert r[k]==str(v),(k,v)
        if rebuild:
            raw,stop,level=cut.circuit(**given)
            assert sha256(raw.encode()).hexdigest()==r['deck']
            # Check the initial operating point analytically before
            # relying on its stored energy. Leakage enters at the socket,
            # beyond the 0.2 ohm contact. R818 is on the board side.
            line_R=sum(.0025*mm+.004*n for mm,_,_,n in cut.topology())
            route=10.2+line_R+given['ron']+given['loss']
            route+=(given['source']+given['damp'])*given['tol']
            pull=22882.5 if given['tol']>1 else 22317.5
            leak=given['uA']*1e-6
            start=(level+route*leak)/(1+route/pull)+.2*leak
            close(r['start_V'],start,1e-6)
        rail=given['v']-.05
        gap=given['gap']
        for name,left,right in (('break',-given['delay'],100.),('held',0.,100.),
                 ('floating',0.,gap),('late',5.,max(gap,5.)),('clamped',gap,100.)):
            def val(k):
                return float(r[name+'_'+k])
            value=val('mV')
            assert 0.<=value<=375.*rail+1.e-6
            assert left-1.e-6<=val('low_ns')<=val('peak_ns')<=right+1.e-6
            assert 0.<=val('quiet_ns')<=right-left+1.e-6
            if value:
                threshold=val('threshold_V')
                assert rail*.25-1.e-9<=threshold-value*.0005
                assert threshold+value*.0005<=rail*.625+1.e-9
            else:
                assert val('threshold_V')==val('quiet_ns')==0.
        for a,b in (('held','break'),('late','floating'),('floating','held'),('clamped','held')):
            # Interpolation at an exact endpoint can only restrict the range.
            assert float(r[a+'_mV'])<=float(r[b+'_mV'])+1.e-6,(a,b,r)
        assert -21.<=float(r['settle_spare_ns'])<=80.
        for key in ('clamp_peak_mA','source_peak_mA','lead_peak_mA'):
            assert 0<=float(r[key])<1.e4
        for key in ('J801_min_V','J801_max_V','opened_V','mid_V','open_min_V','port_max_V'):
            assert math.isfinite(float(r[key]))
        assert float(r['J801_min_V'])<=float(r['opened_V'])<=float(r['J801_max_V'])
    # Separate timing correlations preserved for both full T sections and
    # independent pi cells. No claim of a guaranteed hysteresis threshold.
    for kind in ('phase','line'):
        z=[r for r in rows if r['series']==kind]
        assert len(z)==50 and sum(r['move']=='fall' for r in z)==25
        r=next(x for x in z if x['move']=='fall' and float(x['phase'])==3.)
        assert float(r['late_mV'])>290. and float(r['late_quiet_ns'])>.5
    for kind in ('step','check'):
        z=[r for r in rows if r['series']==kind and float(r['phase'])==3.
           and float(r['damp'])==0.]
        assert len(z)==4
        assert all(float(r['late_mV'])>290. and float(r['late_quiet_ns'])>.5 for r in z)
    # Independent numerical crossings, no gain from linear interpolation.
    wave=read('clock-trace')
    assert len(wave)==5001
    sample=[float(x['socket_V']) for x in wave if 5.<=float(x['relative_ns'])<30.]
    rises=sum(a<1.79<=b for a,b in zip(sample,sample[1:]))
    assert rises>=10
    return rises


def margins(rows):
    cases=list(rx.cases())
    assert len(rows)==len(cases)==100
    for r,(source,damp,i,mode,step) in zip(rows,cases,strict=True):
        col,n,w,metric,prior,drive,loads=rx.originals()[i]
        assert r['check']==col and int(r['case'])==n and int(r['position'])==w['record']
        assert r['status']=='HOLD' and r['loading']==mode
        close(r['source_ohm'],source)
        close(r['added_ohm'],damp)
        close(r['step_ps'],step)
        close(r['former_ns'],prior)
        close(r['former_spare_ns'],w[col+'_spare_ns'])
        shift=float(r['now_ns'])-prior
        close(r['new_spare_ns'],w[col+'_spare_ns']+(-shift if i==0 else shift))
        pad=.32 if damp else 0.
        close(r['card_pF'],loads['clk_media_pF']-(pad if mode=='same_total' else 0.))
        close(r['total_pF'],loads['clk_pF']+(pad if mode=='as_loaded' else 0.))
        if not damp:
            assert abs(shift)<.001
    for x,y in zip(rows[::2],rows[1::2],strict=True):
        assert abs(float(x['now_ns'])-float(y['now_ns']))<.001


def screen(rows,tests):
    for source,damp in rx.OPTIONS:
        ramp=[r for r in rows if r['series']=='damping' and
              float(r['source'])==source and float(r['damp'])==damp]
        timings=[r for r in tests if float(r['source_ohm'])==source and
                 float(r['added_ohm'])==damp]
        assert len(ramp)==7 and len(timings)==(8 if damp else 4)
        clear=min(float(r['settle_spare_ns']) for r in ramp)
        peak=lambda k:max(float(r[k]) for r in ramp)
        def time(key,how):
            return min(float(r['new_spare_ns']) for r in timings if r['check']==key and
                       (r['loading']==how or not damp))
        yield dict(source_ohm=source,trial_ohm=damp,
            opening_upper_mV=peak('held_mV'),gap_upper_mV=peak('floating_mV'),
            late_upper_mV=peak('late_mV'),clamp_upper_mV=peak('clamped_mV'),
            to_VIL_spare_ns=clear,setup_40pF_ns=time('setup','same_total'),
            setup_same_card_ns=time('setup','as_loaded'),
            hold_same_load_ns=time('hold','same_total'),
            hold_same_card_ns=time('hold','as_loaded'),
            min_port_V=min(float(r['open_min_V'])for r in ramp),
            max_port_V=peak('port_max_V'),max_drive_mA=peak('source_peak_mA'),
            max_clamp_mA=peak('clamp_peak_mA'),status='HOLD')


def safety(rows,times):
    out=list(screen(rows,times))
    assert len(out)==13 and all(r['opening_upper_mV']>0 for r in out)
    assert out[0]['setup_40pF_ns']>.56 and out[1]['min_port_V']<-.4
    assert all(r['setup_40pF_ns']<0. for r in out if r['trial_ohm']>=56)
    assert all(r['late_upper_mV']>0. for r in out)
    return out


def challenge(rows,times):
    # Test both schema and physics. Move adverse scores without changing
    # input identities, and corrupt ordering, transfer signs and units.
    corrupt=0
    for data,fn,changes in ((rows,lambda q:review(q,False),(
                dict(gap='10'),dict(status='clear'),dict(phase='1'),dict(held_mV='-1.0'),
                dict(settle_spare_ns='81'),dict(move='rise'),dict(floating_mV='9999'))),
            (times,margins,(dict(step_ps='3.5'),dict(check='hold'),dict(new_spare_ns='1.5'),
                dict(case='1'),dict(added_ohm='10'),dict(card_pF='0')))):
        for x in [data[1:],data+[data[0]],*([dict(data[0],**c),*data[1:]]for c in changes)]:
            try:
                fn(x)
            except (AssertionError,ValueError):
                corrupt+=1
            else:
                raise ValueError('undetected clock record change')
    assert corrupt==17
    return corrupt


def result(rows):
    out=StringIO()
    w=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k:format(x,'.11g') if isinstance(x,float) else x for k,x in r.items()})
    return out.getvalue().encode()


def main():
    assert __debug__
    rows=read('clock-cut')
    times=read('clock-receive')
    n=review(rows)
    margins(times)
    choices=safety(rows,times)
    assert (HERE/'clock-damping-HOLD.csv').read_bytes()==result(choices)
    print('Handover and receive cases',len(rows),len(times),'sampled rises',n,
          'refusals',challenge(rows,times),'HOLD')


if __name__=='__main__':
    main()
