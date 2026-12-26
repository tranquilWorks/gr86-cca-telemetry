"""TPS70936 alternative bypass. Evaluate installed windows without changing E920."""
import argparse
import csv
import io
from itertools import product
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from ten_stage import E,HERE
from pair_native import PART
sys.path.insert(0,str(E/'auxiliary'))
import turnoff as T


def emit(name,table,write):
    out=io.StringIO()
    w=csv.DictWriter(out,list(table[0]),lineterminator='\n')
    w.writeheader()
    for row in table:
        w.writerow({k:format(v,'.10g') if isinstance(v,float) else v for k,v in row.items()})
    buf=out.getvalue().encode()
    target=HERE/('pair-'+name+'-HOLD.csv')
    if write:
        target.write_bytes(buf)
    assert target.read_bytes()==buf,name


def installed():
    # Multipliers are requirements and challenge points. In particular,
    # 0.49 is a separate temperature-with-bias pressure at 12.5 V.
    for age in (1.,.90,.85,.70):
        for kind,temp,bias in (('zero',1.,1.),('5V screen',.85,.95),
                               ('larger loss',.85,.85),('half rating pressure',1.,.49)):
            cap=3.3*.90*age*temp*bias
            yield dict(part=PART,kind=kind,age=age,temperature=temp,bias=bias,
                       effective_uF=cap,spare_uF=cap-1.5,min_age=1.5/(3.3*.90*temp*bias),
                       pass_floor=cap>=1.5,status='HOLD')


def charge():
    # Use the same 10 uA, ESR allowance and unsupported span as the PG replay.
    for c,duration,r in product((1.5,3.3,4.1745,4.25799,5.148,7.332),(0.,25.,50.,100.,1000.),
                                (163.8,171.,189.)):
        vi=3.42-2*.20*(3.83/r+10e-6)
        floor=(vi+r*10e-6)*math.exp(-duration/(r*c))-r*10e-6
        q=min(3.78*c,(3.78-vi)*c+duration*(3.42/r+10e-6))
        yield dict(C409_uF=c,unsupported_us=duration,R413_ohm=r,after_ESR_V=vi,
               constant_floor_V=max(0.,floor),constant_restore_uC=(3.78-max(0.,floor))*c,
               warm_bound_uC=q,empty_uC=3.78*c,empty_spare_uC=27.72-3.78*c,status='HOLD')


def isolation():
    for c,d,r,x,i in product((1.5,4.1745,4.25799,5.148,7.332),(.010,.015,.02499),
                             T.R414,(0.,4.,8.),(.25,.5,1.)):
        yield T.bound(bleed=r,parasitic=x,source=i,delay=d,cap=c)


def circuit():
    # Preserve the two original endpoint populations in turnoff.py.
    # Substitute both interior levels in its independent differential deck.
    deck,names,rows=T.deck()
    for j,row in enumerate(rows):
        old=row['C409_uF']
        new={1.5:4.1745,7.332:5.148}[old]
        line=f'C409x{j} c{j} 0 {old}u IC=3.83'
        assert deck.count(line)==1
        deck=deck.replace(line,f'C409x{j} c{j} 0 {new}u IC=3.83')
        row['C409_uF']=new
    assert len(rows)==64 and len(names)==192
    return deck,names,rows


def validate(rows):
    for d in rows:
        b=T.bound(bleed=float(d['R414_ohm']),cap=float(d['C409_uF']))
        hi,lo,at=[float(d[k]) for k in ('high_uA','low_uA','at_25ms_uA')]
        # NGspice prints seven significant figures.
        assert b['lower_25ms_uA']<=lo<=hi<=b['upper_25ms_uA']
        assert lo-1.e-5<=at<=hi+1.e-5
        assert hi+1<0<lo+9 and d['status']=='HOLD'


def run(full,write):
    assert __debug__
    low=list(installed())
    assert len(low)==16 and sum(x['pass_floor'] for x in low)==12
    emit('bounds',low,write)
    cost=list(charge())
    assert len(cost)==90 and min(r['empty_spare_uC'] for r in cost)>0.
    assert all(r['constant_restore_uC']<=r['warm_bound_uC']+1e-9 for r in cost)
    emit('charge',cost,write)
    wait=list(isolation())
    good=[x for x in wait if x['off_delay_ms']==10 and x['other_total_uA']<=4 and
          x['U405_residual_source_uA']==.25 and x['C409_max_uF']<=5.148]
    assert len(good)==16 and all(x['pass_envelope'] for x in good)
    assert min(x['signed_margin_uA'] for x in good)>.47
    assert not any(x['pass_envelope'] for x in wait if x['off_delay_ms']>24 or
                   x['other_total_uA']>4 or x['U405_residual_source_uA']==1.)
    emit('isolation',wait,write)
    deck,names,rows=circuit()
    if full:
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'work.cir'
            p.write_text(deck)
            out=subprocess.run([os.getenv('NGSPICE','ngspice'),'-n','-b',p],cwd=tmp,
                     text=True,capture_output=True,check=True,timeout=600).stdout
            values=dict(re.findall(r'^([a-z0-9_]+)\s*=\s*([0-9eE.+-]+)',out,re.M))
            assert set(names)<=set(values)
            for j,d in enumerate(rows):
                d.update(high_uA=float(values['hi'+str(j)]),low_uA=float(values['lo'+str(j)]),
                         at_25ms_uA=float(values['edge'+str(j)]),status='HOLD')
        validate(rows)
        emit('spice',rows,write)
    else:
        with (HERE/'pair-spice-HOLD.csv').open() as f:
            cached=list(csv.DictReader(f))
        assert len(rows)==len(cached)
        for a,b in zip(rows,cached):
            assert set(b)==set(a)|{'high_uA','low_uA','at_25ms_uA','status'}
            assert all(float(b[k])==v for k,v in a.items())
        validate(cached)
    print('C409',len(wait),'isolation bounds',len(good),'interior service cases',
          'minimum signed and drain room in uA',*[min(x[k] for x in good)
          for k in ('signed_margin_uA','drain_margin_uA')],len(rows),'SPICE. Unfitted HOLD')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--full',action='store_true')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    if not __debug__ or a.write and not a.full:
        raise SystemExit('Use assertions and a full replay to regenerate the study')
    run(a.full,a.write)
