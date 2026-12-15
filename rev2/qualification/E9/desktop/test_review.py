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
            t=(1<<32)-2000+j*1000000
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
