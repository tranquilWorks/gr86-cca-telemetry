"""Probe actual pulse model at narrowed R415 endpoints without changing installed checks."""
import csv, lzma, os, sys
from dataclasses import replace
from pathlib import Path
from itertools import groupby
from operator import itemgetter
from concurrent.futures import ProcessPoolExecutor

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[key] = '1'
sys.path.insert(0, str(HERE.parent/'rearm'))
from study import precision, ranked, read, require, write, sim

TRACE='events-HOLD.csv.xz'
TABLES=['borders-HOLD.csv','witness-HOLD.csv']
def plan():
    precision.active(True)
    base = {s.name:s for s in precision.selections()}
    for tag in ['life','critical','aged']:
        # Reproduce warm overlaid mask 5. Add full 200 mOhm pressure
        # also at X=6.65 instead of extrapolating the old X=10.35 case.
        x = base['feed_'+('life' if tag=='aged' else tag)+'_300']
        for n in [309,316,317,318,320,355,362]:
            yield replace(x, name=f'edge_{tag}_{n}', R415=n*.01,
                          esrY=.200 if tag=='aged' else x.esrY)

def worker(args):
    root,j,workers=args
    for i,s in enumerate(plan()):
        if i%workers==j:sim.simulate(s,root/str(j))

def run(root,workers):
    args=[(root,i,workers) for i in range(workers)]
    if workers==1:
        worker(args[0])
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            list(pool.map(worker,args))

def collect(out,root=None,workers=1):
    samples=[]
    scores=[]
    seeds=[]
    if root is None:
        with lzma.open(HERE/TRACE,'rt') as f:
            samples=[(n,list(rows)) for n,rows in groupby(csv.DictReader(f),itemgetter('name'))]
    else:
        for i,s in enumerate(plan()):
            samples.append((s.name,read(root/str(i%workers)/s.name/'out.csv')))
        with lzma.open(out/TRACE,'wt',newline='',preset=1)as f:
            w=csv.DictWriter(f,fieldnames=list(samples[0][1][0]),lineterminator='\n')
            w.writeheader()
            for _,rows in samples:w.writerows(rows)
    for i,(s,(name,raw)) in enumerate(zip(plan(),samples,strict=True)):
        require(s.name==name and len(raw)==336,'trajectory membership')
        _,slices=ranked('precision',s,raw)
        scores.extend(slices)
        if root is None:
            prefix,deck,_=sim.build(s,out/'readback',False)
        else:
            base=root/str(i%workers)
            prefix=base/f'{s.width}-{s.foil}-{s.timing}-{s.amplitude}-rms'
            deck=base/s.name/'0'
        seeds.append(dict(name=s.name,**sim.seed(prefix,deck)))
    write(out/TABLES[0],scores)
    write(out/TABLES[1],seeds)
    return scores
