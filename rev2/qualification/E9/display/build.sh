#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
cli="${DISPLAY_CLI:-arduino-cli}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -r dash "$tmp/"
cp ../firmware-source/firmware/rev1/cca_telemetry/src/protocol/{frame.h,frame.cpp,rev1_wire.h} "$tmp/dash/"
"$cli" --config-file "$DISPLAY_CONFIG" core list | grep -E '^esp32:esp32 +3\.3\.6 '
"$cli" --config-file "$DISPLAY_CONFIG" compile --build-path "$tmp/build" --jobs 8 --fqbn 'esp32:esp32:esp32s3:USBMode=default,CDCOnBoot=default,FlashSize=16M,PSRAM=opi,PartitionScheme=default_8MB' --output-dir "$1" "$tmp/dash"
