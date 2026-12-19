#!/bin/bash
# Run after native.sh in the same new scratch directory.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$("$K9" version)" = 9.0.9
work=$(realpath "$1")
pcb="$work/cad/GR86_Rev1.kicad_pcb"
base=../../reviews/ASC-R2D-B3-E6-engineering
mkdir "$work/films" "$work/stencil" "$work/fallback" "$work/readback"
"$K9" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts --subtract-soldermask -o "$work/films/" "$pcb"
"$K9" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$work/films/" "$pcb"
python3 "$base/tools/export_electrical_test.py" "$pcb" "$work/test.d356" --kicad-cli "$K9"
cp "$work/test.d356" checks/
for variant in stencil fallback; do
    where=assembly
    out=films
    if [[ $variant == fallback ]]; then where=assembly/fallback; out=fallback; fi
    cp cad/GR86_Rev1.kicad_pro "$work/$variant/"
    "$PY" ../stencil.py "$pcb" "$where/placements.csv" "$work/$variant/GR86_Rev1.kicad_pcb" "$work/$variant/excluded.json"
    "$K9" pcb export gerbers --layers F.Paste,B.Paste -o "$work/$out/" "$work/$variant/GR86_Rev1.kicad_pcb"
done
cmp "$work/stencil/excluded.json" "$work/fallback/excluded.json"
cp "$work/stencil/excluded.json" checks/
python3 - "$work" <<'CHECK'
import sys, zipfile
from pathlib import Path
w=Path(sys.argv[1])
def canonical(p):
    data=p.read_bytes().splitlines(keepends=True)
    prefixes=(b'%TF.CreationDate,', b'G04 Created by KiCad (PCBNEW 9.0.9) date ',
              b'; DRILL file {KiCad 9.0.9} date ',b'; #@! TF.CreationDate,')
    kept=[line for line in data if not line.startswith(prefixes)]
    assert len(data)-len(kept)==2,p.name
    return b''.join(kept)
files={p.name:canonical(p) for p in sorted((w/'films').iterdir()) if p.suffix!='.gbrjob'}
assert len(files)==15
for ext in ('gtp','gbp'):
    p,=(w/'fallback').glob('*.'+ext)
    assert canonical(p)==files[p.name]
pkg=Path('checks/plots-HOLD.zip')
with zipfile.ZipFile(pkg,'w') as z:
    for name,data in files.items():
        info=zipfile.ZipInfo('HOLD/'+name,(2026,12,17,0,0,0))
        z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
with zipfile.ZipFile(pkg) as z:
    assert not z.testzip()
    assert {p:z.read('HOLD/'+p) for p in files}==files
    z.extractall(w/'readback')
(w/'readback/HOLD').rename(w/'readback/films')
CHECK
for f in test.d356 geometry.json original.json; do cp "$work/$f" "$work/readback/"; done
"$CAM" tools/sections.py "$work/readback"
g++ -O3 ../field6.cpp -o "$work/solve"
"$work/solve" < "$work/readback/results/profiles.txt" > checks/fields.csv
cp "$work/readback/results/"{gaps,runs}.csv checks/
"$CAM" ../E9/tools/cam_review.py "$work/readback" "$work/geometry.json" checks/ipc.json
