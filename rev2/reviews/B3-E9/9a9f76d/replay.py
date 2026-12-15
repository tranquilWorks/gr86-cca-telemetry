"""Host-only reproductions for E9.3 at 9a9f76d. Run with a trusted Git checkout."""
import hashlib,os,subprocess,sys,shutil,tempfile
from pathlib import Path
if not __debug__: raise SystemExit("Run with Python assertions on")
here=Path(__file__).resolve().parent
repo=Path(sys.argv[1]).resolve()
source=repo/'rev2/qualification/E9'
manifest=source/'SHA256SUMS'
if hashlib.sha256(manifest.read_bytes()).hexdigest()!='56792f7116be109f8ae7cbbd6e444c116c8191205ee222d6b9980fcbe4de148a':
    raise SystemExit('Use an unmodified E9 directory from 9a9f76d')
def include(file,marker,add):
    before,sep,after=file.read_text().partition(marker)
    assert sep,marker
    return before+add
def run(*args):
    print("Running", *["python" if a == sys.executable else Path(a).name for a in args[:2]], flush=True)
    subprocess.run(args,check=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
with tempfile.TemporaryDirectory() as tmp:
    e=Path(tmp)/'rev2/qualification/E9'
    shutil.copytree(source,e,ignore=shutil.ignore_patterns('__pycache__'))
    for path in ['rev2/qualification/procurement.py','rev2/ASC-R2C/production/factory-catalog.json','rev2/ASC-R2C/production/cost-25x2.csv']:
        (Path(tmp)/path).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(repo/path,Path(tmp)/path)
    os.chdir(e)
    for row in Path('SHA256SUMS').read_text().splitlines():
        sha,name=row.split(maxsplit=1)
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha: raise SystemExit('Modified '+name)
    run(sys.executable,here/'screens.py')
    run(sys.executable,here/'stops.py')
    run(sys.executable,here/'void.py')
    sw=Path('firmware-source/firmware/rev1')
    tests=sw/'tests'
    src=sw/'cca_telemetry/src'
    proto=src/'protocol'
    flags=['c++','-std=c++17','-DTEST_DASH','-Idisplay/dash','-I'+str(tests),'-I'+str(src),'-I'+str(proto)]
    lap=Path('phase.cpp')
    lap.write_text('#include <cstdio>\n'+include(tests/'test_monitor.cpp','// paused updates','\n'+(here/'lap.inc').read_text()))
    print('Released monitor',flush=True)
    run(*flags,lap,src/'monitor.cpp',proto/'frame.cpp','-o','phase')
    run('./phase')
    trial=Path('trial.cpp')
    orig=(src/'monitor.cpp').read_text()
    find='if (!valid || fields_[field] != value) valid_ &= ~5u;'
    assert orig.count(find)==1
    trial.write_text(orig.replace(find,'if (!valid || (field == 0 && fields_[field] != value)) valid_ &= ~5u;'))
    print('Temporary hold-last-coherent-pair trial',flush=True)
    run(*flags,lap,trial,proto/'frame.cpp','-o','phase2')
    run('./phase2')
    run(*flags,tests/'test_monitor.cpp',trial,proto/'frame.cpp','-o','stock')
    run('./stock')
    run(*flags,here/'age.cpp',proto/'endpoint.cpp',proto/'live.cpp',proto/'frame.cpp','-o','age')
    run('./age')
    station=Path('station')
    offset=station/'offset.py'
    offset.write_text(include(station/'corners.py','    results=list(exercise())',(here/'offset.inc').read_text()))
    run(sys.executable,offset)
    qa=Path('bench/first-article')
    checks=qa/'review_probe.py'
    checks.write_text(include(qa/'test.py','    for k,old,new,why in ',(here/'inspect.inc').read_text()))
    run(sys.executable,checks)
    print("Baseline reproductions completed. Inspect the printed outcomes. No hardware tested.")
