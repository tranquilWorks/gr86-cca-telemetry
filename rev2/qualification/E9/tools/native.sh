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
"$K9" pcb drc --severity-all --all-track-errors --schematic-parity --exit-code-violations -o "$dir/drc" "$p.kicad_pcb"
"${K10:-kicad-cli}" pcb drc --severity-all --all-track-errors --schematic-parity --refill-zones --exit-code-violations -o "$dir/drc10" "$p.kicad_pcb"
"$K9" sch export netlist --format kicadxml -o "$dir/export.xml" "$p.kicad_sch"
python3 - "$dir/export.xml" <<'PY'
from pathlib import Path
import re,sys
def clean(p):
    return re.sub('<date>.*','',Path(p).read_text().replace(str(Path.cwd())+'/',''))
assert clean(sys.argv[1])==clean('checks/native.xml')
print('Native CAD, change manifest and normalized electrical export match')
PY
