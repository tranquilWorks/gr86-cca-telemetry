#!/bin/sh
# KiCad 9, pcbnew and CAM Python (Shapely 2, Gerbonara). Use a fresh scratch folder.
set -eu
unset PYTHONOPTIMIZE
here=$(cd "$(dirname "$0")" && pwd)
cli=${KICAD_CLI:-kicad-cli}
work=$(realpath "$1")
base="$here/../reviews/ASC-R2D-B3-E6-engineering"
revision=${2:-E7}
case "$revision" in
E7) "${PCB_PYTHON:-python3}" "$here/build_planes.py" "$work/cad" ;;
E8)
    "${PCB_PYTHON:-python3}" "$here/build_e8.py" "$work"
    "${CAM_PYTHON:-python3}" "$here/widths.py" "$work/original.json" "$work/widths.json"
    "${PCB_PYTHON:-python3}" "$here/build_e8.py" "$work" "$work/widths.json"
    "${CAM_PYTHON:-python3}" "$here/rails.py" "$work/original.json" "$work/geometry.json" "$work/results-rails.csv" ;;
*) exit 2 ;;
esac
pcb="$work/cad/GR86_Rev1.kicad_pcb"
cmp "$pcb" "$here/$revision/cad/GR86_Rev1.kicad_pcb"
"$cli" sch erc --exit-code-violations -o "$work/erc" "$work/cad/GR86_Rev1.kicad_sch"
"$cli" pcb drc --all-track-errors --schematic-parity --exit-code-violations -o "$work/drc" "$pcb"
mkdir "$work/films"
"$cli" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts --subtract-soldermask -o "$work/films/" "$pcb"
"$cli" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$work/films/" "$pcb"
python3 "$base/tools/export_electrical_test.py" "$pcb" "$work/test.d356" --kicad-cli "$cli"
"${CAM_PYTHON:-python3}" "$here/sections6.py" "$work"
g++ -O3 "$here/field6.cpp" -o "$work/solve"
"$work/solve" < "$work/results/profiles.txt" > "$work/fields.csv"
# Check that the route changes left placement, pin landmarks and the
# two factory stencil images intact. Never send the raw paste plots.
"${PCB_PYTHON:-python3}" "$base/tools/datums.py" "$pcb" "$base/evidence/CPL.csv" "$work/datums.csv"
cmp "$work/datums.csv" "$base/evidence/placement-datums.csv"
mkdir "$work/stencil"
cp "$work/cad/GR86_Rev1.kicad_pro" "$work/stencil/"
"${PCB_PYTHON:-python3}" "$here/stencil.py" "$pcb" "$base/evidence/placements.csv" "$work/stencil/GR86_Rev1.kicad_pcb" "$work/excluded.json"
cmp "$work/excluded.json" "$base/evidence/no-factory-paste.json"
"$cli" pcb export gerbers --layers F.Paste,B.Paste -o "$work/stencil/" "$work/stencil/GR86_Rev1.kicad_pcb"
for ext in gtp gbp gts gbs gm1; do
    source="$work/films"
    case "$ext" in gtp|gbp) source="$work/stencil";; esac
    sed '/CreationDate/d;/TF.ProjectId/d;/^G04 Created by/d' "$source"/*."$ext" > "$work/new.$ext"
    sed '/CreationDate/d;/TF.ProjectId/d;/^G04 Created by/d' "$base/cam/factory"/*."$ext" > "$work/old.$ext"
    cmp "$work/new.$ext" "$work/old.$ext"
done
python3 - "$work" <<'PYEND'
import csv,sys
from pathlib import Path
w=Path(sys.argv[1])
with (w/'results/gaps.csv').open() as f:
    count=len(list(csv.DictReader(f)))
with (w/'fields.csv').open() as f:
    rows=list(csv.DictReader(f))
assert len(rows)==count+10
assert {(int(r['section']),int(r['mesh_factor'])) for r in rows}==(
    {(i,1) for i in range(count)} | {(i,2) for i in range(10)})
assert all(abs(float(r['charge_residual']))<.001 and float(r['ratio'])>0 for r in rows)
print('All',count,'sections solved. Placement, mask, stencil and outline comparisons passed.')
PYEND
