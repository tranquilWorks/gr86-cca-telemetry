"""Check the dash branch against E9.20 using a throwaway overlay. No git or checkout writes."""
from pathlib import Path
import sys, hashlib, tempfile, shutil, subprocess, re
if not __debug__ or len(sys.argv)!=2:
    raise SystemExit('Run in the board repository root. Supply the separate feature worktree root as the argument.')
dash = Path(sys.argv[1]).resolve()/'rev2/dash-link'
base = Path.cwd()/'rev2/qualification'
old = 'ecbc5f546fc07e4311c3cf58a56960b441237e2eb67ad1599d6e7f2b8133633f'
new = 'acd3aaa2b20b5b16be9922d2a9ff48f308856ca8f74838f4f853aacf4cad9a13'
src = 'E920/firmware-source/firmware/rev1'
assert hashlib.sha256((base/src/'cca_telemetry/cca_telemetry.ino').read_bytes()).hexdigest()==new
assert old in (dash/'stage.py').read_text()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'rev2'
    work=root/'dash-link'
    shutil.copytree(dash,work)
    for rel in [src+'/cca_telemetry','E9/display/dash']:
        shutil.copytree(base/rel,root/'qualification'/rel)
    def attempt():
        result=subprocess.run(['bash','check.sh'],cwd=work,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert result.returncode!=0
        return result.stdout
    log=attempt()
    assert 'Review E9.20 source boundaries before importing cca_telemetry.ino' in log,log[-1800:]
    print('Unchanged overlay stops at the expected logger identity check.')
    target=work/'stage.py'
    target.write_text(target.read_text().replace(old,new))
    log=attempt()
    assert 'CAN_MAX_CACHE_AGE_MS' in log and 'fresh' in log and 'error:' in log,log[-1800:]
    print('In a disposable copy only, changing the pin still fails to compile.')
    for line in log.splitlines():
        if 'error:' in line:print(line.split('error:',1)[1].strip())
    print('Keep the source check. Review and repair the boundaries before integrating.')
