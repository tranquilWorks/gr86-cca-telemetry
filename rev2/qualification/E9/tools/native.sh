#!/bin/bash
# Rebuild into a new scratch directory. Compare the entire native candidate.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
"$PY" tools/build.py "$dir/cad"
diff -rq --exclude='*.kicad_prl' "$dir/cad" cad
cmp "$dir/delta.json" delta.json
cmp "$dir/parts.json" parts.json
p=cad/GR86_Rev1
"$K9" sch erc --exit-code-violations -o "$dir/erc" "$p.kicad_sch"
"$K9" sch erc --severity-all --format json -o "$dir/all.json" "$p.kicad_sch"
python3 - "$dir/all.json" <<'CHECK'
import sys,json
v,=[v for sh in json.load(open(sys.argv[1]))['sheets'] for v in sh['violations']]
assert v['excluded'] and v['type']=='pin_to_pin'
assert [i['uuid'] for i in v['items']]==['ea7d0c87-3049-5e53-b44b-93ad2bfb03f0','b3db4342-5bbe-5368-8699-9d5eae024576']
CHECK
"$K9" pcb drc --severity-all --all-track-errors --schematic-parity --exit-code-violations -o "$dir/drc" "$p.kicad_pcb"
"${K10:-kicad-cli}" pcb drc --severity-all --all-track-errors --schematic-parity --refill-zones --exit-code-violations -o "$dir/drc10" "$p.kicad_pcb"
"$K9" sch export netlist --format kicadxml -o "$dir/export.xml" "$p.kicad_sch"
python3 - "$dir/export.xml" <<'PY'
from pathlib import Path
import re,sys
def clean(p):
    data=Path(p).read_text()
    source=re.search(r'<source>([^<]*/)?cad/GR86_Rev1[.]kicad_sch</source>',data)
    assert source
    prefix=source[1] or ''
    if prefix:
        for tag in ('source','uri'):
            data=data.replace('<'+tag+'>'+prefix+'cad/','<'+tag+'>cad/')
    return re.sub('<date>[^<]*</date>', '<date/>',data)
assert clean(sys.argv[1])==clean('checks/native.xml')
print('Native CAD, change manifest and normalized electrical export match')
PY
