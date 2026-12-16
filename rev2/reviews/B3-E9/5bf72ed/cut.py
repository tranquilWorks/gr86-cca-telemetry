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
        if cuts['failed']==1:
           m=json.loads((out/idx[0]['folder']/'manifest.json').read_text())
           print(i,'bytes',data[i-32:i-29],str(e),m.get('fix_conflicts'),m['last_verified'],m['gaps'],m['segments'][0]['tail_bytes'])
    else:cuts['success']+=1
 print(cuts)
