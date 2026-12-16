#!/usr/bin/env python3
"""Reproduce the E9.10 SD backoff-counter mismatch. Run from rev2/qualification/E9.

Requires the repo's Python 3 host prerequisites and a C++17 compiler. Source and
inspection code stay untouched. Only test fixtures in a temporary copy change.
Intended for b6453ea. All inputs are synthetic. No equipment or release credit.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

# The upstream seated-data fixture injects ETIMEDOUT on write 3 (after the
# two E9 header records). Move its existing removal stimulus to this scenario
# at +25..75 ms after switch-off. The slow-mount assertion is adjusted so
# the fixture can run through to the real recorder's final counters.
WORKER = r'''
import subprocess
import tempfile
import test_storage_worker as w

def replace(old, new):
    assert w.FIXTURE.count(old) == 1, old
    w.FIXTURE = w.FIXTURE.replace(old, new)

replace('if(scenario=="retry-removed" && mountAttempts==1',
        'if(scenario=="seated-data" && mountAttempts==1')
replace('uint32_t(clockMs-poweredOffAt)>=15 &&', 'uint32_t(clockMs-poweredOffAt)>=25 &&')
replace('const bool slow=mountAttempts==1 &&',
        'const bool slow=scenario!="seated-data" && mountAttempts==1 &&')
replace('assert(seatedRetries==1 && slowerMountAttempts==1 && mountAttempts==2);',
        'printf("Compiled E9 worker seated_retries=%u slower_attempts=%u last_ceiling_kHz=%u attempts=%u host_errno=%d\\n", '
        'seatedRetries.load(),slowerMountAttempts.load(),lastMountClockKHz.load(),mountAttempts,lastMediaError.load());'
        'assert(seatedRetries==1 && slowerMountAttempts==0 && mountAttempts==2 && lastMountClockKHz==20000);'
        'assert(attempts[0].mounted && !attempts[0].data && attempts[1].sync);')
w.StorageWorker.setUpClass()
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([w.StorageWorker.e9, 'seated-data'], cwd=tmp, check=True, timeout=8)
'''

# Keep the standard disposable CLI evidence, timestamps and signatures. Use
# the E9 remount flag in GB1 and reseal that 32-byte record. Capture() uses
# device ETIMEDOUT (116). The host C++ process uses the host errno value.
INSPECTION = '''
    import struct, zlib
    from recovery_test import media_case
    from sd_test import capture, close
    case = media_case(trial, trace, detected=1027000)
    case['attempts']['A'][0]['media_error'] = 'ETIMEDOUT'
    for row in case['reset_and_bulk']:
        if row['cycle']=='A' and 900000 <= int(row['t_us']) < 950000:
            row['detect']=0
    case['startup_uart'] = capture(trial.run, case['attempts'])
    x = case['startup_uart']['A']
    raw = bytearray.fromhex(x['bus']['prefix_hex'])
    raw[32+26] = 2
    raw[60:64] = struct.pack('<I', zlib.crc32(raw[32:60]))
    x['bus']['prefix_hex'] = raw.hex()
    x['stats_reply'] = x['stats_reply'].replace('last_ceiling_kHz=10000','last_ceiling_kHz=20000').replace('slower_attempts=1','slower_attempts=0')
    print('Synthetic A off=875ms contact_open=[900,950)ms detect=1027ms enable=1062ms')
    for row in x['stats_reply'].splitlines():
        if row.startswith(('SD recovery','SD mount')):
            print(row)
    assert 'seated_retries=1' in x['stats_reply']
    close(x)
    trial('worker counters', 'SD retry counters', case, sd_s=2.09602, prefix='E9.10')
    x['stats_reply'] = x['stats_reply'].replace('seated_retries=1','seated_retries=0')
    close(x)
    trial('only seated_retries changed to 0', '', case, sd_s=2.09602, prefix='E9.10')
'''

def main():
    src = Path.cwd()
    test = Path('bench/first-article/test.py')
    if not (src/test).is_file():
        sys.exit('Run from rev2/qualification/E9 in the repository.')
    if not __debug__:
        sys.exit('Python assertions are required.')
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1')
    with tempfile.TemporaryDirectory(prefix='e910-bounce-') as tmp:
        dest = Path(tmp)/'rev2/qualification/E9'
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copy2(src.parent/'procurement.py', dest.parent)
        production = 'ASC-R2C/production'
        shutil.copytree(src.parents[1]/production, dest.parents[1]/production)
        subprocess.run([sys.executable, '-c', WORKER], env=env, check=True,
                       cwd=dest/'firmware-source/firmware/rev1/tests')
        # A shorter discharge than the seated 500 ms delay is now expected.
        helper = dest/test.parent/'recovery_test.py'
        code = helper.read_text()
        assert code.count('enable=1410000') == 1
        helper.write_text(code.replace('enable=1410000','enable=1062000'))
        setup, marker, _ = (dest/test).read_text().partition('    if options.challenge:')
        assert marker
        temp_test = dest/test.parent/'bounce_probe.py'
        temp_test.write_text(setup + INSPECTION)
        subprocess.run([sys.executable, temp_test], cwd=dest, env=env, check=True)
    print('Mismatch reproduced. Manual review is not an automatic release.')

if __name__=='__main__':
    main()
