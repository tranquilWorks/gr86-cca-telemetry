"""Run the synthetic A01 retest with no new measurements on a temporary copy."""
from pathlib import Path
import sys, shutil, subprocess, tempfile, json
source=Path(sys.argv[1]).resolve()
assert source.name=='E9' and source.parent.name=='qualification'
with tempfile.TemporaryDirectory() as d:
    root=Path(d)/'rev2'
    e=root/'qualification/E9'
    shutil.copytree(source,e)
    shutil.copyfile(source.parent/'procurement.py',e.parent/'procurement.py')
    shutil.copytree(source.parents[1]/'ASC-R2C',root/'ASC-R2C')
    p=e/'bench/first-article/test.py'
    prefix,needle,_=p.read_text().partition("    # Preserve failed traces. A genuine retest has a new acquisition.")
    assert needle, "Expected E9.8 test fixture"
    p.write_text(prefix+"""
    failed=next(r for r in records if r['test_id']=='A01')
    print('A01 prior evidence',failed['evidence'])
    failed['evidence']='scope_power reset_and_bulk'
    bind('old',digest(prior/'run.json'))
    files=[k for k in run['artifacts'] if k!='record.csv']
    assert all(digest(folder/k)==digest(prior/k) for k in files)
    print('A01 retest',failed['evidence'],'unchanged files',len(files))
    (folder/'run.json').write_text(json.dumps(run))
    completed=subprocess.run([sys.executable,str(Path(__file__).with_name('inspect_run.py')),str(folder)],capture_output=True,text=True)
    observed=json.loads(completed.stdout)
    assert not observed['automatic_release']
    print('A01 expected REJECT, observed',observed['status'],observed.get('reason',''))
    assert completed.returncode==0 and observed['status']=='MANUAL REVIEW REQUIRED', 'E9.8 result changed'
""")
    subprocess.run([sys.executable,str(p)],cwd=e,check=True)
