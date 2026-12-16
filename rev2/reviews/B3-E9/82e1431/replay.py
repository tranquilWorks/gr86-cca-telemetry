"""Reproduce E9.5 host diagnostics using a trusted checkout. No hardware access."""
from pathlib import Path
import hashlib,os,sys,subprocess,shutil,tempfile
here=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve()
rel=Path('rev2/qualification/E9')
if not __debug__:raise SystemExit('Do not disable Python assertions')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if digest(src/rel/'SHA256SUMS')!='85a7618087a943cf4a134afa94dc78dac3973279d33655e16a569293759f8daa':
    raise SystemExit('Run with a trusted unchanged E9.5 checkout at 82e1431')
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    e=base/rel
    shutil.copytree(src/rel,e,ignore=shutil.ignore_patterns('__pycache__'))
    files=(e/'SHA256SUMS').read_text().splitlines()
    assert len(files)==1029
    for line in files:
        sha,p=line.split(maxsplit=1)
        assert digest(e/p)==sha,p
    print('All 1,029 E9.5 manifest entries match.')
    for p in ('rev2/qualification/procurement.py','rev2/ASC-R2C/production/factory-catalog.json','rev2/ASC-R2C/production/cost-25x2.csv'):
        (base/p).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src/p,base/p)
    def execute(name,*args):
        print('\nRunning',name,flush=True)
        subprocess.run([sys.executable,here/name,*args],cwd=e,env=dict(os.environ,PYTHONPATH=str(e/'desktop'),PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1'),check=True)
    execute('fixture95.py',e)
    execute('power.py',e)
    execute('boot_overlap.py')
    execute('withdrawal_gap.py')
    execute('rpm.py',e)
    execute('rpm.py',e,'--trial')
    execute('gps_trial.py',e)
    execute('review_station.py',base)
    execute('qa_replay.py',base)
    execute('validate.py')
    execute('lot_edges.py')
    execute('test_jitter.py',e)
    print('\nCompleted pinned E9.5 observations. A completed replay includes the negative results.')
