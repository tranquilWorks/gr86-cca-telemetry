#!/usr/bin/env bash
# Native comparison of the routed candidate. Generate in private scratch only.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
E=$(cd "$(dirname "$0")/.." && pwd)
R=$(cd "$E/../../.." && pwd)
: "${K9:?KiCad 9 CLI}" "${K10:?KiCad 10 CLI}" "${PY:?KiCad 9 Python}" "${CAM:?CAM Python}"
test "$("$K9" version)" = 9.0.9
test "$("$K10" version)" = 10.0.6
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir -p evidence
p=cad/GR86_Rev1
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$R/rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py" > extract.py
# Compare editable native records bytewise, including all artwork outside the engine fill.
mkdir -p prior/evidence issued/evidence
cp -a "$E/../E920/cad" prior/
cp -a "$E/cad" issued/
(cd prior && "$PY" ../extract.py)
(cd issued && "$PY" ../extract.py)
"$PY" -B "$E/design/issue.py" "$work/regenerated"
(
  cd regenerated
  mkdir evidence
  "$PY" ../extract.py
  cmp parts.json "$E/parts.json"
  cmp placement.json "$E/placement.json"
  cmp evidence/board.json ../issued/evidence/board.json
  diff -qr --exclude='*.kicad_prl' --exclude='*.lck' cad ../issued/cad
)
"$CAM" -B "$E/design/effect.py" prior/evidence/board.json issued/evidence/board.json
cp -a "$E/cad" .
"$K9" sch export netlist --format kicadxml -o native.xml "$p.kicad_sch"
"$K9" sch export pdf -o review.pdf "$p.kicad_sch"
"$K9" sch erc --severity-all --format json -o erc.json "$p.kicad_sch"
"$K9" sch erc --exit-code-violations -o active.txt "$p.kicad_sch"
"$K10" pcb drc --severity-all --schematic-parity --all-track-errors --refill-zones --format json -o drc10.json "$p.kicad_pcb"
"$PY" "$E/design/probe.py"
"$PY" -B "$E/design/refill.py" "$p.kicad_pcb"
"$PY" extract.py
"$K9" pcb drc --severity-all --schematic-parity --all-track-errors --format json -o drc9.json "$p.kicad_pcb"
python3 -B "$E/design/compare.py" "$work"
