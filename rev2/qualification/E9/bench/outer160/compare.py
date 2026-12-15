"""Check the manufacturing experiment. Exit 2 for the known unresolved pad gaps."""
import csv
import json
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root.parent))
import rails

expected = {('U1301', i, i + 1) for i in (3, 5, 8, 9, 10, 12, 13)}
expected.update({('U1401', 9, 10), ('U1401', 10, 11)})
for filename, total in [('width-only', 161), ('k9', 9), ('k10', 9)]:
    report = (d / (filename + '.txt')).read_text()
    assert f'Found {total} DRC violations' in report
    assert 'Found 0 unconnected pads' in report and 'Found 0 Footprint errors' in report
    errors = report.split('[clearance]')[1:]
    assert len(errors) == total
    gaps = set()
    for error in errors:
        pads = re.findall(r'Pad (\d+) .*? of (U\d+) on F.Cu', error)
        if len(pads) == 2:
            (a, ref), (b, other) = pads
            assert ref == other and 'actual 0.1500 mm' in error
            gaps.add((ref, *sorted([int(a), int(b)])))
    assert gaps == expected
    print(filename, total - len(gaps), 'routing errors,', len(gaps), 'fixed pad errors')

def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def samples(path):
    return sorted(tuple(v for k, v in row.items() if k != 'id') for row in rows(path))

checks = root / 'checks'
trial = json.loads((d / 'geometry.json').read_text())
before = json.loads((d / 'original.json').read_text())
assert min(t['w'] for t in trial['t'] if t['l'] in (0, 5)) >= .16
assert len(trial['t']) == 5302 and len(trial['v']) == 808
usb = samples(d / 'results/usb-pour.csv')
assert len(usb) == 51 and usb == samples(checks / 'usb-pour.csv')
print(len(usb), 'unchanged USB ground samples')
fields = rows(d / 'fields.csv')
assert len(fields) == 487 and len({r['section'] for r in fields}) == 477
print('Minimum section capacitance ratio', min(float(r['ratio']) for r in fields))
print('Maximum absolute charge residual', max(abs(float(r['charge_residual'])) for r in fields))
paths = rows(d / 'paths.csv')
delta = []
for a, b in zip(rows(checks / 'paths.csv'), paths, strict=True):
    assert all(a[k] == b[k] for k in ('net', 'load', 'source'))
    delta.append((float(b['mOhm']) - float(a['mOhm']), a['load']))
print(len(paths), 'paths, largest increase %.6f mOhm at %s' % max(delta))
with (d / 'drop.csv').open('w') as f:
    out = csv.writer(f, lineterminator='\n')
    out.writerow('net source load A temp_C min_copper E9_mV trial_mV change_mV'.split())
    changes = []
    for temp, corner in [(25, False), (100, False), (100, True), (125, True)]:
        a, b = [rails.solve(data, temp, corner)[0] for data in (before, trial)]
        for old, new in zip(a, b, strict=True):
            assert old[:4] == new[:4]
            change = new[5] - old[5]
            changes.append((change, old[2]))
            out.writerow([*old[:4], temp, int(corner), *[round(x, 7) for x in (old[5], new[5], change)]])
print(len(changes), 'shared path cases, largest increase %.7f mV at %s' % max(changes))
print('HOLD. Nine 0.150 mm land clearances fail the 0.160 mm trial rule.')
sys.exit(2)
