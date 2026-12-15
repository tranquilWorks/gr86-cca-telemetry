#!/bin/bash
set -eu
cd "$(dirname "$0")"
p=../firmware-source/firmware/rev1/cca_telemetry/src/protocol
exe=$(mktemp)
trap 'rm -f "$exe"' EXIT
c++ -std=c++17 -I"$p" -Wall -Wextra -Werror -fsanitize=undefined emulator.cpp "$p"/{endpoint,live,frame}.cpp -o "$exe"
"$exe"
