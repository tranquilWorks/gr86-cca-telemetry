#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
work=$(realpath "$1")
base=../../reviews/ASC-R2D-B3-E6-engineering
mkdir -p "$work/results" "$work/evidence"
cp checks/native.xml assembly/BOM.csv "$work/evidence/"
cp -R "$base/power" "$base/reference" "$work/"
cd "$work"
python3 - <<'PY'
from pathlib import Path
p=Path('power/model.py')
s=p.read_text()
assert s.count('sign*.000725')==2
p.write_text(s.replace('sign*.000725','sign*.004000'))
PY
g++ -O3 -std=c++17 power/passives.cpp -o power/passives
python3 power/design.py fullEnvelope 34800,43200,560,1330,15800,2,220,66,15
