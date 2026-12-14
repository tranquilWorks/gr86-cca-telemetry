#!/bin/sh
set -eu
w=$(realpath "$1")
cd "$(dirname "$0")/.."
export PYTHONPATH="$(cd .. && pwd)"
for file in supply signal_sweep transients; do
 sed -e 's/E8/E9/g;s/E7/E8/g' -e "s/\.1505 if ver=='E8' else \.3505/.3505/" "../$file.py" > "$w/$file.py"
done
cp ../modes.cpp "$w/"
"$CAM" ../rails.py "$w/original.json" "$w/geometry.json" "$w/rail-table"
sed 's/E8/E9/g;s/E7/E8/g' "$w/rail-table" > "$w/rails.csv"
python3 "$w/signal_sweep.py" "$w"
"$CAM" "$w/transients.py" "$w"
"$CAM" -c 'import runpy,sys;sys.path.insert(0,sys.argv.pop(1));sys.argv.pop(0);runpy.run_path(sys.argv[0],run_name="__main__")' "$PYTHONPATH" "$w/supply.py" "$w"
