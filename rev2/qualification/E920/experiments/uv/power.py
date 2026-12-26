"""Route-to-route DC comparisons, including both rejected copper joins."""
from collections import defaultdict
import csv
import json
import math
import os
from pathlib import Path
import shutil
import sys

import parts
import transfer as t
from k_routes import SPLIT
from ten_stage import E, MARK, run, scratch

HERE=parts.HERE
CASES={'single-tap':75,'split-tap':108,'bridge-tap':108,'stitch-tap':108,
       'single-loaded':1384,'split-loaded':1472,'split-return':128}


def table(f):
    with f.open(newline='') as stream:
        return list(csv.DictReader(stream))


def limits(rows):
    """Corresponding positive-path bounds in buck/input_network.Ports.values, mOhm."""
    r={(v['source'],v['read']):float(v['mOhm']) for v in rows}
    assert len(r)==len(rows)
    def d(a):
        return r[a,a]
    t,p,q,s,a,f='R128.1 C140.1 C1401.1 C128.1 C127.1 R123.1'.split()
    x,gn,o,g='R151.1 R401.1 U1401.12 R906.1'.split()
    mutual=r[x,gn]
    tx=d(t)-r[t,s]+mutual
    route=d(gn)+d('U403.1')
    gps=4.90-.030-.00093*(d(t)+43.24+mutual)-.000055*(50+route)
    vin=max(map(d,('U151.1','U151.2','U151.16')))
    feed=d(x)-mutual+d('U152.1')+vin
    return [('P to T',d(t),0,2.5),
        ('P bypass 140',d(p),0,1.1*1.29275),
        ('P bypass 1401',d(q),0,1.1*1.22232),
        ('P bypass shared',r[p,q],0,1.1*.8973),
        ('feedback',d(f),0,1.1*98.07672),
        ('T to X upper',43.24+tx,36.66,45.34),
        ('T to X lower',36.66+tx,36.66,45.34),
        ('X mutual',mutual,0,1.5),('X sensor',d(o),10,110),
        ('analog low',940+d(g),960,1100),('analog high',1060+d(g),960,1100),
        ('X to GPS',route,0,55.5),
        ('U403 to U401 feed',d('U401.1'),0,35),
        ('U403 DC (mV)',1000*gps,4800,5500),
        ('X to Y high',182+feed,141,230),
        ('X to Y low',141+feed,141,230)]


def compare(tag,rows):
    groups=defaultdict(list)
    for row in rows:
        groups[row['width'],row['case']].append(row)
    assert set(groups)=={(w,k[0]) for w in ('0.8','0.9') for k in t.CORNERS}
    delta=[]
    failures=[]
    by_path=defaultdict(list)
    for width in ('0.8','0.9'):
        prefix='pwm80' if width=='0.8' else 'pwm'
        parent=table(E/'buck'/(prefix+'-terminals-HOLD.csv'))
        old={(q['case'],q['port1'],q['port2']):float(q['mOhm']) for q in parent}
        for key,temperature,stack,scale,phase in t.CORNERS:
            members=groups[width,key]
            assert all((float(q['temp_C']),q['stack'],float(q['phase']))==(temperature,stack,phase)
                       for q in members)
            pairs={(key,q['source'],q['read']):float(q['mOhm']) for q in members}
            assert len(pairs)==len(members)==(173 if tag=='single' else 184)
            common=set(old)&set(pairs)
            assert len(common)==164
            delta.extend(abs(pairs[p]-old[p]) for p in common)
            for name,v,lo,hi in limits(members):
                by_path[name].append(v)
                if not lo<=v<=hi:
                    failures.append((key,width,name))
                    # Same 940 mOhm resistor stress control on the fitted cold case.
                    original,=[r for r in table(E/'buck'/(prefix+'-budgets-HOLD.csv'))
                        if r['matrix']==key and r['path']=='analog plus 0.94']
                    assert original['within']=='False' and abs(float(original['value'])*1000-v)<1e-5
    assert failures==[('cold',width,'analog low') for width in ('0.8','0.9')]
    assert max(delta)<1e-6 if tag=='single' else 2.162<max(delta)<2.163
    print(tag,'peak mOhm', {name:round(max(by_path[name]),6) for name in
            ('X mutual','T to X upper','X to Y high','X to GPS')},
            'U403 min mV',round(min(by_path['U403 DC (mV)']),6),
            'cold analog low stress, mOhm',round(min(by_path['analog low']),6))


def check(name,generated=None):
    tag,sweep=name.split('-')
    rows=table(HERE/(name+'-HOLD.csv'))
    assert len(rows)==CASES[name] and t.SPLIT==SPLIT
    assert all((r['geometry'],r['layout'],r['sweep'])==(t.TAGS[tag],tag,sweep) for r in rows)
    assert all(0<=float(r['residual_A'])<1.1e-9 and int(r['iterations'])>0 for r in rows)
    assert all(math.isfinite(float(r[x])) for r in rows for x in ('mOhm','between_mOhm'))
    if sweep=='loaded':
        compare(tag,rows)
    elif sweep=='tap':
        rx=[float(r['mOhm']) for r in rows if (r['source'],r['read'])==('R151.1','R401.1')]
        assert len(rx)==3
        if tag in ('single','split'):
            assert 0<=min(rx)<=max(rx)<=1.5
        else:
            assert min(rx)>1.5
        print(tag,'tap mutual min/max mOhm',min(rx),max(rx))
    else:
        assert name=='split-return' and {r['pitch'] for r in rows}=={'0.12','0.1'}
        assert all(r['net']=='GND' and r['drive']=='U123.2' for r in rows)
        print('Local return, peak between ports mOhm',max(float(r['between_mOhm']) for r in rows))
    if generated:
        actual=table(generated)
        assert len(actual)==len(rows)
        for a,b in zip(rows,actual,strict=True):
            assert a.keys()==b.keys()
            for key,x in a.items():
                if key in ('mOhm','between_mOhm'):
                    assert math.isclose(float(x),float(b[key]),rel_tol=1e-7,abs_tol=1e-7)
                elif key=='residual_A':
                    assert 0<=float(b[key])<1.1e-9
                elif key=='iterations':
                    assert int(b[key])>0
                else:
                    assert x==b[key],(name,key,x,b[key])


def control(root,variant):
    assert variant in ('bridge','stitch')
    work=root/variant
    src=root/'split'
    scratch(src)
    work.mkdir()
    for item in (MARK,'new.xml','extract.py'):
        shutil.copyfile(src/item,work/item)
    scratch(work)
    shutil.copytree(E/'cad',work/'cad')
    (work/'evidence').mkdir()
    run(work,os.environ['PY'],'-B',HERE/'tapboard.py',variant)
    run(work,os.environ['PY'],'-B','extract.py')
    run(work,os.environ['CAM'],'-B',HERE/'power.py',work,variant)


def full(root):
    for variant in ('bridge','stitch'):
        control(root,variant)
    for name in CASES:
        tag,sweep=name.split('-')
        dest=root/(name+'.csv')
        run(root,os.environ['CAM'],'-B',HERE/'transfer.py',root/tag,tag,sweep,dest)
        check(name,dest)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3 or sys.argv[2] not in ('bridge','stitch'):
        raise SystemExit('Call verify.py')
    from hashlib import sha256
    import ten_read as read
    work=Path(sys.argv[1]).resolve()
    scratch(work)
    raw=json.loads((work/'evidence/board.json').read_bytes())
    wing=json.loads((HERE/'split-wing-HOLD.json').read_bytes())
    data=read.compact(read.reference(raw,wing))
    assert sha256(data).hexdigest()==t.TAGS[sys.argv[2]]
    (work/'sorted.json').write_bytes(data)
