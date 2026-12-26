"""Independent, disposable design trials. Never emit fabrication or station files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from contextlib import nullcontext
from itertools import product
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from overlay import HERE, E, ISSUE, MARK, PCB, restore, extract_file

VARIANTS=('oil','film','launch','bank')
SOURCES=('board','trial','array','candidate')
PORTS=('issued','unfitted','array','candidate')
GATES=('issued','gate','arrayG','host','outlets')
TAPS=('thin','fine','shift')
PITCH=('0.125','0.135','0.115','0.1')
PRIOR='bb140bcef8f30c64b0b713c52bd41eec89ac9c5779939802e54449a9c1c48e9e'
DIRECT='c92065075a192eb98ee6e96c7f24223b324fa8ebb20fd99f35a197ffd1dedffd'
FITTED='6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
CAM=os.environ.get('CAM',sys.executable)


def identity(p):
    return sha256(p.read_bytes()).hexdigest()


def compare(name,actual):
    ref=(HERE/name).read_bytes()
    if ref!=actual:
        rows=ref.splitlines()
        new=actual.splitlines()
        line=next((i for i,(a,b) in enumerate(zip(rows,new),1) if a!=b),None)
        raise ValueError((name,'first changed row',line,'sizes',len(ref),len(actual)))
    print('verified',name,len(ref),flush=True)


def run(*cmd,output=False,cwd=E):
    print('replay',*[Path(s).name for s in cmd],flush=True)
    return subprocess.run(cmd,cwd=cwd,check=True,stdout=subprocess.PIPE if output else None).stdout


def plane(tmp):
    # Repeat both native extractions without authoring any project files.
    for name,board in (('board',PRIOR),('candidate',DIRECT)):
        root=tmp/name
        root.mkdir()
        if name=='board':
            (root/MARK).touch()
            restore(root)
        else:
            shutil.copytree(E/'cad',root/'cad')
        (root/'evidence').mkdir()
        extract_file(root/'extract.py')
        run(os.environ['PY'],'-B','extract.py',cwd=root)
        f=root/'evidence/board.json'
        assert identity(f)==board, name
        (root/'sorted.json').write_bytes(f.read_bytes())


def compare_native(tmp,workers):
    plane(tmp)
    def overlay(kind):
        output=tmp/kind
        run(sys.executable,'-B',HERE/'overlay.py',kind,output)
        compare(kind+'-HOLD.json',(output/'audit.json').read_bytes())
    with ThreadPoolExecutor(max_workers=min(2,workers)) as pool:
        list(pool.map(overlay,VARIANTS))
    # Re-extract partial inductance from each actual net. Never rely on a
    # same-name or same-package match to infer the oil branch geometry.
    run(CAM,'-B',HERE/'audit.py','--graph',*((tmp/k/'sorted.json') for k in
        ('board','candidate',*VARIANTS)))


def meshjobs(tmp):
    for kind in ('oil','film'):
        for pitch in PITCH:
            folder=tmp/(kind+pitch)
            cmd=[CAM,'-B',E/'oil_study/trial_ground.py',tmp/kind/'sorted.json',
                 folder,'--h',pitch]
            yield cmd,folder/'full.csv',f'{kind}-{pitch}-HOLD.csv',True
    for kind,tag in zip(('board','launch','bank','candidate'),SOURCES,strict=True):
        modes=('nominal','fine','grid')
        for mode in (modes+('thin','wide') if kind=='launch' else modes):
            p=tmp/f'{tag}-{mode}.csv'
            yield [CAM,'-B',HERE/'return_grid.py',tmp/kind/'sorted.json',mode,p],p,p.stem+'-HOLD.csv',False
    for kind,tag in zip(('board','launch','bank','candidate','candidate'),GATES,strict=True):
        for mode in TAPS:
            p=tmp/f'{tag}-{mode}.csv'
            cmd=[CAM,'-B',HERE/'gate_field.py',tmp/kind/'sorted.json',mode,p]
            if tag=='outlets':
                cmd.append('--outlets')
            yield cmd,p,p.stem+'-HOLD.csv',False


def repeat_meshes(tmp,workers):
    def solve(item):
        cmd,path,name,crlf=item
        run(*cmd)
        raw=path.read_bytes()
        if crlf:
            assert b'\r\n' in raw
            raw=raw.replace(b'\r\n',b'\n')
        compare(name,raw)
    jobs=list(meshjobs(tmp))
    assert len(jobs)==37 and len({r[2] for r in jobs})==37
    with ThreadPoolExecutor(max_workers=min(workers,4)) as pool:
        list(pool.map(solve,jobs))
    for group in ('oil','film'):
        data=run(sys.executable,'-B',HERE/'route_review.py',*(tmp/(group+k) for k in PITCH),output=True)
        compare(group+'-return-HOLD.csv',data)


def repeat_circuits(jobs):
    for name in PORTS:
        data=run(CAM,'-B',HERE/'transition.py',name,'--workers',str(min(4,jobs)),output=True)
        compare(name+'-step-HOLD.csv',data)
    for name,tag in (('clock_cut','clock-cut'),('clock_receiver','clock-receive')):
        data=run(CAM,'-Bu',HERE/(name+'.py'),'--jobs',str(min(4,jobs)),output=True)
        compare(tag+'-HOLD.csv',data)


def static(deep,jobs):
    assert identity(E/PCB)==FITTED
    path=E/'design/controls/254.json.xz'
    assert sha256(lzma.decompress(path.read_bytes())).hexdigest()==PRIOR
    for tag in VARIANTS:
        item=json.loads((HERE/(tag+'-HOLD.json')).read_bytes())
        assert item['study']==tag and item['parent']==ISSUE
        assert item['etch']==['as_drawn','foil80','extra75']
        assert item['status']=='UNFITTED / HOLD'
        assert item['tools']==['9.0.9','10.0.6']
        assert all(item[v]==0 for v in ('drc','erc','opens','parity'))
    run(CAM,'-B',HERE/'audit.py')
    for tag in ('oil','film'):
        args=[k+'='+str(HERE/f'{tag}-{k}-HOLD.csv') for k in PITCH]
        data=run(sys.executable,'-B',HERE/'route_review.py',*args,output=True)
        compare(tag+'-return-HOLD.csv',data)
    run(CAM,'-B',HERE/'cost/study.py',*(() if deep else ('--quick',)))
    run(sys.executable,'-B',HERE/'cost/ten.py')
    run(sys.executable,'-B',HERE/'cost/reboot.py')
    run(sys.executable,'-B',HERE/'cost/practical/check.py')
    run(sys.executable,'-B',HERE/'coil/study.py')
    if deep:
        run(CAM,'-B',HERE/'coil/launch.py')
    run(sys.executable,'-B',HERE/'fit_headroom.py',*(['--simulate'] if deep else []))
    run(sys.executable,'-B',HERE/'meter_time.py',*(['--simulate'] if deep else []))
    run(CAM,'-B',HERE/'clock_review.py')
    if deep and not os.environ.get('TS3USB221A_MODEL'):
        raise ValueError('Supply the pinned SCDM218 ZIP as TS3USB221A_MODEL for a full static replay')
    run(CAM,'-B',HERE/'clock_network.py')
    run(CAM,'-B',HERE/'clock_logic.py','--jobs',str(min(jobs,3)),*(['--simulate'] if deep else []))
    run(CAM,'-B',HERE/'clock_fast.py','--jobs',str(min(jobs,3)),*(['--simulate'] if deep else []))
    if deep and not os.environ.get('TY_MLCC_MODELS'):
        raise ValueError('Supply the 133 + 63 + 63 pinned public models described in BIAS.md and TEN.md')
    run(CAM,'-B',HERE/'bias.py',*(['--simulate'] if deep else []))
    run(CAM,'-B',HERE/'ten.py',*(['--simulate'] if deep else []))
    run(sys.executable,'-B',HERE/'ten_scope.py')
    run(CAM,'-B',HERE/'wide.py',*(['--simulate'] if deep else []))
    run(CAM if deep else sys.executable,'-B',HERE/'banks/verify.py',
        *(['--full','--jobs',str(min(jobs,2))] if deep else []))
    run(CAM,'-B',HERE/'split/verify.py','--jobs',str(min(jobs,3)),*(['--full'] if deep else []))
    run(sys.executable,'-B',HERE/'direct/verify.py',*(['--full'] if deep else []))
    run(sys.executable,'-B',HERE/'hybrid.py')
    run(CAM,'-B',HERE/'soft/check.py')
    run(sys.executable,'-B',HERE/'overlap_trial.py')
    run(CAM,'-B',HERE/'rebound/verify.py','--jobs',str(min(jobs,2)),*(['--deep'] if deep else []))
    run(CAM,'-B',HERE/'reservoir/verify.py','--jobs',str(min(jobs,2)),*(['--deep'] if deep else []))
    run(CAM,'-B',HERE/'pulse/verify.py',*(['--deep'] if deep else []))
    run(sys.executable,'-B',HERE/'edges/test.py')
    run(CAM,'-B',HERE/'clock_trace.py',*(['--simulate'] if deep else []))
    if deep:
        for study,name in (('four_meter','meter'),('route_heat','temperature')):
            compare(name+'-HOLD.csv',run(sys.executable,'-B',HERE/(study+'.py'),output=True))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true')
    parser.add_argument('--part',choices=('all','static','native','steps','sensor','mixed','recharge','socket','clamp','launch','window','reverse','rejoin','kemet','interlock','ballast','cascade'),default='all')
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--scratch',type=Path,help='Keep native replay in a new external directory')
    opt=parser.parse_args()
    if opt.scratch and (not opt.full or opt.part not in ('all','native','mixed','kemet','interlock')):
        parser.error('The scratch directory is used only during a native replay.')
    if not __debug__ or not 1<=opt.jobs<=8 or (not opt.full and opt.part!='all'):
        parser.error('Enable assertions, use 1–8 workers and select individual parts only in full mode.')
    os.environ.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
                      LC_ALL='C',TZ='UTC',PYTHONHASHSEED='0')
    assert identity(E/PCB)==FITTED
    if opt.part in ('all','sensor'):
        if opt.full and not os.environ.get('TI_63070_MODEL'):
            raise ValueError('Supply the pinned SLVMBP8A ZIP as TI_63070_MODEL for a full sensor replay')
        run(CAM,'-B',HERE/'sensor/verify.py','--jobs',str(min(opt.jobs,4)),
            *(['--full'] if opt.full else []))
    if opt.part in ('all','static'):
        static(opt.full,opt.jobs)
    if opt.part in ('all','recharge'):
        for trial in ('rearm','feed'):
            run(CAM,'-B',HERE/trial/'verify.py',
                *(['--deep','--jobs',str(min(2,opt.jobs))] if opt.full else []))
    if opt.part in ('all','launch'):
        run(CAM,'-B',HERE/'paired-rearm/verify.py',
            *(['--deep','--jobs',str(min(2,opt.jobs))] if opt.full else []))
    if opt.part in ('all','reverse'):
        run(CAM,'-B',HERE/'reverse/verify.py',
            *(['--deep','--jobs',str(min(2,opt.jobs))] if opt.full else []))
    if opt.part in ('all','rejoin'):
        run(CAM,'-B',HERE/'rejoin/verify.py',
            *(['--deep','--jobs',str(min(2,opt.jobs))] if opt.full else []))
    if opt.part in ('all','kemet'):
        run(sys.executable,'-B',HERE/'k_supply.py',*(['--simulate'] if opt.full else []))
        for source in ('compare','extend'):
            run(sys.executable,'-B',HERE/'k-source'/(source+'.py'))
        layouts={'k':'kemet','b':'balanced','c':'spread','d':'aged'}
        with TemporaryDirectory() as tmp:
            work=opt.scratch if opt.part=='kemet' and opt.scratch else Path(tmp)/'banks'
            run(sys.executable,'-B',HERE/'k_stage.py',*(['--deep','--scratch',work] if opt.full else []))
            for key,name in layouts.items():
                run(CAM if opt.full else sys.executable,'-B',HERE/(key+'-mesh')/'verify.py',
                    *([work/name/'sorted.json','--full','--jobs',str(min(2,opt.jobs))] if opt.full else []))
        run(CAM if opt.full else sys.executable,'-B',HERE/'d-window/verify.py',
            *(['--full','--jobs',str(min(2,opt.jobs))] if opt.full else []))
    if opt.part in ('all','interlock'):
        flags=['--full'] if opt.full else []
        if opt.part=='interlock' and opt.scratch:
            flags+=['--scratch',opt.scratch]
        run(sys.executable,'-B',HERE/'uv/verify.py',*flags)
        run(CAM,'-B',HERE/'advance/verify.py',
            *(['--deep','--jobs',str(min(4,opt.jobs))] if opt.full else []))
        run(CAM,'-B',HERE/'overlap_draw.py')
    if opt.part in ('all','ballast'):
        run(CAM,'-B',HERE/'ballast/verify.py',*(['--full'] if opt.full else []))
        run(sys.executable,'-B',HERE/'current-sink/sink_check.py')
        if opt.full:
            run(CAM,'-B',HERE/'current-sink/replay.py')
    if opt.part in ('all','cascade'):
        run(sys.executable,'-B',HERE/'cascade/review.py',*(['--full'] if opt.full else []))
        if opt.full:
            run(sys.executable,'-B',HERE/'cascade/response.py')
    if opt.part in ('all','clamp'):
        run(CAM,'-B',HERE/'clock_extension.py','--jobs',str(min(4,opt.jobs)),
            *(['--simulate'] if opt.full else []))
    if opt.part in ('all','window'):
        run(CAM if opt.full else sys.executable,'-B',HERE/'ten-mesh/window.py',
            *(['--full','--jobs',str(min(3,opt.jobs))] if opt.full else []))
    if opt.part in ('all','socket'):
        run(CAM if opt.full else sys.executable,'-B',HERE/'ten-mesh/transfer.py',
            *(['--full','--jobs',str(min(2,opt.jobs))] if opt.full else []))
    if opt.part in ('all','mixed'):
        if not opt.full:
            for script in ('verify','bleed'):
                run(sys.executable,'-B',HERE/'ten-mesh'/(script+'.py'))
        for mod in ('pair_scope','pair_run','pair_limits'):
            run(sys.executable,'-B',HERE/(mod+'.py'))
        run(sys.executable,'-B',HERE/'pair_guard.py',*(['--full'] if opt.full else []))
    if opt.full and opt.part in ('all','native','mixed'):
        if opt.scratch:
            assert not opt.scratch.resolve().is_relative_to(E)
            opt.scratch.mkdir()
        with (nullcontext(opt.scratch) if opt.scratch else TemporaryDirectory()) as td:
            work=Path(td).resolve()
            assert not work.is_relative_to(E)
            if opt.part!='native':
                run(sys.executable,'-B',HERE/'ten_stage.py',work/'mixed')
                trials=('mixed','paired','precision')
                dirs=[work/name for name in trials]
                run(sys.executable,'-B',HERE/'pair_stage.py',*dirs)
                def extract_paths(name):
                    run(CAM,'-B',HERE/'pair_paths.py',name,work/name)
                with ThreadPoolExecutor(max_workers=min(opt.jobs,3)) as pool:
                    list(pool.map(extract_paths,trials))
                run(CAM,'-B',HERE/'pair_run.py',*dirs)
                for script in ('verify','bleed'):
                    run(CAM,'-B',HERE/'ten-mesh'/(script+'.py'),work/'mixed/sorted.json',
                        '--full','--jobs',str(min(2,opt.jobs)))
            if opt.part!='mixed':
                compare_native(work,opt.jobs)
                repeat_meshes(work,opt.jobs)
    if opt.full and opt.part in ('all','steps'):
        repeat_circuits(opt.jobs)
    assert identity(E/PCB)==FITTED
    print('Isolated studies match including rejected cases. Both lots HOLD.')


if __name__=='__main__':
    main()
