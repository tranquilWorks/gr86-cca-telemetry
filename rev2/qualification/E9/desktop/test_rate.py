import csv,tempfile,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'desktop'))
from test_replay import Writer,run
for phase in [100,None]:
 with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    w=Writer(root,1,123)
    events=[]
    for n in range(101):
        stamp=1000000+n*100000
        if n%10==0: events.append((stamp,'GP1',(1000000,1,n//10+1),'III'))
        tick=stamp+110000
        events.extend([(tick,'GT1',(20261214,10000+n*100,n+1),'III'),(tick,'GL1',(332000000+n*10,-1120000000,n+1),'iiI'),(tick,'GV1',(7777,0,n+1),'III')])
    for t,magic,parts,fmt in sorted(events,key=lambda x:x[0]):w.add(magic,t,1,*parts,fmt=fmt)
    out=root/'out';idx=run([w.path],out,phase)
    r=out/idx[0]['folder']
    with (r/'channels.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==303 and sum(bool(v['value']) for v in rows)==(303 if phase else 0)
    print('phase bound',phase,'review',idx[0]['review'],'num channel samples valid',sum(bool(v['value']) for v in rows),'of',len(rows),'latencies',{r['solution_latency_us'] for r in map(json.loads,(r/'timeline.jsonl').read_text().splitlines()) if 'solution_latency_us' in r})
