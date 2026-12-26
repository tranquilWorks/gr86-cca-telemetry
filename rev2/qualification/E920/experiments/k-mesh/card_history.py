"""Independent connected and forced-open card histories on the KEMET plate."""
from types import FunctionType,SimpleNamespace
from itertools import product
import subprocess
from pathlib import Path
import csv
from tempfile import TemporaryDirectory
import responses as tests
from responses import cap,m,t,p,CHECK
from basis import opening as op,transfer as tr


def opening_commands(data):
    """Carry the primary and crossed 29-offset pulses through the four controllers."""
    units=tests.sets(data)
    groups={k:cap.setpoint(units[n],k) for k,n in
            (('mixed','rated'),('mixedUpper','upper'))}
    def trial_rows(q):
        CHECK(q is data,'single card catalog')
        return groups.values()
    commands=FunctionType(op.inputs.__code__,vars(op)|dict(
        mixed=SimpleNamespace(trials=trial_rows)))
    return commands


def open_plate(data,workers,subset=False):
    commands=opening_commands(data)
    solve=FunctionType(op.corners.__code__,vars(op)|dict(inputs=commands,
              code=lambda fine:p.compiled('open',fine)))
    yield from solve(data,workers,subset)


def linked(data):
    """Fixed SD draw with both commanded and simultaneous host edges."""
    units=tests.sets(data)
    for name,kw in op.selected():
        for n,sw in (('rated',8.),('rated',8.16),('rated',12.),('rated',None),
                     ('upper',None),('upper',34.788),('life85',None),('floor',12.)):
            b=units[n]
            for amp,both in ((1.,False),(1.01,False),(1.,True)):
                yield name,kw,b,dict(case='joint',name=n,amp=amp,switch=sw or b.t.cap[7],both=both)
        for deg,cu,values in ((-40,.542,(.125,.20)),(25,.78,(.090,.155)),(125,1.10,(.160,.2,.2065))):
            b=units['linked'+str(deg)]
            for ohm in values:
                for extra in (0.,3.12):
                    yield name,kw|dict(temp=deg,copper=cu),b,dict(case='same',name=b.name,
                         amp=1.01,ohm=ohm,switch=b.t.cap[7]+extra)
        if name!='V11960':
            continue
        for label in ('rated','upper','linked125'):
            b=units[label]
            for sw,ohm in product((8.,b.t.cap[7],34.788),(.06,.09,.11,.125,.16,.18,.19,.20,.2065,.21,.225)):
                yield name,kw,b,dict(case='on',name=label,amp=1.01,ohm=ohm,switch=sw)
        b=units['rated']
        for amps in (.088,.18367,.244):
            for sw in (8.,b.t.cap[7]):
                for ohm in (.09,.16,.2,.2065):
                    yield name,kw,b,dict(case='static',name='rated',amp=1.01,ohm=ohm,
                                             switch=sw,current=amps)
        for sw in (8.,b.t.cap[7],34.788,54.632):
            for rise in (.09,.11,.25,.5,1.,5.,25.):
                yield name,kw,b,dict(case='speed',name='rated',amp=1.01,rise=rise,switch=sw)


def services(data,study=None):
    with TemporaryDirectory() as f:
        exe=m.s.build(f,p.compiled('feed'))
        for i,(name,kw,b,params) in enumerate(linked(data) if study is None else study):
            item=cap.setpoint(b,b.name,params['switch'])
            cmd,meta=tr.command(17,data,name,kw,item,params,f'Kx{i:04d}')
            meta['branches']=p.r.N
            legs=[float(x) for x in cmd.split()[28:28+p.r.N]]
            CHECK(abs(sum(legs[x]for x in p.r.SW)-params['switch'])<1e-7 and
                  abs(sum(legs[x]for x in p.r.DOWN)-meta['remote_uF'])<1e-7 and
                  abs(sum(legs[x]for x in p.r.UP)-meta['local_uF'])<1e-7,'capacitor sums')
            (Path(f)/'input').write_text(cmd+'\n')
            subprocess.run([exe,'input','result'],cwd=f,check=True,timeout=120)
            with (Path(f)/'result').open() as stream:
                row,=csv.DictReader(stream,fieldnames=tr.FIELDS)
            CHECK(row['id']==cmd.split()[0] and row['samples']=='27','connected history')
            out={k:float(v) for k,v in row.items()if k!='id'}
            peak=max(-out['trough_mA'],out['peak_feed_mA'])
            if i%10==0:
                print('service',i,name,params['case'],round(peak,5),round(out['max_abs_mV'],5),flush=True)
            yield dict(id=row['id'],**meta,**out,margin244_mA=244.-peak,
                       margin50_mV=50.-out['max_abs_mV'],previous_guard_mV=50.-peak*.2065,
                       threshold_current_mA=meta['setpoint_mA']-peak+244.)



def charge_variants(inputs):
    # K electrodes at slots 4 and the position of C817. Extra charge resides at C803.
    for line in inputs:
        z=line.split()
        tag=z[0].split('_')[-1]
        if tag not in ('minimum','upper','near'):
            continue
        charge=float(z[32])+float(z[28+p.r.SW[-1]])
        if tag=='upper':
            CHECK(abs(charge-31.668)<1e-8,'upper socket')
            options=(('filled',34.788),('large',54.632))
        elif tag=='near':
            CHECK(charge==8.,'fixture')
            options=(('mid',12.),('independent',34.788))
        else:
            CHECK(12.<charge<14.,'loaded socket')
            options=(('seated',charge+3.12),('five',charge+5.))
        for label,target in options:
            out=z.copy()
            out[0]=out[0].split('_')[0]+'_'+label
            out[32]=str(target-float(z[28+p.r.SW[-1]]))
            yield ' '.join(out)


def connected_source():
    import feed
    code=FunctionType(feed.source.__code__,vars(feed)|dict(
                       opening=SimpleNamespace(code=lambda:p.compiled('open'))))()
    CHECK(code.count('p.i[16]')==1,'feed witness electrode')
    return code.replace('p.i[16]',f'p.i[{p.r.SW[-1]}]')


def connected(data,workers):
    import feed
    samples=opening_commands(data)
    stimuli=list(samples(data,False))+list(samples(data,True))
    fixed=set(stimuli)
    stimuli.extend(list(charge_variants(stimuli)))
    CHECK(len(fixed)==36 and len(stimuli)==len(set(stimuli))==60,'active+challenge feeds')
    with m.TemporaryDirectory() as tmp,m.ProcessPoolExecutor(workers) as pool:
        exe=m.s.build(tmp,connected_source())
        for cmd,rows in zip(stimuli,pool.map(feed.run,((exe,x)for x in stimuli)),strict=True):
            split=cmd.split()
            bank=float(split[32])+float(split[28+p.r.SW[-1]])
            for i,r in enumerate(rows):
                row={k:float(v)for k,v in r.items()if k not in ('id','band')}
                peak=max(row['max_feed_mA'],-row['min_feed_mA'])
                spare=50.-row['gap_mV']
                yield dict(id=r['id'],scene=r['id'].split('_')[-1],matched=cmd in fixed,
                           socket_uF=bank,phase=feed.BANDS[i],**row,feed_guard_mA=244.-peak,
                           nominal_guard_mV=spare,paired1_guard_mV=spare-2.,
                           max_each_uV=spare*500.,stress=i==0,
                           stimulus=m.sha256(cmd.encode()).hexdigest())

