from test_replay import Writer,run,source
from trip import coverage
from pathlib import Path
from tempfile import TemporaryDirectory
import json

for offset in (0,1200,4500,20001):
 with TemporaryDirectory() as tmp:
    p=Path(tmp)
    for session,base in enumerate((10,30),1):
        w=Writer(p,session,120+session)
        for i in range(112):
            t=4000000+i*100000
            if i%10==0:
                if i in (0,110) and offset: w.add('GC1',t+offset,4,64,source(i),fmt='I8s')
                w.add('GP1',t,1,1000000,1,4+i//10)
                if i==110:w.add('GC1',t-min(offset,4500),4,64,source(i),fmt='I8s')
            if i:w.add('GZ1',t+110000,1,20261214,base*1000+(i-1)*100,i)
            w.add('GT2',t+110000,1,20261214,base*1000+i*100,i+1)
            w.add('GL1',t+110000,1,332000000,-1120000000,i+1,fmt='iiI')
            w.add('GV1',t+110000,1,10000,0,i+1)
    out=p/'out'
    idx=run(p.glob('*.GR1'),out,100)
    plan=json.loads((out/'trip-template.json').read_text())
    plan.update(trip='drive',unit='0000000000000005')
    for item in plan['sessions']:item['trip']='drive'
    if offset>20000:
        try:coverage(out,plan)
        except ValueError:assert all(r['review'] for r in idx)
        else:raise AssertionError('clock reversal')
        continue
    gap,=coverage(out,plan)
    events=[[json.loads(x) for x in (out/r['folder']/'timeline.jsonl').read_text().splitlines()] for r in idx]
    bound=min(x['utc_us'] for x in events[1] if x['utc_us'])-max(x['utc_us'] for x in events[0] if x['utc_us'])
    print('insertion us',offset,'review', [r['review'] for r in idx],'reported',gap['duration_us'],'uncertainty',gap['uncertainty_us'],'actual from mapped timeline',bound)
    assert gap['duration_us']==bound==9000000 and gap['uncertainty_us']==700
    assert not any(r['review'] for r in idx)

from test_replay import Writer,run,source
from trip import coverage
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json
with TemporaryDirectory() as tmp:
 p=Path(tmp)
 for session,base in enumerate((10,30),1):
    w=Writer(p,session,120+session)
    for i in range(112):
        t=4000000+i*100000
        if i%10==0:w.add('GP1',t,1,1000000,1,4+i//10)
        if i:w.add('GZ1',t+110000,1,20261214,base*1000+(i-1)*100,i)
        w.add('GT2',t+110000,1,20261214,base*1000+i*100,i+1)
        w.add('GL1',t+110000,1,332000000,-1120000000,i+1,fmt='iiI')
        w.add('GV1',t+110000,1,10000,0,i+1)
 file=p/'00000001.GR1'; data=file.read_bytes()
 cuts=Counter()
 for i in range(512*10,len(data)+1,512):
    file.write_bytes(data[:i])
    out=p/str(i)
    idx=run(p.glob('*.GR1'),out,100)
    plan=json.loads((out/'trip-template.json').read_text())
    plan.update(trip='drive',unit='0000000000000005')
    for item in plan['sessions']:item['trip']='drive'
    try:gap,=coverage(out,plan)
    except ValueError as e:
        cuts['failed']+=1
        assert not (out/'coverage.json').exists()
        assert 'UNKNOWN GAP' in (out/'review-only.svg').read_text()
        view=json.loads((out/'review-only.json').read_text())
        assert not view['certified'] and len(view['sessions'])==2 and all(
            r['gap_to_next_us'] is None and r['verified_blocks'] for r in view['sessions'])
        if cuts['failed']==1:
           m=json.loads((out/idx[0]['folder']/'manifest.json').read_text())
           print(i,'bytes',data[i-32:i-29],str(e),m.get('fix_conflicts'),m['last_verified'],m['gaps'],m['segments'][0]['tail_bytes'])
    else:cuts['success']+=1
 print(cuts)
 assert cuts==dict(failed=8,success=11)
