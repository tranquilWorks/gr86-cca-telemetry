#!/usr/bin/env bash
# Full native and plot review. Generate in private scratch only.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
E=$(cd "$(dirname "$0")/.." && pwd)
R=$(cd "$E/../../.." && pwd)
B="$E/../E913"
: "${K9:?KiCad 9 CLI}" "${K10:?KiCad 10 CLI}" "${PY:?KiCad 9 Python}" "${CAM:?CAM Python}"
test "$("$K9" version)" = 9.0.9
test "$("$K10" version)" = 10.0.6
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir -p old/evidence evidence readback/films stencil
p=cad/GR86_Rev1
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$R/rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py" > extract.py
cp -a "$B/cad" old/
(cd old && "$PY" ../extract.py)
cp old/evidence/board.json original.json
echo '18d74221de90e191eee006df5ab17aa1f1202fcdc19fe14e985a3919ccb96ebd  original.json' | sha256sum --quiet -c -
cp -a "$E/cad" .
"$K9" sch export netlist --format kicadxml -o native.xml "$p.kicad_sch"
"$K9" sch erc --severity-all --format json -o erc.json "$p.kicad_sch"
"$K9" sch erc --exit-code-violations -o active.txt "$p.kicad_sch"
"$K10" pcb drc --severity-all --schematic-parity --all-track-errors --refill-zones --format json -o drc10.json "$p.kicad_pcb"
"$PY" "$E/design/probe.py"
"$PY" extract.py
"$K9" pcb drc --severity-all --schematic-parity --all-track-errors --format json -o drc9.json "$p.kicad_pcb"
python3 -B "$E/design/compare.py" "$work"
"$K9" pcb export gerbers --layers F.Mask,B.Mask -o "$work/readback/films/" "$p.kicad_pcb"
python3 - "$E" <<'PY'
import json,sys
from pathlib import Path
p=json.loads((Path(sys.argv[1])/'parts.json').read_bytes())
Path('refs.csv').write_text('Ref\n'+''.join(k+'\n'for k,v in p.items() if v.get('Assembly','').startswith('FACTORY_')))
PY
"$PY" "$R/rev2/qualification/stencil.py" "$work/$p.kicad_pcb" refs.csv "$work/stencil/GR86_Rev1.kicad_pcb" excluded.json
"$K9" pcb export gerbers --layers F.Paste,B.Paste -o "$work/readback/films/" stencil/GR86_Rev1.kicad_pcb
"$CAM" -B "$E/design/geometry.py" "$work"
python3 -B "$E/design/views.py" "$work"
python3 -B "$E/factory/ledger.py"
echo 'Native evidence reproduced. Unconnected board. HOLD.'
