"""Resume the optional deep replay after host interruption.

Each checkpoint comes from an actual successful child. Compare regenerated
tables to the candidate before storing, then compare cached bytes to both
the receipt and the issued files before reuse. This is a local scratch
cache, not externally authenticated evidence. Use a new empty directory
for an independent verification pass.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


T = Path(__file__).resolve().parent
E = T.parent
R = E.parents[2]
B = E / 'buck'
HEAT = ('supply grid sinks chassis lid extension transfer').split()
PWM = {
    'board': 'native seam c123 supervisor routes mesh',
    'terms': 'terminals returns',
    'network': 'budgets network',
    'revised': 'bias',
    'tps': 'tps',
    'mix': 'mix',
    'socket': 'launch storage',
    'recovery': 'recovery',
    'shape': 'shape',
    'ft': 'ft',
    'wear': 'wear',
    'cards': 'cards',
    'fold': 'fold',
    'rearm': 'rearm',
    'refill': 'refill',
    'rebound': 'rebound',
    'resistance': 'resistance',
    'stroke': 'stroke',
    'reverse': 'reverse',
    'wide-tps': 'wide-tps',
    'wide-mix': 'wide-mix',
    'wide-socket': 'wide-launch wide-storage',
    'wide-recovery': 'wide-recovery',
    'wide-shape': 'wide-shape',
}
WATCH = {
    'life': 'age leak direct',
    'sensorac': 'oil-foil oil-cap oil-zero oil-frequency oil-steps oil-compare',
    'relay': 'supervised partial timing retire runmr runinput runoutput enablecpu highgate charger gpsoff',
    'shunt': 'shunt',
    'oil': 'stroke bleed warm',
    'zener': 'zener',
    'ingress': 'ingress ingress-edges coupled',
    'watch': 'levels ripple',
    'threshold': 'thresholds stationary',
    'kink': 'kink',
    'edgecheck': 'inlet low controls bandwidth resolution',
    'surge': 'surge',
    'vin': 'vin-route',
    'trip': 'trip',
    'slow': 'slow time collapse',
    'monitor': 'monitor',
    'pickup': 'pickup',
    'risefloor': 'risefloor',
    'trim': 'trim',
    'pilot': 'clamp-pilot',
    'damping': 'clamp-damping',
    'restore': 'restart',
    'fresh': 'fresh',
    'display': 'screen',
    'limit': 'limit starve',
    'barrier': 'limiter',
    'long': 'limit-long',
    'condition': 'condition',
    'keyed': 'keyed',
    'guard': 'guard',
    'slew': 'follow',
    'protected': 'protected',
    'uvbranch': 'uvbranch',
    'bodies': 'bodies',
}
GATE = 'dense independent-EN intermediate pull slew slew-trace thresholds thresholds4 tolerance'


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    path = Path(path)
    need(path.is_file(), str(path))
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pack(record):
    return (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()


def inputs():
    roots = [
        B, T, E/'cad', E/'controls/117/cad', E/'checks/native.xml', E/'parts.json', E/'placement.json',
        E/'design/probe.py', E/'design/foil.py', E/'design/foil.cpp',
        E/'firmware-source/firmware/rev1/cca_telemetry/src/recording',
        E/'controls/117/buck/pwm-manifest-HOLD.csv',
        E/'auxiliary/pulse-HOLD.csv', E/'auxiliary/paired-HOLD.csv',
        E/'interlock/input-feedthrough-HOLD.csv',
        E.with_name('E912')/'checks/protection', E.with_name('E912')/'checks/native.xml',
        E.with_name('E912')/'tools/d101.py',
        R/'rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py',
    ]
    roots.extend(E.with_name('E9'+str(n))/'buck' for n in (17,18,19))
    files = {}
    for root in roots:
        need(root.exists(), str(root))
        for path in sorted(root.rglob('*')) if root.is_dir() else (root,):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc':
                files[str(path.relative_to(R))] = sha(path)
    tools = {}
    for key in ('python3','bash','sed','CXX','NGSPICE','CAM','PY','K9'):
        program = os.environ.get(key, dict(CXX='g++', NGSPICE='ngspice').get(key,key))
        exe = shutil.which(program)
        need(exe, 'missing '+key)
        tools[key] = [exe, sha(exe)]
    return pack(dict(format=1, inputs=files, executables=tools,
                     workers=os.environ['SD_JOBS'], time='UTC', locale='C'))


def commands():
    by_key = {'heat-'+k: {} for k in HEAT}
    by_key['derate'] = {s+'-HOLD.csv': B/'gate'/(s+'-HOLD.csv') for s in GATE.split()}
    for width in ('90','80'):
        for name, names in PWM.items():
            prefix = 'pwm80-' if width == '80' else 'pwm-'
            by_key[width+'-'+name] = {'pwm-'+k+'-HOLD.csv': B/(prefix+k+'-HOLD.csv')
                                     for k in names.split()}
    for name,names in WATCH.items():
        by_key[name] = {'watch-'+k+'-HOLD.csv': B/('watch-'+k+'-HOLD.csv') for k in names.split()}
    for k in ('enable','spice'):
        filename = 'watch-'+k+'-HOLD.csv'
        by_key['80-revised'][filename] = B/filename
    return by_key


def stages():
    keys=commands()
    # These read-only stages compare their own temporary outputs. They
    # share the parent seal and consume no scratch table from each other.
    for name in ('port_cold','port_path','sensor_options','sensor_line',
                 'rectifier80','rectifier90','enable_margin','sensor_edge',
                 'burden','gps_loop','gps_late','sensor_trim','run_filter'):
        keys['direct-'+name]={}
    return keys


def validate(folder, identity, files):
    expected = set(files) | {'stdout.log','receipt.json'}
    need(not folder.is_symlink() and {p.name for p in folder.iterdir()} == expected,
         'checkpoint contents '+str(folder))
    need(all(not p.is_symlink() and p.is_file() for p in folder.iterdir()), 'unexpected checkpoint link')
    receipt = json.loads((folder/'receipt.json').read_bytes())
    need(receipt['step'] == identity and receipt['exit'] == 0, 'phase identity '+str(folder))
    need(receipt['log'] == sha(folder/'stdout.log'), 'child output changed')
    need(receipt['tables'] == {name:sha(folder/name) for name in files},
         'regenerated checkpoint table changed')
    need(receipt['tables'] == {name:sha(path) for name,path in files.items()},
         'candidate and checkpoint differ')
    return sha(folder/'receipt.json')


def step(key, directory, *args):
    root = Path(os.environ['E920_DEEP_STAGE'])
    board = os.environ['E920_BOARD_DIGEST']
    seal = os.environ['E920_DEEP_SEAL']
    need(sha(root/'manifest.json') == seal and '--write' not in args and len(board)==64, 'invalid stage')
    files = stages()[key]
    target = None if directory == '-' else Path(directory).resolve()
    need(bool(files) == bool(target), 'phase outputs')
    need(not target or (target.is_dir() and not target.is_relative_to(R)), 'output path')
    # The same scripts are hashed in manifest.json. Normalize only the two
    # fresh scratch paths. All numeric command arguments remain bound.
    substitutions = [(os.environ['E920_EXTRACTION'], '<extraction>')]
    if target:
        substitutions.append((str(target.parents[1] if key=='derate' else target.parent),'<solver>'))
    command = list(args)
    for tmp,label in substitutions:
        command = [value.replace(tmp,label) for value in command]
    dependencies = {}
    if target:
        if key in ('restore', 'fresh', 'display', 'limit', 'barrier', 'long', 'condition',
                   'keyed', 'guard', 'slew', 'protected', 'uvbranch', 'bodies'):
            # Parallel bundle tasks are independent. A neighboring child may
            # be writing as we start, so bind only the two upstream tables.
            upstream = [target/('watch-'+k+'-HOLD.csv') for k in ('pickup','tvslead')]
        else:
            upstream = sorted(target.glob('*-HOLD.csv'))
        dependencies = {p.name:sha(p) for p in upstream}
    identity = dict(key=key, seal=seal, board=board, command=command,
                    dependencies=dependencies)
    stage = root/key
    if files:
        need(not any((target/n).exists() for n in files), 'preexisting phase output')
    if stage.exists():
        validate(stage, identity, files)
        for n in files:
            shutil.copyfile(stage/n, target/n)
        print('Rechecked checkpoint',key, flush=True)
        return
    print('Regenerating', key, time.strftime('%T'), flush=True)
    work = Path(tempfile.mkdtemp(prefix='.partial-'+key+'-', dir=root))
    log = work/'stdout.log'
    started = time.monotonic()
    with log.open('xb') as stream:
        child = dict(os.environ,SD_JOBS='1') if key.startswith('direct-') else None
        run = subprocess.run(args, stdout=stream, stderr=subprocess.STDOUT,env=child)
    if run.returncode:
        print(log.read_text(errors='replace')[-3000:], file=sys.stderr, flush=True)
        run.check_returncode()
    need(not dependencies or dependencies == {n:sha(target/n) for n in dependencies}, 'inputs changed')
    for name in files:
        # Always copy *from the solver's new output*, never the issued table.
        src = target/name
        need(not src.is_symlink() and src.stat().st_nlink == 1, 'reference output link')
        shutil.copyfile(src, work/name)
    record = dict(step=identity, exit=run.returncode, elapsed_s=round(time.monotonic()-started,3),
                  log=sha(log), tables={n:sha(work/n) for n in files})
    (work/'receipt.json').write_bytes(pack(record))
    validate(work, identity, files)
    work.rename(stage)
    print('Matched',key,record['elapsed_s'],'s', flush=True)


def drive(path):
    root = Path(path).resolve()
    need(not root.is_relative_to(R), 'use an empty scratch directory outside the repository')
    root.mkdir(exist_ok=True, parents=True)
    os.environ.update(TZ='UTC', LANG='C', LC_ALL='C', PYTHONHASHSEED='0',
                      PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    os.environ.pop('PYTHONOPTIMIZE',None)
    os.environ.setdefault('SD_JOBS','2')
    need(os.environ['SD_JOBS'] in ('1','2','3','4','5','6','7','8'), 'worker count')
    manifest = root/'manifest.json'
    with (root/'.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        blob = inputs()
        if not manifest.exists():
            need(set(root.iterdir()) == {root/'.lock'}, 'scratch path must be empty')
            manifest.write_bytes(blob)
        need(manifest.read_bytes() == blob, 'source, candidate or tools changed. Use fresh scratch.')
        seal = sha(manifest)
        status = root/'complete.json'
        status.unlink(missing_ok=True)
        subprocess.run(['bash', T/'replay.sh', '--deep'], check=True,
                       env=dict(os.environ, E920_DEEP_STAGE=str(root), E920_DEEP_SEAL=seal))
        need(manifest.read_bytes() == blob == inputs(), 'input drift')
        complete = {}
        boards = set()
        for key,files in stages().items():
            folder = root/key
            record = json.loads((folder/'receipt.json').read_bytes())
            need(record['step']['seal']==seal and record['step']['key']==key,'phase drift')
            boards.add(record['step']['board'])
            complete[key] = validate(folder,record['step'],files)
        need(len(boards)==1, 'geometry drift')
        status.write_bytes(pack(dict(inputs=seal, board=boards.pop(), phases=complete)))
        print('Deep replay matched',len(complete),'phases',sha(status),'HOLD')


if __name__=='__main__':
    if sys.argv[1:2] == ['--step']:
        step(*sys.argv[2:])
    elif len(sys.argv) == 2:
        drive(sys.argv[1])
    else:
        raise SystemExit('Usage: python3 -B thermal/staged.py EMPTY_OR_SAME_SCRATCH')
