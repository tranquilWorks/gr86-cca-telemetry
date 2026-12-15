#!/bin/bash
# Reproduce the trial. No release files are written. Fail for any unresolved DRC.
set -euo pipefail
test "$("$K9" version)" = 9.0.9 || { echo "E9 CAM requires KiCad 9.0.9" >&2; exit 1; }
cd "$(dirname "$0")/../.."
d=$(realpath -m "${1:?Provide an absolute path to a new scratch directory}")
"$PY" bench/outer160/build.py "$d"
pcb="$d/trial/GR86_Rev1.kicad_pcb"
opts=(pcb drc --severity-all --all-track-errors --schematic-parity)
"$K10" "${opts[@]}" --refill-zones -o "$d/width-only.txt" "$d/width-only/GR86_Rev1.kicad_pcb"
"$K9" "${opts[@]}" -o "$d/k9.txt" "$pcb"
"$K10" "${opts[@]}" --refill-zones -o "$d/k10.txt" "$pcb"
mkdir "$d/films"
"$K9" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,Edge.Cuts -o "$d/films/" "$pcb"
"$K9" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$d/films/" "$pcb"
python3 ../../reviews/ASC-R2D-B3-E6-engineering/tools/export_electrical_test.py "$pcb" "$d/test.d356" --kicad-cli "$K9"
"$CAM" tools/sections.py "$d" --outer160 | tee "$d/sections.txt"
g++ -O3 ../field6.cpp -o "$d/solve"
"$d/solve" < "$d/results/profiles.txt" > "$d/fields.csv"
"$CAM" tools/paths.py "$d/geometry.json" "$d/paths.csv"
"$CAM" bench/outer160/compare.py "$d" | tee "$d/summary.txt"
