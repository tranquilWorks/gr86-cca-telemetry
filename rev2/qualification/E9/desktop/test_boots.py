"""Check trip chronology with two distinct boot tokens. Run from E9 with PYTHONPATH=desktop."""
from test_replay import Writer,run,record,P
from trip import coverage
from pathlib import Path
from tempfile import TemporaryDirectory
import json,subprocess,sys,hashlib
evidence=Path(__file__).resolve().parents[1]/'checks/631'
cases=[]
for boot_seconds,first in [(4,2),(8,2),(9,2),(10,2),(12,2),(35,2),(35,27)]:
 with TemporaryDirectory() as tmp:
    p=Path(tmp)
    for session,base in enumerate((10,30),1):
        w=Writer(p,session,120+session)
        # SD can record CAN long before GNSS acquisition. Set a real observation
        # close to boot and leave the first qualified PPS until the fix is ready.
        first_us=1000000*(2 if session==1 else first)
        header=record('GH2',1,w.chain,first_us-5000,P('<III',1,2,7+2**17))
        w.path.write_bytes(header+w.path.read_bytes()[32:])
        w.add('GC1',first_us,4,64,b'\0'*4,fmt='I8s')
        for i in range(112):
            t=(4 if session==1 else boot_seconds)*1000000+i*100000
            if i%10==0:
                w.add('GP1',t,1,1000000,1,t//1000000)
            if i:w.add('GZ1',t+110000,1,20261214,base*1000+(i-1)*100,i)
            w.add('GT2',t+110000,1,20261214,base*1000+i*100,i+1)
            w.add('GL1',t+110000,1,332000000,-1120000000,i+1,fmt='iiI')
            w.add('GV1',t+110000,1,10000,0,i+1)
    out=p/'out'
    idx=run(p.glob('*.GR1'),out,100)
    plan=json.loads((out/'trip-template.json').read_text())
    plan.update(trip='drive',unit='0000000000000005')
    for item in plan['sessions']:item['trip']='drive'
    left,right=[json.loads((out/i['folder']/'manifest.json').read_text()) for i in plan['sessions']]
    tail=left['boot_max']-left['last_verified']['boot_us']
    head=right['first_verified']['boot_us']
    assert tail==210000 and head==boot_seconds*1000000 and right['boot_min']==first*1000000
    assert not any(x['review'] for x in idx)
    impossible=(9000000+700)*4001<(tail+head)*4000
    case=dict(first_us=right['boot_min'],tail_us=tail,head_us=head,lower_counter_us=tail+head,
              proposed_us=9000000,uncertainty_us=700)
    cases.append(case)
    # Rejection must clear previously published output on a repeated join.
    for name in ('coverage.json','coverage.svg'):(out/name).write_text('stale')
    try:gap,=coverage(out,plan)
    except ValueError as er:
        assert impossible and 'incompatible observed elapsed' in str(er)
        assert not (out/'coverage.json').exists() and not (out/'coverage.svg').exists()
        case.update(decision='reject',duration_us=None,reason=str(er))
    else:
        assert not impossible and gap['duration_us']==9000000 and gap['uncertainty_us']==700 and not gap['review']
        case.update(decision='retain',duration_us=gap['duration_us'])
        (evidence/'coverage.json').write_bytes((out/'coverage.json').read_bytes())
    print('PASS boot B first sample',first,'s, first verified',boot_seconds,'s,',case['decision'])
    if (boot_seconds,first) in [(4,2),(35,27)]:
        # Exercise the user-facing command including the rejection artifact.
        source=p/'card'
        source.mkdir()
        for f in p.glob('*.GR1'):f.rename(source/f.name)
        attestation=p/'trip.json'
        attestation.write_text(json.dumps(plan))
        cli=p/'cli'
        proc=subprocess.run([sys.executable,str(Path(__file__).with_name('reconstruct.py')),
            str(source),str(cli),'--verified-edge-bound-us','100','--trip',str(attestation)],capture_output=True,text=True)
        assert proc.returncode==(2 if impossible else 0),proc.stderr
        if impossible:
            assert json.loads((cli/'join-rejected.json').read_text())['reason']==case['reason']
            assert not any(cli.glob('coverage.*'))
        else:
            assert (cli/'coverage.json').read_bytes()==(out/'coverage.json').read_bytes()
        assert all((cli/i['folder']/'timeline.jsonl').is_file() for i in idx)
(evidence/'chronology.json').write_text(json.dumps(cases,indent=2)+'\n')

# Boundary with known A tail, same-boot unanchored remount, B without
# anchors and C head. Removing a remount must not lose known A time.
with TemporaryDirectory() as d:
    root=Path(d)
    idx=[]
    plan=dict(trip='trip',unit='unit',sessions=[])
    for i,(boot,lo,hi,stamp) in enumerate([('A',0,1000,0),('A',1200,2000,None),
                                         ('B',900,1000,None),('C',900,1001,1001)]):
        ident=dict(unit='unit',boot=boot)
        pt=None if stamp is None else dict(boot_us=stamp,utc_us=3300 if i else 0,uncertainty_us=350)
        name=str(i)
        item=dict(identity=ident,header=dict(board_profile=7,chain_seed=9),boot_min=lo,boot_max=hi,first_verified=pt,last_verified=pt,
                  segments=[dict(sha256=name,valid_bytes=1,size=1)])
        idx.append(dict(folder=name,identity=ident))
        plan['sessions'].append(dict(folder=name,boot=boot,sha256=[name],trip='trip'))
        (root/name).mkdir()
        path=root/name/'manifest.json'
        def save():
            item.update(decoder='E9.9',clock_points=[dict(pt,count=1)] if pt else [],clock_bound_us=100)
            path.write_text(json.dumps(item))
            idx[-1]['manifest_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            (root/'index.json').write_text(json.dumps(idx))
        save()
    for span in (4000,4001,4002):
        item['boot_max']=item['first_verified']['boot_us']=span-3000
        save()
        try:assert all(x['duration_us'] is None for x in coverage(root,plan)) and span<=4001
        except ValueError as exc:assert span==4002 and 'incompatible' in str(exc)
    # Unknown clock origin cannot turn an otherwise possible gap into a
    # certified duration, even when the attestation lists a valid boot.
    item['boot_max']=item['first_verified']['boot_us']=1001
    header=item.pop('header')
    save()
    try:coverage(root,plan)
    except ValueError as exc:assert 'clock origin' in str(exc)
    else:raise AssertionError('accepted unknown clock')
    item['header']=header
    ident['boot']=plan['sessions'][-1]['boot']='A'
    save()
    (root/'index.json').write_text(json.dumps(idx))
    try:coverage(root,plan)
    except ValueError as exc:assert 'reused boot' in str(exc)
    else:raise AssertionError()
    assert not (root/'coverage.json').exists()
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
    import challenge98
    challenge98.clocks(baseline=False)
    print('PASS 4000 / 4001 / 4002 us, two unanchored mounts, A-B-A')
