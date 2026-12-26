#!/usr/bin/env bash
# Rebuild terminal matrices from the same filled K9 board as thermal/replay.sh.
# No arguments beyond board.json checks native geometry and issued waveforms.
set -euo pipefail
unset PYTHONOPTIMIZE
: "${CAM:?pinned CAM Python}" "${PY:?KiCad 9 Python}"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export SD_JOBS=${SD_JOBS:-2}
[[ "$SD_JOBS" =~ ^[1-4]$ ]] || { echo 'use SD_JOBS=1 through 4' >&2; exit 2; }
board=$(realpath "$1")
shift
case "${*:-}" in ""|--write|--deep) ;; *) echo 'usage buck/native_pwm.sh board.json [--write|--deep]' >&2; exit 2;; esac
cd "$(dirname "$0")"
source ../thermal/run-stage.sh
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
R=$(cd ../../../.. && pwd)
template="$R/rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py"
echo "7948bd41d594c1e1b0537e7908734516e46ba32c4980dbd4b5937bdd7d3c8af9  $template" | sha256sum --quiet -c -
mkdir -p "$work/previous/evidence"
sed 's/k.In2_Cu,k.B_Cu/k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu/' "$template" > "$work/previous/extract.py"
cp -a ../controls/117/cad "$work/previous/cad"
(cd "$work/previous" && "$PY" extract.py)
"$CAM" -B input_tvslead.py "$board" "$work/previous/evidence/board.json" "$work"
if test "$mode" = --write; then cp "$work/watch-tvslead-HOLD.csv" .; fi
cmp "$work/watch-tvslead-HOLD.csv" watch-tvslead-HOLD.csv
jobs=()
for width in 90 80; do
    out="$work/$width"
    mkdir "$out"
    (
        run_phase "$width-board" "$out" "$CAM" -B input_board.py "$board" "$out" ".$width"
        run_phase "$width-terms" "$out" "$CAM" -B input_terms.py "$board" "$out" ".$width"
        copy_group "$width"
    ) &
    jobs+=("$!")
done
a=0
for id in "${jobs[@]}"; do wait "$id" || a=1; done
test "$a" = 0
if test -n "$mode"; then
    for width in 90 80; do
        out="$work/$width"
        options=()
        if test "$width" = 80; then options=(detail); fi
        run_phase "$width-network" "$out" "$CAM" -B input_network.py "$out"
        run_phase "$width-revised" "$out" "$CAM" -B input_revised.py "$out" "$out/run-revised" "${options[@]}"
        for task in tps mix socket recovery shape ft wear cards fold rearm refill rebound resistance stroke reverse wide-tps wide-mix wide-socket wide-recovery wide-shape; do
            echo "Native physical overlay $width $task"
            if [[ "$task" = wide-* ]]; then
                run_phase "$width-$task" "$out" "$CAM" -B input_wide.py "$out" "$out/run-$task" "${task#wide-}"
            else
                run_phase "$width-$task" "$out" "$CAM" -B "input_$task.py" "$out" "$out/run-$task"
            fi
            copy_group "$width"
        done
    done
    out="$work/80"
    mkdir "$out/gate"
    EN_JOBS=$SD_JOBS run_phase derate "$out/gate" python3 -B input_derate.py "$out/gate" "$out/gate-work" \
        19100 5100 2200 43200 20000000 1500 150 2870
    for task in life zener ingress; do
        run_phase "$task" "$out" python3 -B "input_$task.py" "$out" "$out/run-$task"
    done
    for task in relay shunt oil watch threshold kink edgecheck surge vin trip slow monitor pickup; do
        echo "Warning and inlet $task"
        run_phase "$task" "$out" "$CAM" -B "input_$task.py" "$out" "$out/run-$task"
    done
    run_phase sensorac "$out" "$CAM" -B input_sensorac.py "$out" "$out/run-sensorac" "$board"
    run_phase risefloor "$out" python3 -B input_risefloor.py "$out"
    run_phase trim "$out" python3 -B input_trim.py "$out"
    for kind in pilot damping; do
        run_phase "$kind" "$out" "$CAM" -B input_clamp.py "$out" "$out/run-clamp-$kind" "$kind"
    done
    cp "$work/watch-tvslead-HOLD.csv" "$out"
    # Independent runs below read only the extracted geometry and immutable
    # upstream witnesses. Each has its own directory, table and subprocess.
    python3 -B input_bundle.py "$out"
    for path in "$out"/watch-*-HOLD.csv "$out"/gate/*-HOLD.csv; do
        target=${path#"$out/"}
        if test "$mode" = --write; then cp "$path" "$target"; fi
        cmp "$path" "$target"
    done
    z=()
    if test "$mode" = --write; then z=(--write); fi
    "$CAM" -B enable_margin.py --geometry "$board" --matrix "${z[@]}"
    "$CAM" -B port_path.py "$board" "${z[@]}"
    SD_JOBS=1 "$CAM" -B port_cold.py "$board" "${z[@]}"
    SD_JOBS=1 "$CAM" -B sensor_line.py "$board" "${z[@]}"
    SD_JOBS=1 "$CAM" -B sensor_edge.py "${z[@]}"
    for width in 80 90;do SD_JOBS=1 "$CAM" -B sensor_rectifier.py "$width" "${z[@]}";done
    SD_JOBS=1 "$CAM" -B sensor_options.py "$board" "${z[@]}"
    SD_JOBS=1 "$CAM" -B burden.py "${z[@]}"
    SD_JOBS=1 "$CAM" -B gps_loop.py "${z[@]}"
    SD_JOBS=1 "$CAM" -B gps_late.py "${z[@]}"
    SD_JOBS=1 "$CAM" -B sensor_trim.py "${z[@]}"
    if test "$mode" = --deep; then python3 -B run_filter.py --deep; fi
fi
if test "$mode" = --write; then python3 -B ft_check.py --write; else python3 -B ft_check.py; fi
for study in input_native watch_check edition relay_check; do
    if test "$mode" = --write; then python3 -B "$study.py" --write
    else python3 -B "$study.py"; fi
done
python3 -B shape_check.py
