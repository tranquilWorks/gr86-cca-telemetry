from test_clock import capture,compatible
from test_replay import run
from trip import coverage
from pathlib import Path
from tempfile import TemporaryDirectory
import random,json
random.seed(16995)
counts=[0,0]
for trial in range(64):
    with TemporaryDirectory() as d:
        root=Path(d)
        sessions=[]
        ends={}
        bumps=lambda:{k:random.choice((0,0,200,-200,250,-250,270,-270,975,-975,1201,-1201)) for k in (2,4,6)}
        for i,(boot,start,stop,base,origin,off) in enumerate([(55,0,8,10,2000000,0xfffffffe),(55,11,19,10,13000000+random.randrange(-1300,1300),0xfffffffe),(56,0,8,31,1790000+random.randrange(-750,750),40)],1):
            changes=bumps() if i!=2 else {}
            a,t=capture(root,i,boot,start,stop,base,origin,changes,off)
            ends[boot]=t
            sessions.extend(a)
        expected=compatible(sessions,ends)
        dest=root/'out'
        idx=run(root.glob('*.GR1'),dest,100)
        plan=json.loads((dest/'trip-template.json').read_text())
        plan.update(unit='0000000000000005',trip='trial')
        for s in plan['sessions']:
            s.update(trip='trial')
        try:coverage(dest,plan)
        except ValueError as e:accepted=False
        else:accepted=True
        assert expected==accepted,(trial,expected,accepted)
        counts[accepted]+=1
print('64 randomized chained split-family, two boot tests pass. rejected/accepted',counts)
