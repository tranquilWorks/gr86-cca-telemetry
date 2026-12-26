#!/usr/bin/env bash
# No programmer, network operations or boot.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${TMPDIR:?}" "${ARDUINO_CLI:?}" "${ARDUINO_CLI_CONFIG:?}" "${ESP32_CORE:?}" "${ESP32_TOOLS:?}"
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d "$TMPDIR/gr86-build.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
cp -a firmware-source "$work/"
FIRMWARE_BUILD_DIR="$work/a" BUILD_JOBS="${GR86_THREADS:-3}" bash firmware-source/firmware/rev1/build.sh
FIRMWARE_BUILD_DIR="$work/b" BUILD_JOBS=1 bash "$work/firmware-source/firmware/rev1/build.sh"
for side in a b; do
  BUILD_JOBS="${GR86_THREADS:-3}" bash dash-link/build.sh "$work/box-$side" dash_link
  elf="$work/$side/cca_telemetry.ino.elf"
  python3 -B ../E920/auxiliary/slot_driver.py "$elf" "$ESP32_TOOLS" --app images/cca_telemetry.ino.bin
  python3 -B images/route.py "$elf" "$ESP32_TOOLS"
  python3 -B images/worker_lock.py "$elf" "$ESP32_TOOLS"
  python3 -B interfaces/silence.py "$work/$side"
done
init="$ESP32_CORE/tools/partitions/boot_app0.bin"
python3 -B images/verify.py --build "$work/a" --box "$work/box-a" --init "$init" | cmp - images/build-check-HOLD.txt
python3 -B images/rebuild.py "$work/a" "$work/b" "$work/box-a" "$work/box-b" "$init"
BUILD_JOBS="${GR86_THREADS:-3}" bash dash-link/build.sh "$work/sender" bench_cca
test "$(sha256sum "$work/sender/bench_cca.ino.bin" | cut -d' ' -f1)" = "$(cat images/sender-HOLD.sha256)"
bash characterize/build.sh "$work/observer"
printf 'Two logger and two BOX builds verified. Bench sender kept separate. HOLD.\n'
