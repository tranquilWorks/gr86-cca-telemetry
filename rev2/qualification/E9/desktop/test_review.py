import json,io,csv,contextlib,tempfile
from pathlib import Path
from test_replay import Writer,create,gr,run,record,P
from trip import coverage

def rejects(fn):
    try: fn()
    except ValueError:return
    raise AssertionError('invalid trip accepted')

def merge(files):
    target=io.BytesIO()
    state=gr.FamilyState(filename_family='00000001')
    with contextlib.redirect_stderr(io.StringIO()):
        for data in files:
            if gr.read(io.BytesIO(data),target,None,family=state):return False,target.getvalue()
            assert state.verified_bytes==len(data)
    return True,target.getvalue()

def test(root):
    a=Writer(root,1)
    files=[]
    for i in range(3):
        if i:a.start(i)
        for j in range(4):a.add('GP1',1000000*(a.seq+1),1,1000000,1,a.seq)
        files.append(a.path.read_bytes())
    valid,merged=merge(files)
    assert valid and merged==files[0]+files[1][64:]+files[2][64:]
    output=io.StringIO()
    assert not gr.read(io.BytesIO(merged),None,output,family=gr.FamilyState())
    rows=list(map(json.loads,output.getvalue().splitlines()))
    assert [r['kind'] for r in rows[:2]]==['header','identity']
    assert [r['sequence'] for r in rows[2:]]==list(range(12))
    for boot,unit,n,tag in [(123,4,1,1),(122,5,1,1),(123,5,2,1),(123,5,1,2)]:
        wrong=record('GB1',1,tag,boot,P('<QHBB',unit,n,3,0))
        assert merge([files[0],files[1][:32]+wrong+files[1][64:]])==(False,files[0])
    for cut in [0,31,32,44,63]:
        assert merge([files[0],files[1][:cut]])==(False,files[0])
        assert merge([files[0][:cut]])==(False,b'')
    assert merge([files[0],files[1][:-1]])==(False,files[0]+files[1][64:-32])
    assert merge([files[0],files[1][:-1]+bytes([files[1][-1]^1])])==(False,files[0]+files[1][64:-32])
    assert merge([files[0],files[2]])==(False,files[0])
    assert [p.read_bytes() for p in [root/'00000001.GR1',root/'00000001.001',root/'00000001.002']]==files
    src=root/'trip';src.mkdir()
    for i in range(1,4):
        a=Writer(src,i,100+i)
        for j in range(2 if i<3 else 1):
            # Keep rollover on the first boot. The next boot has only
            # nine seconds of UTC available before its first anchor.
            t=((1<<32)-2000 if i==1 else 2000000)+j*1000000
            a.add('GP1',t,1,1000000,1,j)
            a.add('GT1',t+110000,1,20261214,(i*10+j)*1000,j)
            a.add('GJ1',t+2900,0,2500,500,5)
            a.add('GW1',t+2900,1,501,900,42000,200000,fmt='hhiI')
            a.add('GO1',t+6000,0,410,5600,999)
    out=root/'report'
    results=run(src.iterdir(),out,100)
    sessions=[]
    for r in results:
        report=json.loads((out/r['folder']/'manifest.json').read_text())
        sessions.append(dict(trip='track',folder=r['folder'],boot=r['identity']['boot'],
                             sha256=[p['sha256'] for p in report['segments']]))
    with (out/sessions[0]['folder']/'channels.csv').open() as f:channels=list(csv.DictReader(f))
    filt,raw=channels[:2]
    assert int(raw['boot_us'])==(1<<32)-1600 and int(raw['reference_us'])==(1<<32)+400
    assert int(filt['utc_us'])-int(raw['utc_us'])==2500 and int(raw['uncertainty_us'])==350
    assert int(raw['publication_us'])-int(raw['boot_us'])==5600 and not raw['filter_latency_us']
    with (out/sessions[2]['folder']/'channels.csv').open() as f:assert all(not r['utc_us'] for r in csv.DictReader(f))
    plan=dict(unit='0000000000000005',trip='track',sessions=sessions)
    gaps=coverage(out,plan)
    assert gaps[0]['duration_us']==9000000 and gaps[0]['uncertainty_us']==700
    assert gaps[1]['duration_us'] is None and 'unknown' in (out/'coverage.svg').read_text()
    for bad in [sessions[::-1],sessions[:1]*2,[dict(sessions[0],trip='elsewhere'),sessions[1]],
                [dict(sessions[0],sha256=['wrong']),sessions[1]]]:
        rejects(lambda:coverage(out,dict(plan,sessions=bad)))
    rejects(lambda:coverage(out,dict(plan,unit='wrong')))
    print('PASS three segment reopen and identity faults, ADC skew and wrap, bounded trip coverage and invalid joins')

with tempfile.TemporaryDirectory() as d:test(Path(d))

def test_solution(root):
    src=root/'src'
    src.mkdir()
    def fix(w,t,ms,i):
        at=t+110000
        w.add('GT1',at,1,20261214,ms,i)
        w.add('GL1',at,1,332000000,-1120000000,i,fmt='iiI')
        w.add('GV1',at,1,10000,0,i)
    for i,variant in enumerate(('good','gga_before','gga_after','velocity','lost','unpaired'),1):
        w=Writer(src,i,100+i)
        w.add('GP1',1000000,1,1000000,1,1)
        if variant=='gga_before':w.add('GG1',1080000,0,10000,gr.MISSING,0,0,0,fmt='IiBHB')
        fix(w,1000000,10000,1)
        if variant=='gga_after':w.add('GG1',1150000,0,10000,gr.MISSING,0,0,0,fmt='IiBHB')
        if variant=='velocity':w.add('GV1',1110000,0,gr.MISSING,gr.MISSING,1,fmt='iiI')
        if variant=='unpaired':w.add('GL1',1150000,1,10000,0,99,fmt='iiI')
        if variant=='lost':w.seq+=1
        fix(w,1300000,10300,2)
        w.add('GP1',2000000,1,1000000,1,2)
        fix(w,2000000,11000,3)
    out=root/'result'
    entries=run(src.iterdir(),out,100)
    assert [e['review'] for e in entries]==[False,True,True,True,True,True]
    def channels(e):
        with (out/e['folder']/'channels.csv').open() as f:return list(csv.DictReader(f))
    aligned=channels(entries[0])
    assert len(aligned)==9
    for j,r in enumerate(aligned):
        assert r['timing_basis']=='solution'
        assert int(r['boot_us'])==[1000000,1300000,2000000][j//3]
        assert int(r['utc_us'])%1000000==int(r['boot_us'])%1000000
    for entry in entries[1:4]:assert all(not x['value'] for x in channels(entry))
    plan=dict(trip='restart',unit='0000000000000005',sessions=[])
    for item in entries:
        doc=json.loads((out/item['folder']/'manifest.json').read_text())
        plan['sessions'].append(dict(folder=item['folder'],boot=item['identity']['boot'],trip='restart',
                                      sha256=[r['sha256'] for r in doc['segments']]))
    for item in plan['sessions'][1:]:
        rejects(lambda:coverage(out,dict(plan,sessions=[plan['sessions'][0],item])))
    unknown=root/'unqualified'
    run([src/'00000001.GR1'],unknown)
    with (unknown/entries[0]['folder']/'channels.csv').open() as f:
        assert all(not r['boot_us'] and not r['utc_us'] for r in csv.DictReader(f))
    print('PASS 110 ms receipt offset removed for position and speed, fractional solution, GGA retractions, inconsistent fragments, disputed joins and unverified phase')
with tempfile.TemporaryDirectory() as d:test_solution(Path(d))

def test_discontinuities(root):
    for case,seconds,boot,offset in [
        ('control',[10,11,12,13],102,0),('forward',[10,11,15,16],102,0),
        ('long',[10,11,211,212],102,0),('reverse',[10,11,4,5],102,0),
        ('reverse_tail',[10,11,4],102,0),('overlap',[10,11],101,0),
        ('offset',[10,11],101,3),('same_boot',[10,11],101,10),
        ('power_tail',[10,11],102,0),('interrupted',[10,11],102,0)]:
        src=root/case
        src.mkdir()
        for i,(id_,secs,start) in enumerate([(101,seconds,0),(boot,[20,21],offset)],1):
            w=Writer(src,i,id_)
            for j,sec in enumerate(secs,1):
                t=(j+start)*1000000
                w.add('GP1',t,1,1000000,1,j+start)
                w.add('GT1',t+110000,1,20261214,sec*1000,j)
                if i==1 and j==len(secs) and case=='power_tail':continue
                w.add('GL1',t+110000,1,332000000,-1120000000,j,fmt='iiI')
                w.add('GV1',t+110000,1,10000,0,j)
            if case=='interrupted' and i==1:
                with w.path.open('ab') as f:f.write(b'GZ1')
        out=src/'report'
        result=run(src.iterdir(),out,100)
        plan=json.loads((out/'trip-template.json').read_text())
        plan.update(trip='drive',unit='0000000000000005')
        for item in plan['sessions']:item['trip']='drive'
        if case in ('control','same_boot'):
            pair,=coverage(out,plan)
            assert (pair['duration_us'],pair['uncertainty_us'])==((7 if case=='control' else 9)*1000000,700)
        else:
            (out/'coverage.json').write_text('stale')
            rejects(lambda:coverage(out,plan))
            assert not (out/'coverage.json').exists()
            if case in ('forward','reverse','long'):
                assert result[0]['review']
                directory=out/result[0]['folder']
                assert json.loads((directory/'manifest.json').read_text())['clock_conflicts']
                assert [a['run'] for a in json.loads((directory/'anchors.json').read_text())['0']]==[0,1]
    print('PASS reference 7 s ±700 us, jumps, reversal, torn tails, same-boot overlap, drift and monotone split')

def test_disposition(root):
    for variant in ('withdraw','confirm','lost','omitted','torn','bad_date','void','wrong_id','duplicate'):
        src=root/variant
        src.mkdir()
        w=Writer(src,1)
        for i in range(1,4):
            t=i*1000000
            w.add('GP1',t,1,1000000,1,i)
            valid=int(i>1 or variant!='void')
            w.add('GT2',t+100000,valid,20261214,i*1000,i)
            w.add('GL1',t+100000,valid,332000000 if valid else gr.MISSING,-1120000000 if valid else gr.MISSING,i,fmt='iiI')
            w.add('GV1',t+100000,valid,10000 if valid else gr.MISSING,0 if valid else gr.MISSING,i,fmt='iiI')
            if i==1:
                w.start(1)
                if variant=='lost':w.seq+=1;continue
                if variant=='omitted':continue
                if variant=='void':continue
            for _ in range(2 if i==1 and variant=='duplicate' else 1):
                w.add('GZ1',t+110000,int(variant!='withdraw' or i>1),
                      20261215 if variant=='bad_date' and i==1 else 20261214,i*1000,7 if i==1 and variant=='wrong_id' else i)
            if variant=='torn' and i==1:
                w.path.write_bytes(w.path.read_bytes()[:-1])
                break
        out=src/'report'
        result,=run(src.iterdir(),out,100)
        with (out/result['folder']/'channels.csv').open() as f:data=list(csv.DictReader(f))
        assert bool(data[0]['value'])==(variant=='confirm'),variant
        if variant not in ('confirm','void'):assert result['review']
        if variant!='torn':assert data[-1]['value'],variant
    print('PASS GT2 rollover withdrawal, confirmed, lost and torn correction, wrong epoch/date, void, duplicate and fresh recovery')
with tempfile.TemporaryDirectory() as d:
    test_discontinuities(Path(d))
    test_disposition(Path(d))
