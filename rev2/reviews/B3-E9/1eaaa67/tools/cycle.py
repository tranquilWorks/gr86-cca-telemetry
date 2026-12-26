"""Baseline replays and independent E9.21 acceptance. Run from repository root."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess as sp
import sys
import uuid

KIT = Path(__file__).resolve().parents[1]
ROOT = Path.cwd()
OLD = ROOT/'rev2/qualification/E920'
NEW = OLD.with_name('E921')
PY = [sys.executable, '-B']
BASE = '1eaaa67cd644b84a7d65050fec17459eff42790c'
FEATURE = 'ea14c508dd44d042ea2622d2eb12616e29f0beec'
GATES = {
    'requirements': 'Resolve limits and the functional contract on all 23 sheets',
    'market': 'Refresh exact JLC order, public and Global paths for the fitted BOM',
    'cost': 'Compare two independent setups, pooled stock, landed costs and justified deltas',
    'sd_feed': 'Check separated releases, media storage, drop, current and startup',
    'sensor': 'Close sensor startup, calibration, hot return and simultaneous loads',
    'input': 'Check hot, cold and repeated inlet events with powered display',
    'reverse': 'Check U152 reverse and rejoin through partial bias and short losses',
    'clock': 'Check first break through clamp, both rates, busy card and isolation',
    'rails': 'Resolve loop gains, steps, storage, discharge and all restart paths',
    'navigation': 'Verify backup, charge, PPS, timing, IMU and gaps',
    'recorder': 'Run read and write EIO, PG, removal, remount, group and loss regressions',
    'display': 'Age status locally and test all display routes and bench sender',
    'interfaces': 'Exercise H2 pins, CAN silence, expansion, analog, USB and flex',
    'inspection': 'Reject the A03, A08 and I05 counterexamples through production entry points',
    'layout': 'Demonstrate extraction, SI, mechanical, thermal, antenna and enclosure margins',
    'factory': 'Read back CAM, stencil, stack, holes, CPL, assembly and harness',
    'build': 'Rebuild both targets twice, verify packages and separate test images',
    'system': 'Independently exercise whole-trip behavior under simultaneous faults',
    'challenge': 'Add fresh independent adverse tests against the selected design',
}
STATES = {'PASS','FAIL','BLOCKED','CONDITIONAL'}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def git(*args, cwd=ROOT):
    return sp.check_output(['git',*args],cwd=cwd,text=True).strip()


def clean():
    require(not git('status','--porcelain','--untracked-files=normal'), 'use a clean checkout')
    return git('rev-parse','HEAD')


def protect():
    changed=git('diff','--name-only',BASE,'HEAD','--','rev2/qualification/E9*',':(exclude)rev2/qualification/E921/**')
    require(not changed, 'historical qualification changed '+changed[:300])
    require(git('rev-parse','HEAD:rev2/qualification/E920')=='0f08dd988f34d1598c30dbab50de7a8d5fdcc8ec','wrong E920 tree')
    sp.run(['git','merge-base','--is-ancestor',BASE,'HEAD'],check=True)
    sp.run(['sha256sum','--quiet','-c','MANIFEST.sha256'],cwd=KIT/'replay',check=True)


def receipt(path, gate, head, base=NEW):
    doc=json.loads(path.read_text())
    require(doc['gate']==gate and doc['head']==head, 'wrong gate or revision')
    require(doc['status'] in STATES, 'unknown status')
    for k in ('finding','next'):
        require(isinstance(doc[k],str) and doc[k].strip(), 'missing '+k)
    if doc['status']=='PASS':
        for k in ('cases','adverse'):
            require(type(doc[k]) is int and doc[k]>0, 'missing passing or adverse control')
        require(isinstance(doc['challenge'],str) and doc['challenge'].strip(), 'missing independent challenge')
        require(type(doc['margin']) in (int,float) and math.isfinite(doc['margin']) and doc['margin']>=0,'invalid worst margin')
        require(isinstance(doc['unit'],str) and doc['unit'].strip(),'missing margin unit')
        records=doc['evidence']
        require(isinstance(records,dict) and records,'no evidence')
        for rel,h in records.items():
            p=(base/rel).resolve()
            require(p.is_relative_to(base.resolve()) and p.is_file() and p.stat().st_size>0, 'invalid evidence')
            require(sha256(p.read_bytes()).hexdigest()==h, 'evidence mismatch')
            require(git('ls-files','--error-unmatch','--',str(p),cwd=base),'untracked evidence')
    return doc


def invoke(args, out, label, cwd, env):
    with (out/(label+'.log')).open('xb') as f:
        sp.run(args,cwd=cwd,stdout=f,stderr=sp.STDOUT,env=env,check=True)


def capacity():
    cpus=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else (os.cpu_count() or 1)
    jobs=cpus
    try:
        quota,period=Path('/sys/fs/cgroup/cpu.max').read_text().split()
        if quota!='max':
            cpus=max(1,min(cpus,int(quota)//int(period)))
    except (OSError,ValueError):
        pass
    try:
        free=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
        group=Path('/sys/fs/cgroup')
        if (group/'memory.max').is_file() and (group/'memory.max').read_text().strip()!='max':
            free=min(free,int((group/'memory.max').read_text())-int((group/'memory.current').read_text()))
        jobs=max(1,free//(3*1024**3))
    except (OSError,ValueError,IndexError):
        jobs=1
    return cpus,min(cpus,jobs)


def run_gate(mode, gate, out, head, feature, threads=1):
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    for k in ('GR86_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        env[k]=str(threads)
    private=out/(gate+'.work')
    private.mkdir(mode=0o700)
    env.update(TMPDIR=str(private), GR86_WORK=str(private))
    for k in ['PYTHONOPTIMIZE','GR86_I05_CUSTODY','GR86_A08_RAW','GR86_RECEIPT']:
        env.pop(k,None)
    if mode=='baseline':
        probe=KIT/'replay/probes'/(gate+'.py')
        args=PY+[probe]
        if gate=='dash_integration':
            require(feature and feature.is_dir(), 'supply --feature with the original dash worktree')
            require(git('rev-parse','HEAD',cwd=feature)==FEATURE and not git('status','--porcelain',cwd=feature),'wrong or dirty feature control')
            invoke(['bash',feature/'rev2/dash-link/check.sh'],out,'feature_control',feature,env)
            args.append(feature)
        cwd=OLD if gate in ('board_check','pg_overlap','u801_spacing') else ROOT
        invoke(args,out,gate,cwd,env)
        return dict(status='REPRODUCED',finding='E920 control only',next='Test the correction on E921')
    if gate=='native':
        invoke(PY+[KIT/'tools/native.py'],out,gate,NEW,env)
        return dict(status='PASS',finding='Native electrical checks and factory position comparison',next='Retain CAM and independent review')
    script=NEW/'audit'/(gate+'.py')
    if not script.is_file():
        script=NEW/'audit.py'
    require(script.is_file() and not script.is_symlink(), 'connect candidate audit.py to '+gate)
    require(git('ls-files','--error-unmatch','--',str(script)), 'untracked check')
    file=out/(gate+'.json')
    env.update(GR86_RECEIPT=str(file),GR86_HEAD=head,GR86_GATE=gate)
    invoke(PY+[script],out,gate,NEW,env)
    return receipt(file,gate,head)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['baseline','audit'])
    ap.add_argument('--out',type=Path,required=True,help='new run directory outside checkout')
    ap.add_argument('--jobs',type=int,help='parallel isolated checks, default bounded by local CPU and RAM')
    ap.add_argument('--feature',type=Path)
    ap.add_argument('--only',nargs='+')
    ap.add_argument('--previous',type=Path,help='first full audit directory for independent repeat')
    a=ap.parse_args()
    require(__debug__ and (ROOT/'AGENTS.md').is_file() and OLD.is_dir(),'run from repo root with assertions enabled')
    out=a.out.resolve()
    require(not out.is_relative_to(ROOT.resolve()),'write results outside checkout')
    head=clean()
    protect()
    old=a.mode=='baseline'
    selected=(['read_fault_probe','dash_probe','e920_inspection','pg_overlap','u801_spacing','board_check','dash_integration']
              if old else ['native',*GATES])
    if a.only:
        require(len(a.only)==len(set(a.only)) and set(a.only)<=set(selected),'invalid subset')
        selected=a.only
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    report=dict(run=str(uuid.uuid4()),head=head,utc=datetime.now(timezone.utc).isoformat(),mode=a.mode,
                complete=False,repeat=False,release='HOLD',results={})
    results=report['results']
    cpus,available=capacity()
    require(a.jobs is None or a.jobs>=1,'--jobs must be positive')
    jobs=min(len(selected),available,a.jobs or available)
    threads=max(1,cpus//jobs)
    print(f'{jobs} parallel checks, up to {threads} CPU threads each. Logs in {out}',flush=True)
    feature=a.feature.resolve() if a.feature else None
    good='REPRODUCED' if old else 'PASS'
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks={pool.submit(run_gate,a.mode,g,out,head,feature,threads):g for g in selected}
        for task in as_completed(tasks):
            gate=tasks[task]
            try:
                entry=task.result()
            except (OSError,ValueError,KeyError,TypeError,sp.SubprocessError,OverflowError) as err:
                entry=dict(status='ERROR',finding=str(err),next=GATES.get(gate,'inspect input, toolchain and log'))
            results[gate]=entry
            if entry['status']!=good:
                print(gate,entry['status'],' '.join(entry['finding'].split())[:175],flush=True)
            temp=out/'.partial'
            temp.write_text(json.dumps(report,indent=2)+'\n')
            temp.replace(out/'checkpoint.json')
    results=report['results']={g:results[g] for g in selected}
    require(clean()==head,'checkout changed during execution')
    pending=[f"- {g} [{r['status']}] {r['finding']} → {r['next']}" for g,r in results.items() if r['status']!=good]
    (out/'NEXT.md').write_text('# Next work\n\n'+('\n'.join(pending) or 'No failures in the selected checks. Review scope and external holds.')+'\n')
    report['complete']=not pending and not a.only
    if a.previous:
        require(not old and not a.only,'repeat requires full candidate audit')
        prev=json.loads((a.previous/'summary.json').read_text())
        require(prev['run']!=report['run'] and prev['head']==head and prev['mode']=='audit'
                and prev['complete'] and set(prev['results'])==set(results)
                and all(r['status']=='PASS' for r in prev['results'].values()),'previous full check failed or wrong revision')
        report['repeat']=report['complete'] and all(
            all(prev['results'][k][item]==results[k][item] for item in ('evidence','cases','adverse','margin','unit'))
            for k in GATES)
        if report['complete'] and not report['repeat']:
            pending.append('Results differ. Resolve the discrepancy and rerun both checks.')
            (out/'NEXT.md').write_text('# Next work\n\n'+pending[-1]+'\n')
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(results),'checks.',len(pending),'pending. Full scope OK:',report['complete'],'matched repeat:',report['repeat'],'release HOLD')
    return 2 if pending else 0


if __name__=='__main__':
    sys.exit(main())
