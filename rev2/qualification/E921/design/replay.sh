#!/usr/bin/env bash
# Disposable plots and extraction, checked against the internal HOLD archive.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
E=$(cd "$(dirname "$0")/.." && pwd)
root=$(cd "$E/../../.." && pwd)
base="$root/rev2/reviews/ASC-R2D-B3-E6-engineering"
test "$#" = 0 || { test "$#" = 1 && test "$1" = --write; }
: "$K9" "$K10" "$PY" "$CAM" "$NGSPICE"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export TMPDIR="$work"
cd "$work"
bash "$E/design/native.sh"
"$PY" -B "$E/design/libraries.py" "$E/cad" "$@"
python3 -B "$E/design/outer.py" "$@"
mkdir -p old/evidence baseline/evidence evidence stencil readback/films read10/films
p=cad/GR86_Rev1
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$base/tools/extract.py" > extract.py
cp -a "$E/../E913/cad" old/
cp -a "$E/../E919/cad" baseline/
cp -a "$E/cad" .
# Read the as-issued foil first. A native refill is covered by native.sh
# and must never become the authority for this extraction.
(cd old && "$PY" ../extract.py)
(cd baseline && "$PY" ../extract.py)
"$PY" extract.py
"$CAM" -B "$E/interlock/receive_paths.py" "$work/evidence/board.json" "$@"
python3 -B "$E/design/receive.py" "$@"
"$CAM" -B "$E/design/continuity.py" "$work/evidence/board.json" "$@"
cp old/evidence/board.json original.json
cp baseline/evidence/board.json e919.json
sha256sum --quiet -c - <<'LOCKED'
18d74221de90e191eee006df5ab17aa1f1202fcdc19fe14e985a3919ccb96ebd  original.json
2a22992a73b3e1068e537e28368f8d608b2329972c58dcb7ceeb89754974f1ef  e919.json
LOCKED
python3 -B - "$E" <<'PY'
import json,sys
from pathlib import Path
p=json.loads((Path(sys.argv[1])/'parts.json').read_bytes())
f=[k for k,v in p.items() if v.get('Assembly','').startswith('FACTORY_') and not v['dnp']]
assert len(f)==450 and 'U401' not in f
Path('refs.csv').write_text('Ref\n'+''.join(k+'\n' for k in f))
PY
"$PY" "$E/factory/stencil.py" "$work/$p.kicad_pcb" refs.csv "$work/stencil/GR86_Rev1.kicad_pcb" excluded.json
for v in 9 10; do
    if test "$v" = 9; then k=$K9; out="$work/readback"; else k=$K10; out="$work/read10"; fi
    "$k" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts --precision 6 --subtract-soldermask -o "$out/films/" "$work/$p.kicad_pcb"
    "$k" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$out/films/" "$work/$p.kicad_pcb"
    python3 -B "$base/tools/export_electrical_test.py" "$work/$p.kicad_pcb" "$out/test.d356" --kicad-cli "$k"
    cp evidence/board.json "$out/geometry.json"
done
"$K9" pcb export gerbers --layers F.Paste,B.Paste -o "$work/readback/films/" stencil/GR86_Rev1.kicad_pcb
"$CAM" -B "$E/design/geometry.py" "$work" "$@"
python3 -B "$E/design/fit.py" "$@"
"$CAM" -B "$E/design/plotted.py" "$work" "$@"
# Read-only checks use the same fresh plots and ground meshes. Keep
# regeneration ordered. Each field solve has its own scratch files.
if test "$#" = 0 && test "${GR86_THREADS:-1}" -gt 1; then
    export CAM E work
    printf '%s\n' discharge usb fringe channel coupled bridge radio returns pathways spi reflow contact views |
        xargs -n 1 -P "$GR86_THREADS" bash -ec '
            case $1 in
                spi|coupled|usb) exec "$CAM" -B "$E/design/line_steps.py" "$work" "$1" ;;
                *) exec "$CAM" -B "$E/design/$1.py" "$work" ;;
            esac
        ' check
else
    for program in reflow contact radio returns pathways channel discharge bridge fringe views; do
        "$CAM" -B "$E/design/$program.py" "$work" "$@"
    done
    for stage in spi coupled usb; do
        "$CAM" -B "$E/design/line_steps.py" "$work" "$stage" "$@"
    done
fi
"$CAM" -B "$E/design/mask_window.py" "$work" "$@"
"$CAM" -B "$E/sourcing/ten_fit.py" "$work" "$@"
"$CAM" -B "$E/quote/generate.py" "$work/readback" "$@"
echo 'E9.21 native sources, independent copper and HOLD checks verified.'
