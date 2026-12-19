#!/bin/bash
# Never issue this plot. Compare the other plotter to the same electrical truth.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$("$K10" version)" = 10.0.6
work=$(realpath "$1")
other="$work/ten"
mkdir -p "$other/films"
cp -r cad "$other/"
cp "$work/test.d356" "$other/"
pcb="$other/cad/GR86_Rev1.kicad_pcb"
"$K10" pcb drc --refill-zones --save-board --exit-code-violations -o "$other/drc" "$pcb"
"$K10" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,Edge.Cuts -o "$other/films/" "$pcb"
"$K10" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$other/films/" "$pcb"
mkdir -p "$other/print"
"$K10" pcb export gerbers --layers F.Paste -o "$other/print/" "$pcb"
code=0
"$CAM" ../E9/tools/cam_review.py "$other" "$work/geometry.json" "$other/report.json" || code=$?
python3 - "$other" "$code" <<'PY'
import sys,json
from pathlib import Path
ten=Path(sys.argv[1])
r=json.loads((ten/'report.json').read_text())
base=json.loads(Path('../E9/checks/routing/original-10.json').read_text())
assert r['test_sha256']==json.loads(Path('checks/ipc.json').read_text())['test_sha256']
assert r['nets']==279 and r['plated_barrels']==861
assert not any(r[k] for k in ('opens','shorts','unmatched'))
assert int(sys.argv[2])==0 and not r['unprobed_conductive_groups'] and not r['unprobed_islands']
assert base['unprobed_conductive_groups']==3
print("KiCad 10 independent connectivity clean. KiCad 9.0.9 remains the controlled plotter.")
# Uncontrolled plots are temporary and their hashes include the creation time.
del r['film_sha256']
Path('checks/diagnostic-10-HOLD.json').write_text(json.dumps(r,indent=1)+'\n')
PY
# Plot only the layer of interest and drill files from the previous revision.
control="$other/control"
mkdir -p "$control/films"
cp -r ../E9/cad "$control/"
board="$control/cad/GR86_Rev1.kicad_pcb"
"$K10" pcb drc --refill-zones --save-board --exit-code-violations -o "$control/drc" "$board"
"$K10" pcb export gerbers --layers In2.Cu -o "$control/films/" "$board"
"$K10" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$control/films/" "$board"
"$CAM" tools/islands.py "$other"
