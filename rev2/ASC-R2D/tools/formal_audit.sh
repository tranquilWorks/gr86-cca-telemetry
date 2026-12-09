#!/usr/bin/env bash
set -euo pipefail
issue=$(cd "$(dirname "$0")/.." && pwd)
work=$(realpath -m "${1:?use a fresh external directory}")
[[ ! -e "$work" && "$work" != "$issue/"* ]] || exit 2
: "${PCB_ASSURANCE_SRC:?}" "${KICAD_CLI:?}" "${KICAD10_CLI:?}" "${KICAD10_PYTHON:?}" "${CAM_PYTHON:?}"
mkdir -p "$work/framework"
cd "$issue"
export PYTHONDONTWRITEBYTECODE=1
python3 - "$PCB_ASSURANCE_SRC/pcb_assure/native.py" <<'PY'
from pathlib import Path
from hashlib import sha256
import sys
assert sha256(Path(sys.argv[1]).read_bytes()).hexdigest()=="b69b033bf2691d9a454ad019e923b2abcb909f73800fad8d82eeb5fa42a8e36e"
PY
cp -r "$PCB_ASSURANCE_SRC/pcb_assure" "$work/framework/"
patch --silent -p1 -d "$work/framework" -i "$issue/tools/assurance/physical-pads.patch"
export PATH="$(dirname "$KICAD10_CLI"):$PATH"
export PCB_ASSURE_PHYSICAL_HELPER="$issue/tools/check_physical_pads.py" PCB_ASSURE_KICAD_PYTHON="$KICAD10_PYTHON"
assure() {
    "$CAM_PYTHON" -c 'import sys;sys.path.insert(0,sys.argv.pop(1));from pcb_assure.cli import main;sys.exit(main())' "$work/framework" "$@"
}
record_args=()
if [[ -n ${QUALIFICATION_RECORDS:-} ]]; then record_args+=(--records "$QUALIFICATION_RECORDS"); fi
python3 tools/assurance_inputs.py "$work/intake" "$(dirname "$KICAD_CLI")" "$(dirname "$KICAD10_CLI")" "${record_args[@]}"
status=0
assure audit --project "$work/intake/inputs" --out "$work/sealed" >"$work/verdict.json" || status=$?
[[ $status == 0 || $status == 1 || $status == 3 ]] || exit "$status"
mkdir -p verification/assurance
assure verify-evidence --run "$work/sealed" > verification/assurance/integrity.json
"$KICAD10_PYTHON" tools/check_unnumbered_pads.py "$work/sealed" cad/GR86_Rev1.kicad_pcb >verification/assurance/physical-pads.json
for name in SUMMARY.md findings.json summary.json requirement-results.json tool-versions.json; do
    cp "$work/sealed/$name" "verification/assurance/$name"
done
python3 tools/assurance_archive.py pack "$work/sealed" --archive "$work/new-run.tar.xz"
mv "$work/new-run.tar.xz" verification/assurance/sealed-run.tar.xz

