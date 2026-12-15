#!/bin/sh
set -eu
test "$("$K9" version)" = 9.0.9 || { echo "E9 CAM requires KiCad 9.0.9" >&2; exit 1; }
work=$(realpath "$1")
cd "$(dirname "$0")/.."
pcb=cad/GR86_Rev1.kicad_pcb
base=../../reviews/ASC-R2D-B3-E6-engineering
mkdir -p "$work"/films "$work"/stencil
"$PY" tools/populate.py "$work"
"$PY" "$base/tools/datums.py" "$pcb" assembly/CPL.csv assembly/contact-landmarks.csv
"$K9" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts --subtract-soldermask -o "$work/films/" "$pcb"
"$K9" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$work/films/" "$pcb"
python3 "$base/tools/export_electrical_test.py" "$pcb" "$work/test.d356" --kicad-cli "$K9"
cp cad/GR86_Rev1.kicad_pro "$work/stencil/"
"$PY" ../stencil.py "$pcb" assembly/placements.csv "$work/stencil/GR86_Rev1.kicad_pcb" checks/excluded.json
"$K9" pcb export gerbers --layers F.Paste,B.Paste -o "$work/films/" "$work/stencil/GR86_Rev1.kicad_pcb"
"$CAM" tools/sections.py "$work"
g++ -O3 ../field6.cpp -o "$work/solve"
"$work/solve" < "$work/results/profiles.txt" > "$work/fields.csv"
