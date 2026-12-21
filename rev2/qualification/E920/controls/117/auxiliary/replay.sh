#!/usr/bin/env bash
# Keep the superseded U151 candidate in an isolated old-style tree. Both lots HOLD.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bundle=$(dirname "$here")
base=$(cd "$bundle/../.." && pwd)
root=$(cd "$base/../.." && pwd)
test -f "$bundle/cad/GR86_Rev1.kicad_pcb"
test -f "$root/qualification/E917/checks/native.xml"
test -f "$root/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py"
case "${1-}" in
  --full) phases=(--jobs "${JOBS:-3}" --legacy)
          oscillator=(--jobs "${JOBS:-3}" --connected)
          : "${PY:?KiCad Python 9}" "${CAM:?NumPy and Shapely Python}" "${NGSPICE:?ngspice 39}" ;;
  ""|--quick) phases=(--quick); oscillator=(--quick --connected) ;;
  *) echo "Choose --quick or --full" >&2; exit 2 ;;
esac
overlay=$(mktemp -d)
trap 'rm -rf -- "$overlay"' EXIT
mkdir "$overlay/qualification"
cp -a "$bundle" "$overlay/qualification/E920"
cp "$base/design/foil.cpp" "$base/design/foil.py" "$overlay/qualification/E920/design/"
ln -s "$root/reviews" "$overlay/reviews"
for rev in E912 E917 E918 E919; do
  ln -s "$root/qualification/$rev" "$overlay/qualification/$rev"
done
if ! test -e "$overlay/qualification/E920/firmware-source"; then
  ln -s "$base/firmware-source" "$overlay/qualification/E920/firmware-source"
fi
cd "$overlay/qualification/E920/auxiliary"
python3 -B routed.py "${phases[@]}"
python3 -B clock_replay.py "${oscillator[@]}"
