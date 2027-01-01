#!/usr/bin/env bash
set -euo pipefail
base=$(cd "$(dirname "$0")"/.. && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
protocol="$base/../qualification/E920/firmware-source/firmware/rev1/cca_telemetry/src/protocol"
"${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror -O2 \
    -I "$base/dash_link" -I "$base/../qualification/E9/display/dash" -I "$protocol" \
    "$base"/dash_link/{pace,pace_render,monitor_text,lap_timer}.cpp "$base/sim/pace_compare.cpp" -o "$work/compare"
"$work/compare" "$@"
