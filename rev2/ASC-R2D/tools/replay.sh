#!/usr/bin/env bash
# Run from any directory. Only write the supplied external work tree.
set -euo pipefail
src=$(cd "$(dirname "$0")/.." && pwd)
repo=$(cd "$src/../.." && pwd)
work=$(realpath -m "${1:?supply a new external work directory}")
[[ ! -e "$work" && "$work" != "$repo" && "$work" != "$repo/"* ]] || { echo "Select an unused path outside the checkout" >&2; exit 2; }
: "${KICAD_CLI:?}" "${KICAD10_CLI:?}" "${KICAD_PYTHON:?}" "${KICAD10_PYTHON:?}" "${CAM_PYTHON:?}" "${CAM_PCB_PYTHON:?}" "${PCB_ASSURANCE_SRC:?}" "${ARDUINO_CLI:?}"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
mkdir -p "$work/rev2"
cp -a "$src" "$work/rev2/ASC-R2D"
ln -s "$repo/rev2/ASC-R2C" "$work/rev2/ASC-R2C"
ln -s "$repo/firmware" "$work/firmware"
ln -s "$repo/docs" "$work/docs"
cd "$work/rev2/ASC-R2D"
board=cad/GR86_Rev1.kicad_pcb
sch=cad/GR86_Rev1.kicad_sch
original=manufacturing/ENGINEERING-REVIEW-Gerbers-and-drills.zip
factory=manufacturing/ENGINEERING-REVIEW-Factory-films.zip
(cd ../ASC-R2C && sha256sum -c --quiet SHA256SUMS)
"$KICAD_CLI" sch export netlist --format kicadxml -o "$work/native.xml" "$sch"
"$KICAD_CLI" sch erc --format json -o verification/erc.json "$sch"
"$KICAD_CLI" pcb drc --schematic-parity --format json -o verification/drc.json "$board"
"$KICAD_CLI" sch export pdf -o drawings/schematic.pdf "$sch"
python3 tools/export.py manufacturing --kicad-cli "$KICAD_CLI"
PYTHONPATH=tools python3 -c 'from factory_stencil import build_factory_films;import sys;build_factory_films(*sys.argv[1:])' "$original" "$factory"
python3 -m zipfile -e "$factory" "$work/films"
"$KICAD_PYTHON" tools/datums.py "$board" manufacturing/CPL.csv assembly/placement-datums.csv
python3 tools/quote_material.py
pdf_args=()
if [[ -n ${PDF_LIB:-} ]]; then pdf_args+=(--pdf-lib "$PDF_LIB"); fi
"$KICAD_PYTHON" tools/assembly_views.py "$board" assembly/placement-datums.csv drawings/assembly-orientation.pdf "${pdf_args[@]}"
"$KICAD_PYTHON" tools/fit_sheet.py "$board" drawings/enclosure-fit.pdf
"$CAM_PCB_PYTHON" tools/mated_fit.py "$board" drawings
"$CAM_PCB_PYTHON" tools/fab_drawing.py "$work/films"
"$CAM_PYTHON" tools/plot_copper.py "$factory" drawings/copper.pdf
"$CAM_PYTHON" tools/plot_openings.py "$factory" assembly/placement-datums.csv drawings/mask-and-paste.pdf
"$CAM_PYTHON" tools/film_changes.py ../ASC-R2C/manufacturing/*Factory*zip "$factory" drawings/r2c-to-r2d-copper.pdf
"$CAM_PCB_PYTHON" tools/service_artwork.py >verification/service-artwork.json
"$KICAD_CLI" pcb export step --component-filter Q1103,L121,L151,D121 --user-origin 0x0mm --no-dnp --force -o drawings/board-and-power-envelopes.step "$board"
"$CAM_PYTHON" tools/check_copper_connectivity.py "$work/films" manufacturing/electrical-test.d356 verification/cases/r2d-cam.json
"$CAM_PYTHON" tools/check_mask_webs.py "$work/films" verification/cases/r2d-mask.json
python3 tools/compare_versions.py "$KICAD_CLI" "$KICAD10_CLI" >verification/version-comparison.json
python3 tools/expanded_rules.py cad "$KICAD10_CLI" verification/expanded-rules.json
"$KICAD10_PYTHON" tools/check_physical_pads.py "$board" "$work/native.xml" --controls >verification/candidate-pads.json
"$KICAD_PYTHON" tools/changed_circuits.py >verification/changed-circuits.json
"$KICAD_PYTHON" tools/power_paths.py --minimum >verification/power-paths.json
python3 tools/core_corners.py ../ASC-R2C/cad/GR86_Rev1.kicad_sch verification/cases/r2c-core.csv --baseline >verification/cases/r2c-core.json
python3 tools/power_screen.py "$work/power" verification/power.json
python3 -c 'import json;from pathlib import Path;p=Path("verification");d=json.loads((p/"power.json").read_text());(p/"supervisor.json").write_text(json.dumps(d["switched_rails"],indent=2,sort_keys=True)+"\n")'
python3 tools/production_sim.py verification/production-simulation.csv
python3 tools/excitation_step.py "$work/excitation" verification/excitation-step.csv
"$CAM_PCB_PYTHON" tools/return_paths.py "$work/films" verification/returns-010.json --pitch .10
"$CAM_PCB_PYTHON" tools/return_paths.py "$work/films" verification/returns-015.json --pitch .15
python3 tools/display_return.py
python3 tools/sensor_loop.py "$work/loop" "$work/native.xml"
python3 tools/pressure_budget.py
python3 tools/sensor_distribution_study.py "$work/loop" verification/sensor-distribution-trials.csv
bash "$repo/firmware/rev1/check.sh" >verification/firmware-host.txt 2>&1
python3 "$src/tools/rebuild_firmware.py" "$work/build" --issue "$PWD"
python3 tools/test_service.py >verification/service-host.json
python3 tools/test_station_link.py >verification/station-link-host.json
python3 tools/test_measure_excitation.py
python3 tools/test_regulation.py
python3 tools/core_alternatives.py
"$CAM_PYTHON" tools/formal_native.py "$PCB_ASSURANCE_SRC" "$(dirname "$KICAD10_CLI")" verification/formal-native.json
bash tools/formal_audit.sh "$work/assessment"
python3 tools/release.py --out verification/release.json

