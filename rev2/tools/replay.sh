#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
cli=${KICAD_CLI:-kicad-cli}
pcbpython=${KICAD_PYTHON:-python3}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
python3 tools/export.py manufacturing --kicad-cli "$cli"
python3 -m zipfile -e manufacturing/Gerbers-and-drills.zip "$work"
"$cli" sch erc --format json -o verification/ERC.json cad/GR86_Rev1.kicad_sch
"$cli" pcb drc --schematic-parity --format json -o verification/DRC.json cad/GR86_Rev1.kicad_pcb
python3 tools/check_copper_connectivity.py "$work" manufacturing/electrical-test.d356 verification/CAM-continuity.json
python3 tools/check_mask_webs.py "$work" verification/CAM-mask.json
"$cli" sch export pdf -o drawings/schematic.pdf cad/GR86_Rev1.kicad_sch
"$pcbpython" tools/datums.py cad/GR86_Rev1.kicad_pcb manufacturing/CPL.csv assembly/placement-datums.csv
pdf_args=()
if [[ -n ${PDF_LIB:-} ]]; then pdf_args=(--pdf-lib "$PDF_LIB"); fi
"$pcbpython" tools/assembly_views.py cad/GR86_Rev1.kicad_pcb assembly/placement-datums.csv drawings/assembly-orientation.pdf "${pdf_args[@]}"
python3 tools/plot_copper.py manufacturing/Gerbers-and-drills.zip drawings/copper.pdf
python3 tools/plot_openings.py manufacturing/Gerbers-and-drills.zip assembly/placement-datums.csv drawings/mask-and-paste.pdf
python3 tools/feedback.py >verification/feedback.csv
python3 tools/stock.py verification/JLC-catalog.json assembly/stock-five.csv
python3 tools/validate.py --kicad-cli "$cli" | tee verification/package-check.txt
