"""Replay the actual calibration commands with simultaneous switch errors.

The only simulated device is the fixture and its ADC stimulus. Never access
a physical instrument. Refusals after a stored point keep a unit on HOLD.
"""
import argparse
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
from itertools import product
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path.insert(0,str(E/'design'))
import fit_budget as fit
from fit_budget import meter

LIMIT=Fraction(13,10000)
SIGNS=(-1,1)
BASE=(*fit.BASE,4.95886513,5.079896)
BUDGET=(50,75,100,125,150,175,200,250,400,600)


def plan():
    # Calibration base, converter polarity, shunt extremum, SIG and EXC
    # meter signs, aggregate uncertainty on each channel, power history.
    yield from product(BASE,SIGNS,SIGNS,SIGNS,SIGNS,BUDGET,('fixed','reversed','shared','spread'))
    yield from product(BASE,SIGNS,SIGNS,(0,),(0,),BUDGET,('exact',))

    # Off-grid meter cases are distinct from the original signed controls.
    points=set(k/1000. for k in range(4920,5090))
    with (E/'checks/oil-transition-HOLD.csv').open() as fd:
        edges=list(csv.DictReader(fd))
    assert len(edges)==248 and all(r['off']=='True' and r['status']=='HOLD' for r in edges)
    previous={float(r['base_V']) for r in edges}
    assert len(previous)==124
    points=sorted((points|previous)-set(BASE))
    yield from product(points,SIGNS,SIGNS,SIGNS,SIGNS,(100,),('reversed','shared','spread'))
    yield from product(points,SIGNS,SIGNS,SIGNS,SIGNS,(50,75),('reversed','shared','spread'))
    yield from product(points,SIGNS,SIGNS,SIGNS,SIGNS,(50,75,100),('fixed',))
    yield from product(points,SIGNS,SIGNS,(0,),(0,),(50,75,100),('exact',))


def fraction(s,x):
    assert 1000<=s<=25000 and 1000<=x<=25000
    return Fraction(100*s+94*x,100*(4900000-x))


def apply(a,lib,case):
    base,adc,pressure,sp,xp,uv,history=case
    error=uv*1.e-6
    class Fixture(a.Fixture):
        def metadata(self):
            return dict(super().metadata(),uncertainty_V=error)
        def set(self,sig,key):
            super().set(sig,key)
            if key=='open':
                self.exc=base
            else:
                # Fix the corner on a physical board, upstream of the
                # observation. Keep it through the complete power cycle.
                params,delta,contact=fit.pressure(self.plan['high'],pressure)
                self.exc=base+meter.shift(self.plan[key],params,delta,contact)
        def observe(self):
            s,x,current,on=super().observe()
            # Both channels can read at full opposite polarity independent
            # of the converter sign. Open circuit returns to the zeroed
            # EXC range. Change the sign of each error after power cycling
            # only for the independent reversal control.
            if history in ('shared','spread'):
                self.mcount=getattr(self,'mcount',0)+1
                # Systematic inter-range error before first verification.
                # Common reversal or an additional in-range change within
                # each three-reading set after reboot. The meter stability
                # and residual tests must remain in force.
                polarity=1 if not self.repeated else -1
                if history=='spread' and self.repeated and self.mcount%3==2:
                    polarity=1
                s+=sp*polarity*error
                x+=xp*polarity*error
            else:
                v=error*(-1 if history=='reversed' and self.repeated else 1)
                s+=sp*v*(1 if self.signal in (.4,4.6) else -1)
                if self.mode!='open':
                    x+=xp*v*(1 if self.mode in ('low','high') else -1)
            return s,x,current,on
    f=Fixture(lib,base,adc)
    log={}
    outcome='sweep'
    try:
        a.cal.run(f.device,f,log,True,nonces=iter(f'{i:016X}' for i in range(1,32)))
    except ValueError as exc:
        outcome=str(exc)
    assert f.is_off() and log['outputs_off'] and log['open_after_shutdown']
    assert (log['verdict']=='electrical sweep only')==(outcome=='sweep')
    ok=outcome=='sweep'
    stored=sum(c.startswith('CAL VERIFY ') for c,_ in log['commands'])
    points=sum(c.startswith('CAL ADC ') for c,_ in log['commands'])
    assert len(log['readings'])>0
    def channels(k):
        if k not in log:
            return ('','')
        v=tuple(round(log[k][x]*1.e6) for x in ('SIG','EXC'))
        assert all(log[k][x]==n/1.e6 for x,n in zip(('SIG','EXC'),v))
        return v
    s,x=channels('bounds')
    r,s2=channels('retest')
    paired=max((row['ratio_upper'] for row in log['readings'] if 'ratio_upper'in row),default=0.)
    ppb=''
    if s!='':
        value=fraction(s,x)
        assert math.isclose(float(value),log['ratio'],abs_tol=1e-14)
        ppb=math.ceil(10**9*value)
    if ok:
        assert ppb<=1300000 and points==4 and stored==2 and f.repeated
        assert log['revision']==6 and log['before_boot']!=log['after_boot']
        assert r<=s and s2<=x and 0.<paired<=.006
    return dict(V=base,ADC=adc,contact=pressure,SIG_meter=sp,EXC_meter=xp,
        uncertainty_uV=uv,cycle=history,points=points,verifications=stored,
        after_reboot=int(f.repeated),SIG_uV=s,EXC_uV=x,ratio_upper_ppb=ppb,
        pair_upper_ppb=math.ceil(10**9*paired),after_SIG_uV=r,after_EXC_uV=s2,
        result=outcome,off=1,status='HOLD')


def render(rows):
    from io import StringIO
    out=StringIO()
    for i,row in enumerate(rows):
        if i==0:
            w=csv.DictWriter(out,fieldnames=list(row),lineterminator='\n')
            w.writeheader()
        w.writerow(row)
    return out.getvalue()


def fresh():
    with TemporaryDirectory() as td:
        a,lib=meter.prepare(Path(td))
        assert a.installed_fit==float(LIMIT)
        for i,c in enumerate(plan()):
            if not i%100:
                print('Dual meter',i,file=sys.stderr,flush=True)
            yield apply(a,lib,c)


def group(rows):
    """Rebuild every ratio from the two integer microvolt bounds."""
    by={}
    specs=list(plan())
    assert len(specs)==len(set(specs))==len(rows)
    for row,case in zip(rows,specs,strict=True):
        base,adc,pressure,sp,xp,uv,history=case
        def v(k):
            return int(row[k])
        assert float(row['V'])==base and row['cycle']==history
        assert (v('ADC'),v('contact'),v('SIG_meter'),v('EXC_meter'),
                v('uncertainty_uV'))==(adc,pressure,sp,xp,uv)
        assert row['status']=='HOLD' and v('off')==1 and v('points')==4
        sig,exc=v('SIG_uV'),v('EXC_uV')
        assert min(sig,exc)>=1500+2*uv
        ratio=fraction(sig,exc)
        assert math.ceil(10**9*ratio)==v('ratio_upper_ppb')
        legal=ratio<=LIMIT
        assert v('verifications')==2*legal and v('after_reboot')==int(legal)
        verdict=row['result']
        if not legal:
            assert verdict=='installed fit ratio exceeds 0.00130'
        elif verdict=='sweep':
            assert v('after_SIG_uV')<=sig and v('after_EXC_uV')<=exc
            assert 0<v('pair_upper_ppb')<=6000000
        else:
            assert verdict in ('reboot drift','unstable meter','open signal residual','paired residual SIG')
            assert history in ('reversed','shared','spread')
            if verdict=='paired residual SIG':
                assert history=='spread' and v('after_SIG_uV')<=sig and v('after_EXC_uV')<=exc
            if verdict=='reboot drift':
                assert v('after_SIG_uV')>sig or v('after_EXC_uV')>exc
        by.setdefault((uv,history),[]).append(row)
    for (u,h),data in sorted(by.items()):
        worst=max(data,key=lambda t:int(t['ratio_upper_ppb']))
        ok=sum(r['result']=='sweep' for r in data)
        before=sum(not int(r['verifications']) for r in data)
        after=len(data)-ok-before
        drift=[min(int(r['SIG_uV'])-int(r['after_SIG_uV']),
                   int(r['EXC_uV'])-int(r['after_EXC_uV']))
               for r in data if r['after_SIG_uV']]
        yield dict(uncertainty_uV=u,cycle=h,trials=len(data),accepted=ok,
            refused_before_verify=before,refused_after_verify=after,
            worst_post_uV=min(drift,default=''),
            max_initial_ppb=int(worst['ratio_upper_ppb']),
            V=worst['V'],ADC=worst['ADC'],contact=worst['contact'],
            sig=worst['SIG_meter'],exc=worst['EXC_meter'],status='HOLD')


def floor_budget(cap):
    # Even an exact reproduction with zero residuals still incurs 1 mV
    # and 0.5 mV, plus twice the measurement uncertainty in each channel.
    # This is a necessary condition only. The unknown residuals can make
    # an apparently admissible fixture fail the practical station checks.
    r=Fraction(cap,10**9)
    limit=4900000*r/(Fraction(194,100)+r)
    u=min(3000,math.floor((limit-1500)/2))
    if u<1:
        assert fraction(1502,1502)>r
        return ''
    assert fraction(1500+2*u,1500+2*u)<=r
    assert u==3000 or fraction(1502+2*u,1502+2*u)>r
    return u


def compare_budgets(summaries,site):
    profiles={}
    scope=set()
    for row in summaries:
        u=row['uncertainty_uV']
        scope.add(row['cycle'])
        profiles.setdefault(u,[]).append(row)
    assert len(scope)==5 and sorted(profiles)==list(BUDGET)
    peaks={}
    for u,block in profiles.items():
        assert len(block)==len(scope) and {r['cycle'] for r in block}==scope
        if all(r['accepted']==r['trials'] for r in block):
            peaks[u]=max(r['max_initial_ppb'] for r in block)
    seen=set()
    for item in site:
        key=tuple(item[k] for k in ('source','data_row','margin_field'))
        assert key not in seen
        seen.add(key)
        # Cross-check the admissible integer against the additive field
        # model. Preserve strict positive thermal reserve, even on a tie.
        amount=float(item['nonfit_ratio'])
        cap=item['max_strict_ppb']
        if item['impossible']=='True':
            assert cap=='' and amount>=.00570-1.e-14
            head='impossible'
            ok=[]
        else:
            cap=int(cap)
            assert 0<=cap<=1300000
            assert amount+cap/1.e9<.00570+1.e-14
            assert cap==1300000 or amount+(cap+1)/1.e9>=.00570-1.e-14
            assert float(item['maximum_ratio'])<=float(LIMIT)
            head=floor_budget(cap)
            ok=[u for u,m in sorted(peaks.items()) if m<=cap]
        yield dict(source=key[0],data_row=int(key[1]),margin_field=key[2],
            ratio_cap_ppb=cap,ideal_max_uV=head,
            sampled_all_clear_uV=' '.join(map(str,ok)),
            spare_at_50_ppb=cap-peaks[50] if cap!='' and 50 in peaks else '',
            spare_at_75_ppb=cap-peaks[75] if cap!='' and 75 in peaks else '',
            status='HOLD')
    assert len(seen)==2520


def checks(rows):
    summaries=list(group(rows))
    # Ensure the early stop is genuinely before the first verification
    # write, and the late stop is genuinely after the power cycle.
    def rejected(change,index):
        test=rows.copy()
        test[index]=dict(rows[index],**change)
        try:
            list(group(test))
        except (AssertionError,ValueError):
            return
        raise AssertionError(('escaped fixture control',change,index))
    before=next(i for i,x in enumerate(rows) if x['verifications']=='0')
    after=next(i for i,x in enumerate(rows) if x['result']=='reboot drift')
    good=next(i for i,x in enumerate(rows) if x['result']=='sweep')
    for changes in ({'verifications':'1'},{'after_reboot':'1'},{'result':'sweep'}):
        rejected(changes,before)
    for changes in ({'result':'sweep'},{'after_reboot':'0'},{'verifications':'0'}):
        rejected(changes,after)
    for changes in ({'pair_upper_ppb':'6000001'},{'off':'0'},{'points':'3'},
                    {'ratio_upper_ppb':'1300000'},{'after_SIG_uV':'25001'}):
        rejected(changes,good)
    return summaries


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--simulate',action='store_true')
    opt=ap.parse_args()
    assert __debug__
    raw=HERE/'fit-response-HOLD.csv'
    if opt.simulate:
        assert render(fresh()).encode()==raw.read_bytes()
    with raw.open() as f:
        data=list(csv.DictReader(f))
    groups=checks(data)
    path=E/'oil_study/four-fit-HOLD.csv'
    with path.open() as f:
        field=list(compare_budgets(groups,csv.DictReader(f)))
    for name,records in (('fit-limits',groups),('fit-service',field)):
        assert (HERE/(name+'-HOLD.csv')).read_bytes()==render(records).encode(),name
    print('Joint fit and drift. Cases',len(data),'profiles',len(groups),
          'field conditions',len(field),'adverse controls',11,'HOLD')


if __name__=='__main__':
    main()
