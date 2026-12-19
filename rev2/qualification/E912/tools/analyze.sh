#!/bin/bash
# Generate the E9.12 engineering evidence. The work directory is private to a single checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export JOBS=${JOBS:-6}
[[ $# -ge 2 && $1 == /* && $JOBS =~ ^[1-9][0-9]*$ ]] || exit 2
work=$(realpath "$1")
shift
[[ -f "$work/evidence/board.json" && -f "$work/geometry.json" ]]
mkdir -p "$work/log" checks/{sensors,lines,display,regulator,power,protection,inputs} sourcing
run(){
    local tag=$1
    shift
    echo "Start $tag"
    if ! "$@" > "$work/log/$tag.txt" 2>&1; then
        echo "FAIL $tag"
        tail -25 "$work/log/$tag.txt"
        exit 1
    fi
    echo "PASS $tag"
}
for group in "$@";do
    case "$group" in
        base)
            run sourcing python3 tools/sourcing.py
            run test_sourcing python3 tools/test_sourcing.py
            run market python3 tools/market.py
            run protection python3 tools/protection.py
            run inlet "$CAM" tools/inlet.py "$work"
            run rectifier_fit "$CAM" tools/rectifier_fit.py "$work"
            run transients python3 tools/transients.py
            run retention python3 tools/retention.py
            run backup python3 tools/backup.py
            run storage python3 tools/storage.py
            run backup_cycles python3 tools/backup_cycles.py
            run sequence python3 tools/sequence.py
            run restart python3 tools/restart.py "$work"
            run analog python3 tools/analog.py
            run inputs "$CAM" tools/inputs.py
            run usb_window python3 tools/usb_window.py
            run display_link "$CAM" tools/display_link.py
            ;;
        geometry)
            run ceramic python3 tools/ceramic.py
            run tdk_fit "$CAM" tools/tdk_fit.py "$work"
            run sheet "$CAM" tools/sheet.py "$work"
            run foil "$CAM" tools/foil.py "$work"
            run extract "$CAM" tools/extract.py "$work"
            run channel "$CAM" tools/channel.py "$work"
            ;;
        paths)
            run distribution "$CAM" tools/distribution.py "$work"
            run gnss_power python3 tools/gnss_power.py
            run loom "$CAM" tools/loom.py "$work"
            ;;
        startup)
            run gates python3 tools/gates.py
            run handoff python3 tools/handoff.py
            run interruption python3 tools/interruption.py
            run crm "$CAM" tools/crm.py "$work"
            ;;
        sensors)
            run excitation "$CAM" tools/excitation.py "$work"
            run loop "$CAM" tools/loop.py
            run ffcompare "$CAM" tools/ffcompare.py
            run stages python3 tools/stages.py
            run reservoir "$CAM" tools/reservoir.py "$work"
            run unload "$CAM" tools/unload.py
            ;;
        *) echo "Unknown group $group" >&2; exit 2 ;;
    esac
done
