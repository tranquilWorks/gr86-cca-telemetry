"""Exercise the independent A01 reconstruction and actual modeled branch currents."""
from argparse import ArgumentParser
from copy import deepcopy
import csv
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import fuse_trace as trace
from prereg import E, digest, save

OUT = 'fuse-traces-HOLD.csv'
MARGIN = 'fuse-integrals-HOLD.json'


def slow(t, x, step):
    # Independent oracle. Integrate by interpolating both clipped ends.
    from bisect import bisect_right
    def level(p):
        k = min(len(t)-2, bisect_right(t,p)-1)
        return x[k]+Fraction(x[k+1]-x[k], t[k+1]-t[k])*(p-t[k])
    def energy(z):
        knots = [z]+[a for a in t if z < a < z+step]+[z+step]
        total = Fraction()
        for q,p in zip(knots,knots[1:]):
            a,b = level(q),level(p)
            total += (p-q)*(a*a+a*b+b*b)/3
        return total
    times = sorted({Fraction(z) for a in t for z in (a,a-step) if t[0] <= z <= t[-1]-step})
    trial = set(times)
    for left,right in zip(times,times[1:]):
        for sign in (-1,1):
            p = level(left)+sign*level(left+step)
            q = level(right)+sign*level(right+step)
            if p*q < 0:
                trial.add((p*right-q*left)/(p-q))
    return max(energy(z) for z in trial)


def referee(t,x,a,z,e=0):
    # Independent Simpson integration with exact midpoints. Split at
    # all zero crossings even when only the sign of the trace changes.
    total=Fraction()
    for v,w,m,n in zip(t,t[1:],x,x[1:]):
        l,h=max(a,v),min(z,w)
        if l>=h:
            continue
        roots=[l,h]
        if m*n<0:
            root=Fraction(m*w-n*v,m-n)
            if l<root<h:
                roots.insert(1,root)
        def sq(p):
            return (abs(Fraction(m*(w-p)+n*(p-v),w-v))+e)**2
        for s,f in zip(roots,roots[1:]):
            total+=(f-s)*(sq(s)+4*sq(Fraction(s+f,2))+sq(f))/6
    return total


def uncertain():
    rng=Random(41203)
    inside=0
    for _ in range(96):
        t=sorted({0,101,*(rng.randrange(1,101) for i in range(9))})
        x=[rng.randrange(-990000,990001) for i in t]
        e=rng.randrange(10000,36001)
        c=rng.randrange(300000,760001)
        a,z,u=23,77,19
        samples=set(t+[a-u,a+u,z-u,z+u])
        for i,(left,right) in enumerate(zip(x,x[1:])):
            for y in (c,-c):
                if (left-y)*(right-y)<0:
                    part=Fraction(y-left,right-left)
                    samples.add((1-part)*t[i]+part*t[i+1])
        def energy(q):
            return referee(t,x,0,q)-c*c*q
        best=max(energy(p) for p in samples if abs(p-z)<=u)
        worst=min(energy(p) for p in samples if abs(p-a)<=u)
        got,l,h=trace.hot_excess(t,x,a,z,u,c)
        assert abs(a-l)<=u and abs(z-h)<=u
        assert got==best-worst==referee(t,x,l,h)-c*c*(h-l)
        inside+=abs(a-l)<u or abs(z-h)<u
        assert trace.guarded_pulse(t,x,a,z,u,e)==referee(t,x,a-u,z+u,e)
    assert 10<inside<96
    return inside


def controls():
    rng = Random(7459032)
    interior = 0
    for i in range(160):
        t = [rng.randrange(-200,200)]
        for _ in range(rng.randrange(1,14)):
            t.append(t[-1]+rng.randrange(1,100))
        x = [rng.randrange(-500,501) for _ in t]
        w = rng.randint(1,t[-1]-t[0])
        value,when = trace.rolling(t,x,w)
        assert value == slow(t,x,w), (t,x,w)
        interior += when not in t and when+w not in t
    assert interior > 10
    # Absolute signed current, singular constant and triangular cases.
    assert trace.rolling([0,8],[-3,3],8)[0] == 24
    assert trace.rolling([10,30,50], [0,20,0], 17)[1] == Fraction(43,2)
    assert trace.rolling([0,1,3,50],[21]*4,49)[0] == 49*21**2
    # Stress input format, acquisition identities and false peak-only receipts.
    raw = trace.HEADER+b'\n0,1150000,500000,650000\n60000000,1300000,550000,750000\n120000000,1150000,500000,650000\n'
    decode = lambda s:trace.decode(BytesIO(s))
    data = decode(raw)
    def receipt(series,blob):
        r = trace.reconstruct(series)
        branches = r['branches']
        for k,row in branches.items():
            del row['roll_start_ns']
            row.update(error_ua=10000,hot_limit_ua=trace.HOT[k])
        return dict(samples=dict(first_ns=r['first_ns'],last_ns=r['last_ns'],time_error_ns=1),
                    scope=sha256(blob).hexdigest(),phase='synthetic',branches=branches)
    w = receipt(data,raw)
    trace.validate(data,w)
    failures = {}
    def reject(label,op):
        try:
            op()
        except ValueError as exc:
            failures[label] = str(exc)
        else:
            raise AssertionError(label)
    for k,replacement in [('extra field',raw.replace(b',500000,',b',,500000,')),
                          ('truncated',raw.rsplit(b'\n',2)[0]),
                          ('noninteger',raw.replace(b'650000',b'650000.0')),
                          ('duplicate',raw.replace(b'60000000',b'0')),
                          ('reverse',raw.replace(b'60000000',b'150000000')),
                          ('header',raw.replace(b'F1101_ua',b'F101_ua'))]:
        reject(k,lambda:decode(replacement))
    with TemporaryDirectory() as root:
        def put(what,ext):
            key = Path(root)/(sha256(what).hexdigest()+ext)
            key.write_bytes(what)
            return key
        scope = put(raw,'.scope')
        def check(content):
            trace.readback(put(content,'.json'),scope)
        positive = json.dumps(dict(windows=[w])).encode()
        owner = scope.with_suffix('.owner.json')
        valid = dict(step='A01', index=sha256(positive).hexdigest(), slot=0)
        reject('owner missing',lambda:check(positive))
        for key,value in (('index','0'*64),('step','I05'),('slot',1),('slot',False)):
            owner.write_text(json.dumps(dict(valid,**{key:value})))
            reject('owner '+key+' '+type(value).__name__,lambda:check(positive))
        owner.unlink()
        proxy = put(json.dumps(valid).encode(),'.json')
        owner.symlink_to(proxy)
        reject('linked owner',lambda:check(positive))
        owner.unlink()
        owner.write_bytes(proxy.read_bytes())
        check(positive)
        reject('scope reuse',lambda:check(json.dumps(dict(windows=[w,w])).encode()))
        reject('duplicate field',lambda:check(b'{"windows":[], '+positive[1:]))
        scope.write_bytes(raw+b'\n')
        reject('raw bytes',lambda:check(positive))
    for name,b in w['branches'].items():
        for k in b:
            trial = deepcopy(w)
            trial['branches'][name][k] = b[k] + (-1 if k=='error_ua' else 2)
            reject(name+' '+k,lambda:trace.validate(data,trial))
    # Recalculating the summary must not hide the two fuse failures, or
    # an aggregate that is plausible globally but inconsistent locally.
    for label,vals in [
        ('pulse', [(1400000,810000,590000),(1300000,550000,750000),(1150000,500000,650000)]),
        ('balance', [(1150000,500000,650000),(1269999,550000,750000),(1150000,500000,650000)]),
        ('main RMS', [(1240000,590000,650000),(1240001,590001,650000),(1240000,590000,650000)]),
        ('display RMS', [(1240000,500000,740000),(1240001,500000,740001),(1240000,500000,740000)])]:
        seq = [data[0],*zip(*vals)]
        reject(label,lambda:trace.validate(seq,receipt(seq,b'')))
    for name in ('main RMS','display RMS'):
        assert 'RMS' in failures[name]
    hot = deepcopy(w)
    for b in hot['branches'].values():
        b['hot_rms_ua'] = min(b['peak_ua'],b['hot_limit_ua']-b['error_ua'])
    trace.validate(data,hot,[(10000,20000)])
    reject('outside capture',lambda:trace.validate(data,hot,[(-1,20000)]))
    reject('late window',lambda:trace.validate(data,hot,[(120000000,120100000)]))
    reject('matched peak, hot RMS miss',lambda:trace.validate(data,hot,[(59000000,61000000)]))
    assert 'cycle RMS' in failures['matched peak, hot RMS miss']
    hot['branches']['F1']['hot_rms_ua'] = 1100000
    reject('wrong hot receipt',lambda:trace.validate(data,hot,[(11000000,12000000)]))
    # Five time units per current step from -5 to +10, then 15 at +10.
    physical = Fraction(5*(10**3-(-5)**3),3)+15*10**2
    assert trace.hot_cycle([0,100,130],[-10,10,10],25,115) == physical/90
    assert len(failures)==44
    assert trace.hot_excess([0,20],[-5,-5],3,17,2,5)[0]==0
    # A measured cycle barely clears the derated RMS at the selected
    # endpoints. Clock uncertainty alone permits enough shift to fail.
    boundary=deepcopy(w)
    for b in boundary['branches'].values():
        b['hot_rms_ua']=min(b['peak_ua'],b['hot_limit_ua']-b['error_ua'])
    start,finish=52000000,55900000
    selected=[(start,finish)]
    trace.validate(data,boundary,selected)
    boundary['samples']['time_error_ns']=200000
    reject('clock band',lambda:trace.validate(data,boundary,selected))
    assert 'cycle boundary RMS' in failures['clock band']
    reject('clock band before record',lambda:trace.validate(data,boundary,[(100000,800000)]))
    reject('clock band after record',lambda:trace.validate(data,boundary,[(118000000,119990000)]))
    reject('clock band overlap',lambda:trace.validate(data,boundary,[(500000,900000)]))
    negative=deepcopy(boundary)
    negative['branches']['F1101']['hot_rms_ua']=-740000
    reject('negative hot',lambda:trace.validate(data,negative,[(2000000,3000000)]))
    from math import ceil
    a,z,u=20000000,40000000,200000
    pulse=[('F1101',a,z)]
    packed=deepcopy(boundary)
    b=packed['branches']['F1101']
    bound=ceil(referee(data[0],data[3],a-u,z+u,10000)/10**12)
    measured=round(referee(data[0],data[3],a,z)/10**12)
    b.update(pulse_a2ns=measured,pulse_error_a2ns=bound-measured,pulse_limit_a2ns=bound)
    trace.validate(data,packed,[],pulse)
    for k,delta in [('pulse_limit_a2ns',-1),('pulse_error_a2ns',-1),('pulse_a2ns',2)]:
        bad=deepcopy(packed)
        bad['branches']['F1101'][k]+=delta
        reject(k,lambda:trace.validate(data,bad,[],pulse))
    reject('pulse clipped',lambda:trace.validate(data,packed,[],[('F1101',0,z)]))
    reject('pulse branch',lambda:trace.validate(data,packed,[],[('F1.3',a,z)]))
    reject('pulse duplicate',lambda:trace.validate(data,packed,[],pulse*2))
    assert len(failures)==55
    return dict(oracle=160,interior=interior,endpoint_oracle=96,endpoint_interior=uncertain(),
                pulse_oracle=96,border_nominal_ua=trace.nearest_rms(
                  trace.hot_cycle(data[0],data[3],start,finish),1),
                border_shifted_ua=trace.nearest_rms(
                  trace.hot_cycle(data[0],data[3],start+u,finish+u),1),
                rejections=failures)


def jobs():
    # Three 36 ms cycles plus the 4.02 ms initial approach. Final-cycle
    # limits, the full measured window, and rolling RMS are distinct.
    for path,corner in (('full','hot'),('short','normal'),('fast','delay')):
        for shape,demand in (('fixed',.70),('sync',.70),('warm',.70),('fixed',.75)):
            yield path,corner,shape,demand,1.
    for shape in ('sync','warm'):
        yield 'full','hot',shape,.70,.25


def simulated():
    import numpy as np
    sys.path.insert(0,str(E/'case'))
    import source,periodic
    assert 'ngspice-39' in subprocess.check_output([os.environ['NGSPICE'],'-v'],text=True)
    source.inputs()
    lead, = [r for r in source.read(E/'buck/watch-tvslead-HOLD.csv')
             if r['candidate']=='candidate' and r['width']=='0.8']
    solve = source.protected.solve
    for p,k,shape,a,step in jobs():
        config,repeated = periodic.schedule(shape,15.8,a,470.)
        spec = (shape,'periodic',p,k,15.8,config['rise_us'],a,470.,step)
        def instrument(*args,observe,**kwargs):
            def scope(*signals):
                # Read the exact current probes before summary reduction.
                r = observe(*signals)
                t,main,remote = [signals[i] for i in (0,11,18)]
                tick = np.rint(t*1e9).astype('int64')
                # Collapsed sub-ns steps at breakpoints are cross-checked
                # below against the retained analog peaks and integrals.
                times = np.unique(tick)
                channels = [main+remote,main,remote]
                probes = [np.rint(np.interp(times*1.e-9,t,x)*1e6).astype('int64') for x in channels]
                capture[:] = [times.tolist(),*[x.tolist() for x in probes]]
                return r
            return solve(*args,observe=scope,**kwargs)
        capture = []
        with TemporaryDirectory() as td:
            row = source.test(instrument,Path(td),lead,spec,repeated)
        result = trace.reconstruct(capture)
        assert result['first_ns'] == 0 and result['last_ns'] == 112020000
        assert result['worst_balance_ua'] <= 1
        for name,pk,rms in zip(trace.CHANNELS,['peak_both','peak_F101','F1101'],
                               ['rms_both','F101_RMS','rms_1101']):
            q = result['branches'][name]
            cycle = trace.hot_cycle(capture[0],capture[1+trace.CHANNELS.index(name)],76020000,112020000)
            exact = trace.nearest_rms(cycle,1)
            yield dict(path=p,corner=k,stimulus=shape,base_A=a,step_us=step,channel=name,cycle_ua=exact,
                       samples=result['samples'],max_interval_ns=result['max_interval_ns'],
                       balance_ua=result['worst_balance_ua'],**q,
                       peak_delta_ua=q['peak_ua']-float(row[pk])*1.e6,
                       rms_delta_ua=q['rms_ua']-float(row[rms])*1.e6,
                       peak_spare_ua=trace.PEAK[name]-10000-q['peak_ua'],
                       rms_spare_ua=trace.HOT[name]-10000-q['rms_ua'],
                       cycle_spare_ua=trace.HOT[name]-10000-float(row[name+'_cycle_A'])*1.e6,
                       roll_vs_hot_ua=trace.HOT[name]-10000-q['roll100_ua'],status='HOLD')
        print('Current trace',p,shape,a,step,result['samples'],result['branches']['F1101']['rms_ua'],flush=True)


def audit(rows):
    assert len(rows)==3*len(list(jobs()))
    changes = []
    worst = dict(peak=0.,rms=0.)
    for r,job in zip(rows,((s,n) for s in jobs() for n in trace.CHANNELS),strict=True):
        s,name = job
        assert (r['path'],r['corner'],r['stimulus'],float(r['base_A']),float(r['step_us'])) == s
        assert r['channel']==name and r['status']=='HOLD'
        n = lambda k:int(r[k])
        assert 100000 < n('samples') < 1000000 and n('balance_ua') in (0,1)
        assert 0 < n('max_interval_ns') <= 1000*s[-1]+1
        assert 0 <= Fraction(r['roll_start_ns']) <= 12020000
        assert 0 < min(n('roll100_ua'),n('rms_ua')) <= max(n('roll100_ua'),n('rms_ua')) <= n('peak_ua')
        assert trace.PEAK[name]-10000-n('peak_ua') == n('peak_spare_ua') > 0
        assert trace.HOT[name]-10000-n('rms_ua') == n('rms_spare_ua')
        assert trace.HOT[name]-10000-n('roll100_ua') == n('roll_vs_hot_ua')
        assert abs(trace.HOT[name]-10000-n('cycle_ua')-float(r['cycle_spare_ua'])) <= 1.
        assert (n('cycle_ua')>trace.HOT[name]-10000) == (float(r['cycle_spare_ua'])<0)
        assert abs(n('rms_ua')**2*112020000-n('i2t_a2ns')*10**12) <= 112020000*(n('rms_ua')+1)+5*10**11
        for k in worst:
            delta = abs(float(r[k+'_delta_ua']))
            assert 0 <= delta < 15
            worst[k] = max(worst[k],delta)
        if s[-1] == .25:
            other, = [v for v in rows if v['path']=='full' and
                      v['channel']==name and v['stimulus']==s[2] and v['step_us']=='1.0']
            changes.append(max(abs(n(k)-int(other[k])) for k in ('rms_ua','roll100_ua','peak_ua')))
    assert len(changes)==6 and max(changes)<50
    negative = [r for r in rows if int(r['rms_spare_ua']) < 0]
    assert len(negative)>=3 and all(r['channel']=='F1101' for r in negative)
    return dict(comparisons=len(rows),max_refinement_ua=max(changes),whole_fails=len(negative),
                cycle_fails=sum(float(r['cycle_spare_ua'])<0 for r in rows),
                rolling_over_hot=sum(int(r['roll_vs_hot_ua'])<0 for r in rows),
                max_delta_ua=worst)


def main():
    a = ArgumentParser(description=__doc__)
    a.add_argument('--simulate',action='store_true')
    a.add_argument('--write',action='store_true')
    p = a.parse_args()
    assert __debug__ and (not p.write or p.simulate)
    branches = [r.get('ref')+'.'+r.get('pin') for net in ET.parse(E/'checks/native.xml').find('nets')
                if net.get('name')=='RAW_12V' for r in net]
    assert sorted(branches)==['F1.3','F101.1','F1101.1','TP101.1']
    checks = controls()
    if p.simulate:
        save(OUT,list(simulated()),p.write)
    with (E/'checks'/OUT).open(newline='') as f:
        results = audit(list(csv.DictReader(f)))
    files = ('design/fuse_test.py','design/fuse_trace.py','case/source.py','case/periodic.py',
             'buck/input_display.py','buck/input_protected.py','buck/watch-tvslead-HOLD.csv',
             'cad/GR86_Rev1.kicad_pcb','checks/native.xml','checks/'+OUT)
    record = dict(controls=checks,results=results,hashes={f:digest(f) for f in files},status='HOLD')
    save(MARGIN,record,p.write)
    print(len(checks['rejections']),'refusals, trace reconstruction',results)


if __name__=='__main__':
    main()
