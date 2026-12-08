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
"$pcbpython" tools/fit_sheet.py cad/GR86_Rev1.kicad_pcb drawings/enclosure-fit.pdf
mated_args=()
if [[ -n ${PDF_LIB:-} ]]; then mated_args+=(--python-libs "$PDF_LIB"); fi
if [[ -n ${CAM_LIB:-} ]]; then mated_args+=(--python-libs "$CAM_LIB"); fi
"$pcbpython" tools/mated_fit.py cad/GR86_Rev1.kicad_pcb drawings "${mated_args[@]}"
"$cli" pcb export step --component-filter Q1102,L121,L151,D121 --user-origin 0x0mm --no-dnp --force -o drawings/board-and-power-envelopes.step cad/GR86_Rev1.kicad_pcb
python3 tools/buck.py > verification/buck.csv
python3 tools/feedback.py >verification/feedback.csv
python3 tools/production_sim.py --kicad-cli "$cli" verification/production-simulation.csv
python3 tools/power_transient.py > "$work/power-transient.csv"
cp "$work/power-transient.csv" verification/power-transient.csv
python3 tools/stock.py verification/JLC-catalog.json assembly/stock-two.csv --boards 2
python3 tools/stock.py verification/JLC-catalog.json assembly/stock-five.csv --exceptions assembly/quote-exceptions.csv
python3 tools/validate.py --kicad-cli "$cli" | tee verification/package-check.txt
python3 tools/placement_controls.py "$pcbpython" > verification/placement-controls.json
python3 tools/quote_packet.py
