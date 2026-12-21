#!/usr/bin/env bash
# Electrical PWM screens independent of PCB etch. Use native_pwm.sh for geometry.
set -euo pipefail
unset PYTHONOPTIMIZE
: "${CAM:?pinned CAM Python}"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export SD_JOBS=${SD_JOBS:-2}
[[ "$SD_JOBS" =~ ^[1-4]$ ]] || { echo 'use SD_JOBS=1 through 4' >&2; exit 2; }
case "${*:-}" in ""|--write) ;; *) echo 'usage buck/pwm.sh [--write]' >&2; exit 2;; esac
cd "$(dirname "$0")"
echo "9a3a7c79eb4b839f2ca69aa5c1d2c7499b584dc671c69213eb15203aab979bc8  $(command -v "${NGSPICE:-ngspice}")" | sha256sum --quiet -c -
"$CAM" -B -c 'from input_board import artwork;artwork.toolcheck()'
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
"$CAM" -B input_edges.py "$work"
"$CAM" -B input_spice.py "$work" "$work/ng"
"$CAM" -B input_coupled.py "$work" "$work/run"
for test in charger clock iso; do
    "$CAM" -B "input_$test.py" "$work" "$work/$test"
done
for test in drive filter; do
    "$CAM" -B "input_$test.py" "$work" "$work/$test"
done
python3 -B input_gate.py "$work"
test "$(find "$work" -maxdepth 1 -name 'pwm-*-HOLD.csv' | wc -l)" = 24
for item in "$work"/pwm-*-HOLD.csv; do
    if [[ ${1:-} == --write ]]; then cp "$item" .; fi
    cmp "$item" "${item##*/}"
done
python3 -B input_check.py --electrical
