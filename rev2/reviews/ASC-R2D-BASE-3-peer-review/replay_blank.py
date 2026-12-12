"""From the unpacked service archive, reproduce a blank install interruption in memory only."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'tools'))
from test_interrupted_service import FlashFixture

fixture = FlashFixture()
fixture.setUp()
try:
    fixture.args.mode = 'blank'
    fixture.flash[:] = b'\xff' * len(fixture.flash)
    fixture.cut = 16387
    record = {}
    with fixture.assertRaisesRegex(OSError, 'power cut'):
        fixture.run_service(record)
    assert 'recovery_receipt' not in record
    print('Blank interrupted at 16387 bytes. No receipt.')
    fixture.cut = None
    for mode in ('blank', 'field'):
        fixture.args.mode = mode
        try:
            fixture.run_service({})
        except Exception as exc:
            print(mode, type(exc).__name__, str(exc))
        else:
            print(mode, 'completed')
finally:
    fixture.doCleanups()
