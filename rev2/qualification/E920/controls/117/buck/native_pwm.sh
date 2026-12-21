#!/usr/bin/env bash
# Rebuild terminal matrices from the same filled K9 board as thermal/replay.sh.
# No arguments beyond board.json checks native geometry and issued waveforms.
set -euo pipefail
unset PYTHONOPTIMIZE
: "${CAM:?pinned CAM Python}"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export SD_JOBS=${SD_JOBS:-2}
[[ "$SD_JOBS" =~ ^[1-4]$ ]] || { echo 'use SD_JOBS=1 through 4' >&2; exit 2; }
board=$(realpath "$1")
shift
case "${*:-}" in ""|--write|--deep) ;; *) echo 'usage buck/native_pwm.sh board.json [--write|--deep]' >&2; exit 2;; esac
cd "$(dirname "$0")"
python3 -B -c 'import rebuild;rebuild.pins()'
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
copy_group() {
    local w="$1" name target
    for name in "$work/$w"/pwm-*-HOLD.csv; do
        target=${name##*/}
        if test "$w" = 80; then target=pwm80-${target#pwm-}; fi
        if test "${mode:-}" = --write; then cp "$name" "$target"; fi
        cmp "$name" "$target"
    done
}
mode=${1:-}
jobs=()
for width in 90 80; do
    out="$work/$width"
    mkdir "$out"
    (
        "$CAM" -B input_board.py "$board" "$out" ".$width"
        "$CAM" -B input_terms.py "$board" "$out" ".$width"
        copy_group "$width"
    ) &
    jobs+=("$!")
done
a=0
for id in "${jobs[@]}"; do wait "$id" || a=1; done
test "$a" = 0
if test -n "$mode"; then
    # Match the packet sweep to the issued train, including the historical
    # no-delay control. Preserve results across independent sub-studies.
    for task in network sync pfm launch recovery bias; do
        if test "$task" = pfm; then cp ../auxiliary/sync-train-HOLD.csv "$work/packets"; fi
        for width in 90 80; do
            out="$work/$width"
            echo "Input $task $width"
            case "$task" in
                network) "$CAM" -B input_network.py "$out" ;;
                launch) "$CAM" -B input_launch.py "$out" "$out/run" series ;;
                *) "$CAM" -B "input_$task.py" "$out" "$out/run-$task" ;;
            esac
            copy_group "$width"
        done
    done
fi
if test -n "$mode"; then cmp "$work/packets" ../auxiliary/sync-train-HOLD.csv; fi
if test "$mode" = --write; then python3 -B input_native.py --write; else python3 -B input_native.py; fi
