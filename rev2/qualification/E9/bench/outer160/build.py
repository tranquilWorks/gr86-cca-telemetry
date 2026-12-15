"""Generate two scratch studies from the pinned E9 board using KiCad 9."""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pcbnew as p
if p.GetBuildVersion() != "9.0.9":
    raise RuntimeError("Use KiCad 9.0.9 for the E9 zone fill")

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root.parent))
from build_e8 import geometry, NAME

work = Path(sys.argv[1]).resolve()
if work.is_relative_to(root):
    raise ValueError("Use a fresh directory outside E9")
work.mkdir()
src = root / 'cad'
for ext, digest in {
    'pcb': '5d36dbe2abd73b13bf3adcf0351e5d1d0725ce015c654124d39df4109270a7fd',
    'dru': 'bd9906d3adee94d613ebc8c6d48caef7b096903cf19c28a6432312b925fa5e17',
    'pro': '9f0e8099a5572921d8d03036fa3f043129733c23167f12f8c2ff1062df816d49',
}.items():
    path = (src / NAME).with_suffix('.kicad_' + ext)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Rebase the trial route before changing {path.name}")

def reroute(board):
    edits = {}
    with (here / 'route.csv').open() as f:
        for row in csv.DictReader(f):
            key = row['net'], int(row['x_nm']), int(row['y_nm'])
            assert key not in edits and not key[0].startswith(('USB_DP', 'USB_DM'))
            edits[key] = p.VECTOR2I(int(row['new_x_nm']), int(row['new_y_nm']))
    used = set()
    def shift(net, point):
        key = net, point.x, point.y
        if key in edits:
            used.add(key)
            return edits[key]
        return point

    turns = {p.F_Cu: (67620000, 15525000), p.In3_Cu: (67800000, 15345000)}
    necks = 0
    for t in list(board.GetTracks()):
        net = t.GetNetname()
        if isinstance(t, p.PCB_VIA):
            t.SetPosition(shift(net, t.GetPosition()))
            continue
        # Leave 0.165 mm on both sides through the 0.85 mm gap under R1216.
        if net == 'OIL_5V' and t.GetWidth() == 542001 and tuple(t.GetStart()) == (19000000, 78322800):
            t.SetWidth(520000)
            necks += 1
        t.SetStart(shift(net, t.GetStart()))
        t.SetEnd(shift(net, t.GetEnd()))
        # Retain orthogonal and diagonal entry at the moved C404 ground via.
        if net == 'GND' and tuple(t.GetEnd()) == (67900000, 15245000):
            stub = t.Duplicate()
            corner = p.VECTOR2I(*turns.pop(t.GetLayer()))
            t.SetEnd(corner)
            stub.SetStart(corner)
            board.Add(stub)
    assert used == edits.keys() and not turns and necks == 1

for variant in ('width-only', 'trial'):
    dst = work / variant
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns('*.kicad_prl', '*.lck'))
    pcb = dst / NAME
    dru = pcb.with_suffix('.kicad_dru')
    rules = ''.join(f'''(rule "Outer 160 {side}"
 (layer "{side}.Cu")
 (constraint clearance (min 0.16mm))
 (constraint track_width (min 0.16mm)))
''' for side in 'FB')
    marker = '(rule "Protected'
    original = dru.read_text()
    assert original.count(marker) == 1
    dru.write_text(original.replace(marker, rules + marker))
    b = p.LoadBoard(str(pcb))
    count = 0
    for t in b.GetTracks():
        if isinstance(t, p.PCB_VIA) or t.GetLayer() not in (p.F_Cu, p.B_Cu):
            continue
        if t.GetWidth() < 160000:
            t.SetWidth(160000)
            count += 1
    assert count == 708
    if variant == 'trial':
        reroute(b)
    b.BuildConnectivity()
    p.ZONE_FILLER(b).Fill(b.Zones())
    p.SaveBoard(str(pcb), b)

for directory, name in [(src, 'original'), (work / 'trial', 'geometry')]:
    (work / (name + '.json')).write_text(json.dumps(geometry(directory / NAME)))
