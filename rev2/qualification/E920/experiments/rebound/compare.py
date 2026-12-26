"""Compose a deterministic readback from fresh, non-overlapping solver runs."""
import csv
import lzma
import os
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby

from matrix import PANELS
from simulate import write,prepare,simulate,seed,HERE
from retention import check
import retention,assess,debits,caps,responses


def all_cases():
    names=set()
    for n,panel in enumerate(PANELS,1):
        for s in panel():
            check(s.name not in names,'duplicate sweep')
            names.add(s.name)
            yield n,panel.__name__,s


def reconstruct(item):
    s,base=item
    root=base/str(os.getpid())
    simulate(s,root)
    return root


def read(path):
    with path.open() as f:return list(csv.DictReader(f))


def layout():
    # The variant carrying C162 current instrumentation emits three
    # extra fields. Other runs keep those columns explicitly empty.
    return ['peak162_A','rms162_A','t162_us']


def collect(dest,chunks):
    terms=[]
    names=[]
    prompts=[]
    with lzma.open(dest/'events-HOLD.csv.xz','wt',newline='',preset=1) as archive:
        table=None
        for (_,panel,s),source in zip(all_cases(),chunks,strict=True):
            base=source/s.name
            rows=read(base/'out.csv')
            if not s.rms:
                for row in rows: row.update(dict.fromkeys(layout(),''))
            if table is None:
                table=csv.DictWriter(archive,fieldnames=list(rows[0]),lineterminator='\n')
                table.writeheader()
            table.writerows(rows)
            result,roll=assess.aggregate(panel,s,rows)
            names.append(result)
            terms+=roll
            # Receipts include the instrumented C++ and every raw test input.
            path=prepare(s,source,False)/'test.cpp'
            prompts.append(dict(sweep=s.name,**seed(path.parent,base/'0')))
    write(dest/'witness-HOLD.csv',prompts)
    write(dest/'corners-HOLD.csv',names)
    write(dest/'slices-HOLD.csv',terms)
    write(dest/'resistive-HOLD.csv',list(debits.resistors(names)))
    write(dest/'heating-HOLD.csv',list(debits.hot(names)))


def supplements(dest):
    for k,fn in [('AC',responses.records),('reserve',retention.records),('curve',caps.curves),
                 ('profiles',caps.histories),('ceramics',caps.ceramics)]:
        write(dest/(k+'-HOLD.csv'),list(fn()))


def replay(dest,jobs):
    tmp=dest/'sim'
    tmp.mkdir()
    inputs=[(s,tmp) for _,_,s in all_cases()]
    if jobs==1:collect(dest,map(reconstruct,inputs))
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            collect(dest,pool.map(reconstruct,inputs))
    supplements(dest)


def readback():
    with lzma.open(HERE/'events-HOLD.csv.xz','rt',newline='') as f:
        banks=groupby(csv.DictReader(f),key=lambda row:row['name'])
        for (_,panel,s),(key,rows) in zip(all_cases(),banks,strict=True):
            check(s.name==key,'event order')
            yield assess.aggregate(panel,s,rows)
