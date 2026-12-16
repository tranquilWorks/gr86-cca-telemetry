"""Disposable E9.6 cross-boot lower bound experiment. Pass rev2/qualification/E9 as the sole argument."""
from pathlib import Path
import os,sys,tempfile,subprocess,shutil
base=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    t=Path(d)/'E9'
    shutil.copytree(base,t)
    source=t/'desktop/trip.py'
    text=source.read_text()
    old='(high if key==last_boot else lo)'
    assert text.count(old)==1
    # Count time from boot zero once for every new E9 boot. Keep subsequent
    # mount deltas relative to the last high-water mark on that boot.
    source.write_text(text.replace(old,'(high if key==last_boot else 0)'))
    # The original GT1 test clock starts *both* distinct boots at ~4,295 s,
    # but separates their UTC anchors by 9 s. Keep the first-boot ADC rollover
    # assertions and put subsequent boots at 2 s. No assertion is removed.
    tests=t/'desktop/test_review.py'
    initial=tests.read_text()
    assert initial.count('t=(1<<32)-2000+j*1000000')==1
    tests.write_text(initial.replace('t=(1<<32)-2000+j*1000000','t=((1<<32)-2000 if i==1 else 2000000)+j*1000000'))
    def run(script,*args):
        print('Running',script.name,flush=True)
        subprocess.run([sys.executable,script,*args],cwd=t,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(t/'desktop')),check=True)
    run(here/'late_mount.py','--fixed')
    for script in sorted((t/'desktop').glob('test_*.py')):
        run(script,t)
