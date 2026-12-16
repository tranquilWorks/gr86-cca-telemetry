"""Check trip chronology with two distinct boot tokens. Run from E9 with PYTHONPATH=desktop."""
from test_replay import Writer,run
from trip import coverage
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys
fixed='--fixed' in sys.argv
for boot_seconds in (4,12,35):
 with TemporaryDirectory() as tmp:
    p=Path(tmp)
    for session,base in enumerate((10,30),1):
        w=Writer(p,session,120+session)
        # SD can record CAN long before GNSS acquisition. Set a real observation
        # close to boot and leave the first qualified PPS until the fix is ready.
        w.add('GC1',2000000,4,64,b'\0'*4,fmt='I8s')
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
    try: gap,=coverage(out,plan)
    except ValueError as er:
        print(boot_seconds,'s to first verified time, rejected',er)
        assert fixed and boot_seconds>9
        continue
    print('first verified B uptime s',boot_seconds,'reported gap s',gap['duration_us']/1e6 if gap['duration_us'] else None,'uncertainty us',gap['uncertainty_us'],'reviews',[x['review'] for x in idx],'gap review',gap['review'])
    if fixed and boot_seconds>9:assert gap['duration_us'] is None and gap['review']
    else:assert gap['duration_us']==9000000 and gap['uncertainty_us']==700 and not gap['review'] and not any(x['review'] for x in idx)
