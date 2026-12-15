#!/bin/bash
# Supply a new scratch directory and two completed E9 cam.sh / outer160 replay work directories.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(realpath -m "$1")
mkdir "$work"
test "$("$K9" version)" = 9.0.9
for design in original trial; do
    if [ "$design" = original ]; then nine=$2; cad=cad; else nine=$3; cad=$3/trial; fi
    "$CAM" tools/cam_review.py "$nine" "$nine/geometry.json" "$work/$design-9.json"
    ten="$work/$design"
    mkdir -p "$ten/films"
    cp -r "$cad" "$ten/cad"
    # Use the same IPC truth for both plotters. Change only fill and export.
    cp "$nine/test.d356" "$ten/"
    pcb="$ten/cad/GR86_Rev1.kicad_pcb"
    "$K10" pcb drc --refill-zones --save-board -o "$ten/drc" "$pcb"
    "$K10" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,Edge.Cuts -o "$ten/films/" "$pcb"
    "$K10" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$ten/films/" "$pcb"
    code=0
    "$CAM" tools/cam_review.py "$ten" "$nine/geometry.json" "$work/$design-10.json" || code=$?
    test "$code" = 1
    python3 - "$work/$design-10.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
assert r['unprobed_conductive_groups']==len(r['unprobed_islands'])==3
assert all(x['layer']==3 and 0<x['area_mm2']<1e-6 for x in r['unprobed_islands'])
assert not any(r[k] for k in ('shorts','opens','unmatched'))
PY
done
echo 'HOLD. Unclassified copper in both KiCad 10 exports.' >&2
exit 2
