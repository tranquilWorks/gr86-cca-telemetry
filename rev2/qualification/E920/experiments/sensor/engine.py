"""Isolated, no-profile ngspice-39 transient job with strict completion checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys
import tempfile

from drive import E,validate,prepare
from sweep import cases as catalogue
from snapshot import data
from measure import STOPPED,rejected


def solve(item,folder,archive):
    key,p=item
    if not key.isalnum():
        raise ValueError(key)
    trace=folder/key
    ng=prepare(trace,p,archive)
    env=dict(os.environ,HOME=str(trace),SPICE_SCRIPTS=str(trace),
             LC_ALL='C',LANG='C',TZ='UTC',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    # A return code of zero does not certify a complete trajectory.
    with (trace/'g.log').open('wb') as stream:
        subprocess.run([ng,'-n','-b','input.cir'],cwd=trace,env=env,stdout=stream,
                       stderr=subprocess.STDOUT,timeout=max(900,p.end*4.,p.lead*.065),check=True)
    if key in STOPPED:
        return 'retained aborted control, rows '+str(len(rejected(trace,p)))
    return 'finished transient, rows '+str(len(data(trace,p)))


def run(base,jobs,archive,cases):
    assert __debug__ and 1<=jobs<=6 and not base.resolve().is_relative_to(E)
    validate()
    if not archive.exists():
        raise FileNotFoundError('Supply a local TI SLVMBP8A ZIP. See sensor/README.md.')
    base.mkdir()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        todo={key:pool.submit(solve,(key,p),base,archive) for key,p in cases.items()}
        failed=[]
        for key,future in todo.items():
            try:
                print('checked',key,future.result(),flush=True)
            except Exception as problem:
                print('failed',key,str(problem)[:550],file=sys.stderr,flush=True)
                failed.append(key)
        if failed:
            raise ValueError(('unfinished',failed))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('archive',type=Path)
    cli.add_argument('--jobs',type=int,default=2)
    cli.add_argument('--select',nargs='+')
    args=cli.parse_args()
    d=catalogue()
    if args.select:
        d={k:d[k] for k in args.select}
    run(args.folder.resolve(),args.jobs,args.archive.resolve(),d)
