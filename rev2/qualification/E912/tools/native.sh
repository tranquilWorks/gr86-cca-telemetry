#!/bin/bash
# Use a new writable scratch directory. All ERC/DRC inspection is on the rebuilt project.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$("$K9" version)" = 9.0.9
test "$("$K10" version)" = 10.0.6
work=$(realpath -m "$1")
mkdir "$work"
"$PY" tools/build.py "$work/cad"
diff -rq --exclude='*.kicad_prl' "$work/cad" cad
cmp "$work/parts.json" parts.json
cmp "$work/delta.json" delta.json
p="$work/cad/GR86_Rev1"
base=../../reviews/ASC-R2D-B3-E6-engineering
mkdir -p checks "$work/evidence"
"$K9" sch erc --exit-code-violations -o "$work/erc" "$p.kicad_sch"
"$K9" sch erc --severity-all --format json -o "$work/all.json" "$p.kicad_sch"
"$K9" pcb drc --severity-all --all-track-errors --schematic-parity --exit-code-violations -o "$work/drc" "$p.kicad_pcb"
"$K10" pcb drc --severity-all --all-track-errors --schematic-parity --refill-zones --exit-code-violations -o "$work/drc10" "$p.kicad_pcb"
"$K9" sch export netlist --format kicadxml -o "$work/native.xml" "$p.kicad_sch"
python3 - "$work" <<'CHECK'
import sys,json,re
from pathlib import Path
base=Path(sys.argv[1])
data=json.loads((base/"all.json").read_text())
del data["date"]
v,=[v for sh in data['sheets'] for v in sh['violations']]
assert v['excluded'] and v['type']=='pin_to_pin' and 'TPS22953 SLVSCT5D' in v['comment']
assert [i['uuid'] for i in v['items']]==['ea7d0c87-3049-5e53-b44b-93ad2bfb03f0','b3db4342-5bbe-5368-8699-9d5eae024576']
Path('checks/all-erc.json').write_text(json.dumps(data,indent=1)+"\n")
for name in ("erc","drc","drc10"):
    s=(base/name).read_text()
    s=re.sub(r'(?m)^.*Created on .*?\n|^ERC report \(.+?\).*?\n','',s)
    Path('checks/'+name+'.txt').write_text(s)
CHECK
"$PY" tools/populate.py "$work"
for variant in assembly assembly/fallback; do
    "$PY" "$base/tools/datums.py" "$p.kicad_pcb" "$variant/CPL.csv" "$variant/contact-landmarks.csv"
done
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$base/tools/extract.py" > "$work/extract.py"
(cd "$work" && "$PY" extract.py)
