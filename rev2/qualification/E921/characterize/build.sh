#!/usr/bin/env bash
# No programmer, port, network connection or release target.
set -euo pipefail
unset PYTHONOPTIMIZE
umask 077
cd "$(dirname "$0")"
export SOURCE_DATE_EPOCH=1796515200
out=$(realpath -m "${1:?supply a new external private directory}")
case "$out/" in "$(realpath ../../../..)"/?*) exit 2;; esac
mkdir "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 -B stage.py "$tmp/observe"
cli=( "${ARDUINO_CLI:?}" --config-file "${ARDUINO_CLI_CONFIG:?}" )
"${cli[@]}" core list | awk '$1=="esp32:esp32" && $2=="3.3.6"{ok=1} END{exit !ok}'
fqbn='esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=16M,PSRAM=opi,PartitionScheme=default_8MB'
props=$("${cli[@]}" compile --show-properties=expanded --fqbn "$fqbn" "$tmp/observe")
core=$(sed -n 's/^runtime.platform.path=//p' <<<"$props")
test -f "$core/tools/partitions/boot_app0.bin"
packages=$(cd "$core/../../../.." && pwd -P)
prefix=""
for map in "$packages=/arduino/packages" "$tmp=/gr86/observe" "$PWD=/gr86/characterize";do
    prefix+=" \"-ffile-prefix-map=/$map\" \"-ffile-prefix-map=$map\""
done
"${cli[@]}" compile --jobs "${GR86_THREADS:-3}" --fqbn "$fqbn" \
    --build-property "compiler.c.extra_flags=$prefix" --build-property "compiler.cpp.extra_flags=$prefix" \
    --build-property "compiler.S.extra_flags=$prefix" --build-path "$tmp/build" --output-dir "$out" "$tmp/observe"
python3 -B ../../E9/bench/first-article/trace/identify.py "$out" "$tmp/observe"
if test "${2:-}" = --stage;then exit 0;fi
cmp "$out/profile.json" profile.json
cmp "$out/observe.ino.bin" GR86RX10-bench-only.bin
echo 'PASS bench-only observer, separately rebuilt application, ELF digest and inputs'
