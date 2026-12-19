#!/bin/bash
# U121 qualification at the native XML and BOM. Work is outside the source tree.
# Each lane uses its own generated C++ and independent progress files.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export JOBS=${JOBS:-6}
[[ $# -eq 2 && $1 == /* && $JOBS =~ ^[1-9][0-9]*$ ]] || exit 2
lane=$2
case "$lane" in grid|coupled|startup|distributed) ;; *)exit 2 ;; esac
work=$(realpath -m "$1/$lane")
mkdir -p "$1" checks/regulator checks/power checks/protection
if [[ $lane == grid ]];then
    python3 tools/sweep.py "$work"
    exit
fi
if [[ ! -e "$work" ]];then
    python3 tools/power.py "$work" prepare
fi
cmp checks/native.xml "$work/evidence/native.xml"
cmp assembly/BOM.csv "$work/evidence/BOM.csv"
case "$lane" in
    coupled)
        for subset in full pilot aging;do
            python3 tools/isolation.py "$work" "$subset"
            python3 tools/bias_check.py "$work" "$subset"
        done
        python3 tools/bias_check.py "$work"
        ;;
    startup)
        python3 tools/inrush.py "$work"
        python3 tools/activation.py "$work"
        python3 tools/pickup.py "$work"
        "$CAM" tools/branch_spice.py "$work"
        ;;
    distributed)
        python3 tools/pair.py "$work"
        python3 tools/ramp_proof.py "$work"
        python3 tools/paired_leak.py "$work"
        python3 tools/trials.py "$work"
        python3 tools/feed.py "$work"
        "$CAM" tools/separate.py "$work"
        ;;
esac
echo "PASS $lane"
