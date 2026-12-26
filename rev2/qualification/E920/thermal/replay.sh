#!/usr/bin/env bash
# Generate no production files. With no flags verify the issued tables.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mode=${1:-}
case "${*:-}" in ""|--write) ;; --deep) shift ;; *) echo 'usage thermal/replay.sh [--write|--deep]' >&2; exit 2;; esac
: "${K9:?KiCad 9.0.9 CLI}" "${PY:?KiCad 9 Python}" "${CAM:?pinned CAM Python}"
if [[ -n "${E920_DEEP_STAGE:-}" && "$mode" != --deep ]]; then
    echo 'checkpoint mode requires --deep' >&2
    exit 2
fi
T=$(cd "$(dirname "$0")" && pwd)
E=$(cd "$T/.." && pwd)
R=$(cd "$E/../../.." && pwd)
test "$("$K9" version)" = 9.0.9
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
source "$T/run-stage.sh"
cd "$work"
echo "7948bd41d594c1e1b0537e7908734516e46ba32c4980dbd4b5937bdd7d3c8af9  $R/rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py" | sha256sum --quiet -c -
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$R/rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py" > extract.py
mkdir evidence
cp -a "$E/cad" .
cp "$E/cad/GR86_Rev1.kicad_pcb" issued.kicad_pcb
"$K9" sch export netlist --format kicadxml -o native.xml cad/GR86_Rev1.kicad_sch
"$PY" "$E/design/probe.py"
# The issued filled copper is authoritative. The probe refills only its isolated copy.
cp issued.kicad_pcb cad/GR86_Rev1.kicad_pcb
"$PY" extract.py
export E920_EXTRACTION="$work"
E920_BOARD_DIGEST=$(sha256sum evidence/board.json | cut -d" " -f1)
export E920_BOARD_DIGEST
"$CAM" -B "$T/artwork.py" evidence/board.json "$@"
if [[ -n "${E920_DEEP_STAGE:-}" ]]; then
    mkdir -p previous/evidence
    cp -a "$E/controls/117/cad" previous/cad
    (cd previous && "$PY" ../extract.py)
    "$CAM" -B "$E/buck/input_tvslead.py" evidence/board.json previous/evidence/board.json "$work"
    cmp "$work/watch-tvslead-HOLD.csv" "$E/buck/watch-tvslead-HOLD.csv"
    python3 -B "$T/parallel.py" evidence/board.json "$work/watch-tvslead-HOLD.csv"
    for cmd in ft_check input_native watch_check edition relay_check shape_check; do
        (cd "$E/buck" && python3 -B "$cmd.py")
    done
    cmp "$E/cad/GR86_Rev1.kicad_pcb" issued.kicad_pcb
    python3 -B "$T/verify.py" --native native.xml
    exit 0
fi
run_phase heat-supply - "$CAM" -B "$T/supply.py" evidence/board.json "$@"
run_phase heat-grid - "$CAM" -B "$T/grid.py" evidence/board.json "$@" &
board=$!
run_phase heat-sinks - "$CAM" -B "$T/sinks.py" evidence/board.json "$@" &
sinks=$!
a=0
wait "$board" || a=1
wait "$sinks" || a=1
test "$a" = 0
cmp "$E/cad/GR86_Rev1.kicad_pcb" issued.kicad_pcb
for study in chassis lid extension transfer; do
    run_phase "heat-$study" - "$CAM" -B "$T/$study.py" evidence/board.json "$@"
done
if test -n "$mode"; then
    bash "$E/buck/native_pwm.sh" evidence/board.json "$mode"
else
    bash "$E/buck/native_pwm.sh" evidence/board.json
fi
cmp "$E/cad/GR86_Rev1.kicad_pcb" issued.kicad_pcb
python3 -B "$T/verify.py" --native native.xml "$@"
