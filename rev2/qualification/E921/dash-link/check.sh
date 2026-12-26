#!/usr/bin/env bash
# Verify both transports against the current E9.21 source tree.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
python3 -B "$here/sim/bridge_test.py"
python3 "$here/sim/run.py" --trace-out "${1:-$work/notifications.txt}" \
    --monitor-trace-out "${2:-$work/three-node.txt}"
logger="$here/../firmware-source/firmware/rev1"
protocol="$logger/cca_telemetry/src/protocol"
wired="$here/../display"
cxx=( "${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all
      "-I$protocol" "-I$wired/dash" )
for test in emulator age heartbeat; do
    "${cxx[@]}" "$wired/$test.cpp" "$protocol"/{endpoint,live,frame}.cpp -o "$work/$test"
    "$work/$test"
done
"${cxx[@]}" -DTEST_DASH -I"$logger/tests" "$logger/tests/test_monitor.cpp" "$protocol/../monitor.cpp" \
    "$protocol/frame.cpp" -o "$work/monitor"
"$work/monitor"
echo 'PASS E9.21 wired negotiation, pressure expiry, recorder status and RaceChrono Monitor forwarding'
