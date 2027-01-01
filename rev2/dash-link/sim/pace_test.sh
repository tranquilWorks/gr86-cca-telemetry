#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"/..
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
protocol=../qualification/E920/firmware-source/firmware/rev1/cca_telemetry/src/protocol
"${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all \
    -I dash_link -I ../qualification/E9/display/dash -I "$protocol" \
    dash_link/{pace,pace_render,monitor_text,lap_timer}.cpp sim/pace_test.cpp -o "$work/pace"
output=${1:-$work}
mkdir -p "$output"
(cd "$output" && "$work/pace")
