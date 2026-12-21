#!/usr/bin/env bash
# Native comparison for the first provisional layout. Generate in private scratch only.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
E=$(cd "$(dirname "$0")/.." && pwd)
R=$(cd "$E/../../.." && pwd)
: "${K9:?KiCad 9 CLI}" "${K10:?KiCad 10 CLI}" "${PY:?KiCad 9 Python}"
test "$("$K9" version)" = 9.0.9
test "$("$K10" version)" = 10.0.6
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir -p evidence
p=cad/GR86_Rev1
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$R/rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py" > extract.py
# Verify the editable generators independently of the reviewed board. KiCad
# can serialize new footprint UUIDs in a different order on regeneration.
mkdir -p regenerated/evidence issued/evidence
cp -a "$E/cad" issued/
(cd issued && "$PY" ../extract.py)
(
  cd regenerated
  python3 -B "$E/design/sheets.py" cad
  "$K9" sch export netlist --format kicadxml -o native.xml "$p.kicad_sch"
  "$PY" "$E/design/layout.py" "$PWD"
  "$PY" ../extract.py
  cmp parts.json "$E/parts.json"
  cmp placement.json "$E/placement.json"
)
python3 - <<'PY'
from pathlib import Path
import json
from collections import Counter
def all_files(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*')
        if p.is_file() and p.suffix not in ('.kicad_pcb','.kicad_prl')}
assert all_files(Path('regenerated/cad'))==all_files(Path('issued/cad'))
def model(k):
    raw=json.loads(Path(k+'/evidence/board.json').read_bytes())
    return {key: Counter(json.dumps(t,sort_keys=True) for t in value)
        if isinstance(value,list) else value for key,value in raw.items()}
x=model('regenerated');y=model('issued')
assert x==y,[key for key in x if x[key]!=y.get(key)]
print('Native regeneration agrees on project, hierarchy, library, parts and extracted board geometry.')
PY
cp -a "$E/cad" .
"$K9" sch export netlist --format kicadxml -o native.xml "$p.kicad_sch"
"$K9" sch erc --severity-all --format json -o erc.json "$p.kicad_sch"
"$K9" sch erc --exit-code-violations -o active.txt "$p.kicad_sch"
"$K10" pcb drc --severity-all --schematic-parity --all-track-errors --refill-zones --format json -o drc10.json "$p.kicad_pcb"
"$PY" "$E/design/probe.py"
"$PY" extract.py
"$K9" pcb drc --severity-all --schematic-parity --all-track-errors --format json -o drc9.json "$p.kicad_pcb"
python3 -B "$E/design/compare.py" "$work"
