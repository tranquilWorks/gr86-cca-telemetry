#!/bin/bash
set -eu
cd "$(dirname "$0")"
p=../firmware-source/firmware/rev1/cca_telemetry/src/protocol
exe=$(mktemp)
trap 'rm -f "$exe"' EXIT
c++ -std=c++17 -I"$p" -Wall -Wextra -Werror -fsanitize=undefined emulator.cpp "$p"/{endpoint,live,frame}.cpp -o "$exe"
"$exe"

c++ -std=c++17 -Idash -I"$p" -Wall -Wextra -Werror -fsanitize=undefined age.cpp "$p"/{endpoint,live,frame}.cpp -o "$exe"
"$exe"
tests=../firmware-source/firmware/rev1/tests
c++ -std=c++17 -DTEST_DASH -Idash -I"$p" -I"$tests" -Wall -Wextra -Werror -fsanitize=undefined "$tests/test_monitor.cpp" "$p/../monitor.cpp" "$p/frame.cpp" -o "$exe"
"$exe"
echo "PASS Monitor negotiation to dash decoder, expiry, partial, disconnect, loss and same-boot reconnect"
