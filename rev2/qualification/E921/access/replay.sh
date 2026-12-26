#!/usr/bin/env bash
# Read-only extraction of the as-issued foil, no refill and no assembly release.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
e=$(cd "$(dirname "$0")/.." && pwd)
base="$e/../../reviews/ASC-R2D-B3-E6-engineering"
test "$#" = 0 || { test "$#" = 1 && test "$1" = --write; }
: "$K9" "$K10" "$PY" "$CAM"
test "$("$K9" version)" = 9.0.9
test "$("$K10" version)" = 10.0.6
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir evidence readback read10
cp -a "$e/cad" .
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$base/tools/extract.py" > extract.py
"$PY" extract.py
for v in 9 10; do
    if test "$v" = 9; then k=$K9; out="$work/readback"; else k=$K10; out="$work/read10"; fi
    "$k" pcb export gerbers --layers F.Mask,B.Mask --precision 6 -o "$out/films/" "$work/cad/GR86_Rev1.kicad_pcb"
done
"$CAM" -B "$e/access/secondary.py" "$work" "$@"
