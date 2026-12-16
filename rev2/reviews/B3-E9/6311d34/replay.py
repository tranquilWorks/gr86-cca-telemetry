"""Run only against the trusted E9.6 checkout. Local host diagnostics. No board access."""
import hashlib,os,shutil,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
if not __debug__ or len(sys.argv)!=2:
    raise SystemExit('Use python3 replay.py /path/to/gr86-cca-telemetry at 6311d34 with assertions enabled')
source=Path(sys.argv[1]).resolve()
rel=Path('rev2/qualification/E9')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(source/rel/'SHA256SUMS')=='20d06198ee7764cb79a94f0f1a40f0accc41f124b3269cd1b1b25dc3c8fe043b'
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    e=base/rel
    shutil.copytree(source/rel,e,ignore=shutil.ignore_patterns('__pycache__'))
    entries=(e/'SHA256SUMS').read_text().splitlines()
    assert len(entries)==1079
    def verify():
        for row in entries:
            sha,p=row.split(maxsplit=1)
            assert digest(e/p)==sha,p
    verify()
    print('All 1,079 E9.6 entries match at start.')
    for p in ('rev2/qualification/procurement.py','rev2/ASC-R2C/production/factory-catalog.json','rev2/ASC-R2C/production/cost-25x2.csv'):
        (base/p).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source/p,base/p)
    def execute(script,*args):
        print('\nRunning',script.name,flush=True)
        subprocess.run([sys.executable,script,*args],cwd=e,env=dict(os.environ,PYTHONPATH=str(e/'desktop'),PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1'),check=True)
    for name,sha in [('boot_overlap.py','ff1e8c6eaac285f56493415f5958bbb25c74fd8fc70ce720ba0fb399883298dd'),
                     ('withdrawal_gap.py','553e8fc01bfe46995aae5a3d76bdf86c361885598c33dd6387a22468b1975587')]:
        p=source/'rev2/reviews/B3-E9/82e1431'/name
        assert digest(p)==sha
        execute(p,'--fixed')
    execute(here/'late_mount.py')
    execute(here/'trial_time.py',e)
    execute(here/'lcd_stall.py',e)
    execute(here/'lcd_rejoin.py',e)
    execute(here/'filtered.py',base)
    execute(here/'power_trace.py',e)
    execute(here/'qa_probe.py',base)
    execute(here/'qa_probe2.py',base)
    execute(here/'date_check.py')
    execute(here/'fixture_registration.py',e/'checks/82e/targets.csv')
    verify()
    print('\nAll 1,079 entries still match. Completed the E9.6 observations including expected negative results.')
