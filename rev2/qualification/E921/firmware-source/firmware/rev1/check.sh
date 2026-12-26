#!/usr/bin/env bash
# Host checks for the integrated Rev1 image, file readers and wired interfaces.
set -euo pipefail
rev=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d "${TMPDIR:-/tmp}/gr86-rev1-host.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
python3 "$rev/tools/update_manifest.py"
python3 "$rev/tests/test_board_pins.py"
python3 "$rev/protocol/test_protocol.py"
python3 -m unittest discover -s "$rev/tests" -p 'test_*.py'
compiler=( "${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all )
for name in analog edge_queue; do
  "${compiler[@]}" "$rev/tests/test_$name.cpp" -o "$work/$name"
  "$work/$name"
  echo "$name checks passed"
done
"${compiler[@]}" "$rev/tests/test_monitor.cpp" "$rev/cca_telemetry/src/monitor.cpp" -o "$work/monitor"
"$work/monitor"
echo "RaceChrono Monitor state machine checks passed"
"${compiler[@]}" "$rev/tests/test_vehicle.cpp" "$rev/cca_telemetry/src/protocol/live.cpp" -o "$work/vehicle"
"$work/vehicle"
echo "Gen2 ASC profile, published frame examples and OEM sample age checks passed"
