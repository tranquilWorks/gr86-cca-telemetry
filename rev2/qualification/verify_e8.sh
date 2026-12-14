#!/bin/sh
# Run from a fresh directory outside the source tree. Never use the scratch
# Gerbers or firmware as an order or station package.
set -eu
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
: "${NGSPICE:?Set NGSPICE to the absolute ngspice executable}"
: "${CAM_PYTHON:?Set CAM_PYTHON to Python with numpy, shapely and gerbonara}"
: "${PCB_PYTHON:?Set PCB_PYTHON to KiCad 9 pcbnew Python}"
: "${KICAD_CLI:?Set KICAD_CLI to the KiCad 9 CLI}"
work=$(realpath "$1")
mkdir "$work"
cd "$(dirname "$0")"
base=../reviews/ASC-R2D-B3-E6-engineering
sh run_layout.sh "$work" E8
mkdir "$work/evidence"
"$KICAD_CLI" sch export netlist --format kicadxml -o "$work/evidence/native.xml" "$work/cad/GR86_Rev1.kicad_sch"
cp "$base/evidence/BOM.csv" "$work/evidence/"
cp -R "$base/power" "$base/reference" "$work/"
g++ -O3 -std=c++17 "$work/power/passives.cpp" -o "$work/power/passives"
python3 "$work/power/design.py" fullE8 34800,43200,560,1330,15800,2,220,66,15
python3 signal_sweep.py "$work"
"$CAM_PYTHON" transients.py "$work"
"$CAM_PYTHON" supply.py "$work"
python3 procurement.py "$work"
python3 -m unittest test_landed
rev=E8/firmware-source/firmware/rev1
bash "$rev/check.sh" > "$work/host.log" 2>&1
FIRMWARE_BUILD_DIR="$work/fw" bash "$rev/build.sh" > "$work/build.log" 2>&1
python3 validate_e8.py "$work"
