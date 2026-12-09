#!/usr/bin/env bash
# Regenerate from editable source in a fresh, external output directory.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(realpath -m "${1:?Pass a new external directory}")
if [[ -e "$work" || "$work" == "$root"/* ]]; then
  echo "Choose a new directory outside the source issue." >&2
  exit 2
fi
mkdir -p "$work/issue"
cp -a "$root/." "$work/issue/"
cd "$work/issue"
cli=${KICAD_CLI:?Set KICAD_CLI to the KiCad 9.0.9 executable}
second=${KICAD10_CLI:?Set KICAD10_CLI to the KiCad 10.0.6 executable}
pcbpython=${KICAD_PYTHON:?Set KICAD_PYTHON to KiCad 9 pcbnew Python}
export PYTHONDONTWRITEBYTECODE=1
source_zip=manufacturing/ENGINEERING-REVIEW-Gerbers-and-drills.zip
factory_zip=manufacturing/ENGINEERING-REVIEW-Factory-films.zip
board=cad/GR86_Rev1.kicad_pcb
sch=cad/GR86_Rev1.kicad_sch
python3 tools/export.py manufacturing --kicad-cli "$cli"
PYTHONPATH="tools:${PYTHONPATH:-}" python3 -c 'from factory_stencil import build_factory_films; import sys; build_factory_films(*sys.argv[1:])' "$source_zip" "$factory_zip"
"$cli" sch erc --format json -o verification/erc.json "$sch"
"$cli" pcb drc --schematic-parity --format json -o verification/drc.json "$board"
python3 tools/compare_versions.py "$cli" "$second" > verification/version-comparison.json
python3 -m zipfile -e "$factory_zip" "$work/films"
cam_status=0
python3 tools/check_copper_connectivity.py "$work/films" manufacturing/electrical-test.d356 verification/cam-connectivity.json || cam_status=$?
python3 tools/check_mask_webs.py "$work/films" verification/mask-webs.json
"$cli" sch export pdf -o drawings/schematic.pdf "$sch"
"$pcbpython" tools/datums.py "$board" manufacturing/CPL.csv assembly/placement-datums.csv
pdf_args=()
fit_args=()
if [[ -n ${PDF_LIB:-} ]]; then pdf_args+=(--pdf-lib "$PDF_LIB"); fit_args+=(--python-libs "$PDF_LIB"); fi
if [[ -n ${CAM_LIB:-} ]]; then fit_args+=(--python-libs "$CAM_LIB"); fi
"$pcbpython" tools/assembly_views.py "$board" assembly/placement-datums.csv drawings/assembly-orientation.pdf "${pdf_args[@]}"
python3 tools/plot_copper.py "$factory_zip" drawings/copper.pdf
python3 tools/plot_openings.py "$factory_zip" assembly/placement-datums.csv drawings/mask-and-paste.pdf
"$pcbpython" tools/fit_sheet.py "$board" drawings/enclosure-fit.pdf
"$pcbpython" tools/mated_fit.py "$board" drawings "${fit_args[@]}"
"$pcbpython" tools/service_artwork.py >verification/service-artwork.json
"$cli" pcb export step --component-filter Q1103,L121,L151,D121 --user-origin 0x0mm --no-dnp --force -o drawings/board-and-power-envelopes.step "$board"
python3 tools/production_sim.py verification/production-simulation.csv
"$pcbpython" tools/power_paths.py >verification/power-paths.json
python3 tools/power_screen.py "$work/power" verification/power.json
python3 tools/excitation_step.py "$work/excitation-step" verification/excitation-step.csv
python3 tools/production_stock.py production/factory-catalog.json production/stock-25x2-quote.csv
python3 tools/cost.py
"$pcbpython" tools/changed_circuits.py >verification/changed-circuits.json
python3 tools/test_measure_excitation.py
echo "Independent copper check exit code $cam_status. Review native, CAM, mask and power reports."
exit "$cam_status"
