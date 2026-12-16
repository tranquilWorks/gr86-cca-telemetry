from test_replay import Writer,run,source
from trip import coverage
from pathlib import Path
from tempfile import TemporaryDirectory
import json

for offset in (0,1200,4500):
 with TemporaryDirectory() as tmp:
    p=Path(tmp)
    for session,base in enumerate((10,30),1):
        w=Writer(p,session,120+session)
        for i in range(112):
            t=4000000+i*100000
            if i%10==0:
                if i==0 and session==2 and offset: w.add('GC1',t+offset,4,64,source(i),fmt='I8s')
                w.add('GP1',t,1,1000000,1,4+i//10)
            if i:w.add('GZ1',t+110000,1,20261214,base*1000+(i-1)*100,i)
            w.add('GT2',t+110000,1,20261214,base*1000+i*100,i+1)
            w.add('GL1',t+110000,1,332000000,-1120000000,i+1,fmt='iiI')
            w.add('GV1',t+110000,1,10000,0,i+1)
    out=p/'out'
    idx=run(p.glob('*.GR1'),out,100)
    plan=json.loads((out/'trip-template.json').read_text())
    plan.update(trip='drive',unit='0000000000000005')
    for item in plan['sessions']:item['trip']='drive'
    gap,=coverage(out,plan)
    events=[[json.loads(x) for x in (out/r['folder']/'timeline.jsonl').read_text().splitlines()] for r in idx]
    bound=min(x['utc_us'] for x in events[1] if x['utc_us'])-max(x['utc_us'] for x in events[0] if x['utc_us'])
    print('insertion us',offset,'review', [r['review'] for r in idx],'reported',gap['duration_us'],'uncertainty',gap['uncertainty_us'],'actual from mapped timeline',bound)
