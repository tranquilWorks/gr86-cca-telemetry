"""A06 alternate screen scheduling study. E9 root argument."""
from pathlib import Path
import sys,tempfile,subprocess
base=Path(sys.argv[1]).resolve()
s=(base/'display/rate.py').read_text().split('    import sys,csv,bisect')[0]
s=s.replace('int low=100,','int cycle=atoi(std::getenv("CYCLE")); int growth=atoi(std::getenv("GROWTH")); int low=100,')
s=s.replace('for(unsigned render=1000000+phase;render<61000000;render+=40000){','''for(unsigned nominal=1000000+phase;nominal<61000000;nominal+=40000){
     unsigned render=nominal + ((nominal/40000)%cycle==0?growth:0);
     if(render>=61000000) break;
''')
exec(s)
import os
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    run(base,tmp)
    for growth in (0,500,1000,2000):
        for cycle in (5,2):
            grid=[]
            for tick in [3850,4710,4720,4740,4760,4770,4850,4920,4930,4940,4950,4960,4970,4980,4990,5000,5010,5020,5030,5040,5050]:
                out=subprocess.check_output([tmp/'rate',str(tick),'0','32'],env=dict(os.environ,CYCLE=str(cycle),GROWTH=str(growth)),text=True)
                stats,=[list(map(int,row.split()[1:])) for row in out.splitlines() if row.startswith('TEST ')]
                grid.append(stats)
            print('growth us',growth,'every',cycle,'fails',sum(x[3]<20 for x in grid),'of',len(grid),'worst',min(grid,key=lambda x:x[3]),flush=True)
