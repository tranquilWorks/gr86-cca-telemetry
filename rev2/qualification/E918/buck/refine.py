"""Conditional turn-off refinement for case 16 without changing the old tables."""
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import runpy
import subprocess
import sys
from inlet import HERE,build,require,write


def solve(job):
    folder,version,old,dt,kind=job
    folder.mkdir(exist_ok=True,parents=True)
    cmd=os.environ.get('NGSPICE','ngspice') if version=='39' else str(HERE/'shared.py')
    check=subprocess.check_output([cmd,'--version'],text=True)
    require('ngspice-'+version+' ' in check,check)
    builder=runpy.run_path(str(HERE.parents[1]/'E917/buck/inlet.py'))['build'] if old else build
    deck=builder((12.6,'cold',6.3,.35,1,dt))
    # Keep full integration, saving only the region containing key release.
    a=f'.tran {dt}u 69m 0 {dt}u'
    require(a in deck,'tran')
    deck=deck.replace(a,f'.tran {dt}u 69m 63.95m {dt}u')
    f=folder/'input16.cir'
    f.write_text(deck)
    path=folder/'front.txt'
    path.unlink(missing_ok=True)
    r=subprocess.run([cmd,'-n','-b',f.name],cwd=folder,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=480)
    require(r.returncode==0 and 'aborted' not in r.stdout and path.exists(),r.stdout[-300:])
    prev=sw=at=None
    count=0
    with path.open() as stream:
        next(stream)
        for row in stream:
            v=list(map(float,row.split()))
            if prev:
                if prev[7]>.5>=v[7]:
                    sw=v; count+=1
                if prev[6]>1.1>=v[6]:
                    a=(1.1-prev[6])/(v[6]-prev[6])
                    at=[x+a*(y-x) for x,y in zip(prev,v)]
            prev=v
    require(count==1 and sw and at and prev[0]>.068999,'key release')
    return dict(revision=kind,solver=version,maxstep_us=dt,off_count=count,off_sample_us=sw[0]*1e6,
                off_sample_V=sw[2],EN_sample=sw[6],interp_us=at[0]*1e6,interp_V=at[2],
                VDD=at[3],SENSE=at[5],EN_cross=at[6],sample_minus_cross_ns=1e9*(sw[0]-at[0]))


def run(folder,dest,version):
    jobs=[]
    for old,kind in [(True,'E917'),(False,'E918')]:
        for dt in (.015625,.0078125):
            jobs.append((folder/f'{version}_{kind}_{dt}',version,old,dt,kind))
    with ThreadPoolExecutor(max_workers=2) as pool:
        data=list(pool.map(solve,jobs))
    write(dest/f"refine{version.split('.')[0]}-HOLD.csv",data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
