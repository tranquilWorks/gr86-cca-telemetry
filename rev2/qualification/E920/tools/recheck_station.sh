#!/usr/bin/env bash
# Offline E9.20 retest. Start from an isolated worktree with current CAD, DRC,
# checks/native.xml, parts.json and signed-off engineering inputs. No I/O to hardware.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
unset GR86_I05_CUSTODY GR86_A08_RAW PYTHONOPTIMIZE PYTHONUNBUFFERED
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
usage() {
  cat <<'HELP'
Usage: bash tools/recheck_station.sh [--quick | [--record] [--rebuild]]
       --quick     Check bound records, ledger, prices, products, images and inspection.
                   Omit CAD exports, fresh builds, host campaign and staged station.
       --record    Refresh HOLD tables, identity, blank forms and dry transcripts
                   after an intentional E920 board or tested input change.
       --rebuild   Also compile two independent logger copies and one display
                   in scratch. Compare binaries, disassembly and full readbacks.
Default behavior checks existing records, all host fault injections and the full
station without regenerating them. No mode updates firmware binaries or permits
production. Both lots remain on HOLD. See factory/README.md, images/README.md
and inspection/README.md for tools, versions and independent hardware gates.
Set TMPDIR to external scratch. Set K9 and K10 to their KiCad CLI executables,
PY to the KiCad 9 Python interpreter and CAM to Python with Gerbonara and Shapely.
For --rebuild also set ARDUINO_CLI, ARDUINO_CLI_CONFIG, ESP32_CORE and
ESP32_TOOLS to the pinned CLI, YAML, hardware/esp32/3.3.6 and Arduino ESP32 tools.
HELP
}
write=()
record=()
rebuild=0
quick=0
for arg in "$@"; do
  case "$arg" in
    --quick) quick=1 ;;
    --record) write=(--write); record=(--record) ;;
    --rebuild) rebuild=1 ;;
    --help|-h) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done
if ((quick)); then
  (( !rebuild && !${#record[@]} )) || { usage >&2; exit 2; }
  sha256sum --quiet -c inspection/inspection-HOLD.sha256
  for entry in images/verify operator/product factory/ledger factory/intake factory/rfq; do
    python3 -B "$entry.py"
  done
  python3 -B inspection/verify.py --quick
  printf 'Verified bound records only. Both lots on HOLD.\n'
  exit 0
fi
: "${TMPDIR:?}" "${K9:?}" "${K10:?}" "${PY:?}" "${CAM:?}"
[[ -d "$TMPDIR" && -w "$TMPDIR" ]]
for exe in "$K9" "$K10" "$PY" "$CAM" python3 g++ openssl patch; do command -v "$exe" > /dev/null; done
if ((rebuild)); then
  : "${ARDUINO_CLI:?}" "${ARDUINO_CLI_CONFIG:?}" "${ESP32_CORE:?}" "${ESP32_TOOLS:?}"
fi
if (( ! ${#record[@]} )); then
  sha256sum --quiet -c inspection/inspection-HOLD.sha256
fi
python3 -B images/verify.py
python3 -B recorder/dropouts.py
python3 -B recorder/recovery.py
python3 -B recorder/rollover.py
python3 -B recorder/continuity.py
python3 -B recorder/retirement.py
python3 -B recorder/publication.py
python3 -B recorder/debounce.py
python3 -B recorder/priority.py
python3 -B recorder/phase.py
python3 -B recorder/receive.py
python3 -B recorder/parking.py
python3 -B recorder/card_trip.py
python3 -B recorder/withdrawal.py
python3 -B recorder/oil.py
bash firmware-source/firmware/rev1/check.sh
bash ../E9/display/test.sh
if ((rebuild)); then
  work=$(mktemp -d "$TMPDIR/gr86-recheck.XXXXXXXX")
  trap 'rm -rf -- "$work"' EXIT
  cp -a firmware-source "$work/"
  FIRMWARE_BUILD_DIR="$work/a" BUILD_JOBS=3 bash firmware-source/firmware/rev1/build.sh
  FIRMWARE_BUILD_DIR="$work/b" BUILD_JOBS=1 bash "$work/firmware-source/firmware/rev1/build.sh"
  DISPLAY_CLI="$ARDUINO_CLI" DISPLAY_CONFIG="$ARDUINO_CLI_CONFIG" bash ../E9/display/build.sh "$work/display"
  init="$ESP32_CORE/tools/partitions/boot_app0.bin"
  python3 -B images/verify.py --build "$work/a" --init "$init" | cmp - images/build-check-HOLD.txt
  python3 -B images/rebuild.py "$work/a" "$work/b" "$work/display" "$init"
  for side in a b; do
    python3 -B auxiliary/slot_driver.py "$work/$side/cca_telemetry.ino.elf" "$ESP32_TOOLS"
    python3 -B images/route.py "$work/$side/cca_telemetry.ino.elf" "$ESP32_TOOLS"
    python3 -B images/worker_lock.py "$work/$side/cca_telemetry.ino.elf" "$ESP32_TOOLS"
  done
fi
for step in ledger intake readback rfq; do
  python3 -B "factory/$step.py" "${write[@]}"
done
bash access/replay.sh "${write[@]}"
python3 -B operator/product.py "${write[@]}"
if (( ${#record[@]} )); then
  python3 -B tools/bench.py --write
fi
python3 -B inspection/verify.py "${record[@]}"
sha256sum --quiet -c inspection/inspection-HOLD.sha256
printf 'Offline records checked. Both lots HOLD. No manufacturing authority.\n'
