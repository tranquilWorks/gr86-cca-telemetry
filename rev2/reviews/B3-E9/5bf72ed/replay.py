"""E9.4 review. Run only on a trusted 5bf72ed checkout. No hardware I/O."""
import subprocess,sys,os,tempfile,shutil,hashlib
from pathlib import Path
if not __debug__:raise SystemExit('Enable Python assertions')
here=Path(__file__).resolve().parent
repo=Path(sys.argv[1]).resolve()
rel='rev2/qualification/E9'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if digest(repo/rel/'SHA256SUMS')!='413954eb8e5ae71da9300bfa72639ec12aeed0824cc03fa9ae20b8e2e0bd92ac':
    raise SystemExit('Use the original E9.4 checkout at 5bf72ed')
def run(script,*args):
    print('Running',Path(script).name,*[str(a) for a in args if str(a).isdigit()],flush=True)
    p=subprocess.run([sys.executable,script,*args],cwd=e,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(e/'desktop')),text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if p.returncode:print(p.stdout,flush=True);p.check_returncode()
    return p.stdout
def append_case(script,marker,case):
    head,sep,_=(e/script).read_text().partition(marker)
    assert sep,script
    p=(e/script).with_name('add_test.py')
    p.write_text(head+(here/case).read_text())
    return run(p)
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    e=base/rel
    shutil.copytree(repo/rel,e,ignore=shutil.ignore_patterns('__pycache__'))
    for line in (e/'SHA256SUMS').read_text().splitlines():
        h,p=line.split(maxsplit=1)
        assert digest(e/p)==h,p
    for f in ('rev2/qualification/procurement.py','rev2/ASC-R2C/production/factory-catalog.json','rev2/ASC-R2C/production/cost-25x2.csv'):
        (base/f).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(repo/f,base/f)
    for test in ('order.py','cut.py','retract.py'):
        print(run(here/test))
    print(append_case('station/corners.py','    results=list(exercise())','paired.inc'))
    print(append_case('bench/procurement/test_lots.py','    for change in [dict(signed_source','schedule.inc'))
    print(append_case('bench/first-article/test.py','    def bad_file(k,transform,why):','wire.inc'))
    print(run(here/'qa94.py',repo))
    for flags in ([],['--sweep'],['--trial'],['--trial','--sweep']):
        print(run(here/'display_replay.py',e,*flags))
    print('Host review completed. Temporary changes are for simulation only.')
