"""Check the original E9.9 observations on the pinned candidate. Run from rev2/qualification/E9."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
e9 = Path.cwd()
manifest = e9/'SHA256SUMS'
if not __debug__ or sys.version_info < (3, 11):
    raise SystemExit('Use Python 3.11+ with assertions on.')
if not manifest.exists() or hashlib.sha256(manifest.read_bytes()).hexdigest() != '0bfe27aec3fc68058f1d26f7a9939b462eb9c53d967bb262273538d7bc80b13f':
    raise SystemExit('Start from a trusted E9.9 checkout inside rev2/qualification/E9.')
def verify():
    subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],check=True)
verify()
for name, libs, args, lines in [
    ('sd_worker', [], [], 4),
    ('sd_sync', [], [], 5),
    ('display', ['bench/first-article'], [], 3),
    ('reviewer', [], ['.'], 5),
    ('stationday', ['station','bench/first-article'], [], 5),
    ('pps', ['desktop'], [], 1),
]:
    print('Checking', name, flush=True)
    result = subprocess.run([sys.executable,'-B',str(here/(name+'.py')),*args],cwd=e9,check=True,
        text=True,stdout=subprocess.PIPE,
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=os.pathsep.join(str(e9/p) for p in libs)))
    actual = result.stdout.splitlines()[-lines:]
    print(*actual,sep='\n')
    if actual != (here/(name+'.txt')).read_text().splitlines()[-lines:]:
        raise SystemExit('Original observation changed for '+name+'. Inspect the difference.')
verify()
print('E9.9 baseline reproduced. This is a diagnostic, not an acceptance result.')
