"""Compile and partition independent switching cases without changing their order."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
import sys
from inlet import HERE,require


def run(dest,folder):
    folder.mkdir(parents=True,exist_ok=True)
    exe=folder/'switched'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                    str(HERE/'switched.cpp'),'-o',str(exe)],check=True)
    lines=(HERE/'stimuli.csv').read_text().splitlines()
    names=[r.split(',')[0] for r in lines[1:]]
    require(len(names)==len(set(names)),'duplicate switching cases')
    order={n:i for i,n in enumerate(names)}
    jobs=min(len(names),max(1,int(os.environ.get('BUCK_JOBS','6'))))

    # Equalize estimated total time. Fine-grid restart trials cost much
    # more than a steady 14 V trial. Preserve original order at publication.
    def cost(line):
        r=line.split(',')
        return (1+float(r[17])*1.5)*(1+int(float(r[2])>0))/float(r[20])
    loads=[0.]*jobs
    partition=[[] for _ in loads]
    for line in sorted(lines[1:],key=cost,reverse=True):
        worker=loads.index(min(loads))
        partition[worker].append(line)
        loads[worker]+=cost(line)

    def chunk(i):
        p=folder/f'batch{i}'
        p.mkdir(exist_ok=True)
        f=p/'cases.csv'
        f.write_text('\n'.join([lines[0],*partition[i]])+'\n')
        with (p/'switched.log').open('w') as log:
            subprocess.run([exe,f,p],check=True,stderr=log,timeout=1500)
        return p

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        paths=list(pool.map(chunk,range(jobs)))
    for table in ['runs','phases','edges','transitions']:
        f=table+'-HOLD.csv'
        content=[(p/f).read_text().splitlines() for p in paths]
        require(len(set(rows[0] for rows in content))==1,'inconsistent headers')
        rows=sorted((line for batch in content for line in batch[1:]),key=lambda r:order[r.split(',')[0]])
        (dest/f).write_text('\n'.join([content[0][0],*rows])+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
