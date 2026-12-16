#!/usr/bin/env bash
# Characterization only. No upload, device access or release output.
set -euo pipefail
cd "$(dirname "$0")"
out=$(realpath -m "${1:?supply an empty directory outside E9}")
case "$out/" in "$(realpath ../../..)"/?*) echo "Keep bench builds outside E9" >&2;exit 2;; esac
mkdir "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export SOURCE_DATE_EPOCH=1796515200
cli="${DISPLAY_CLI:-arduino-cli}"
python3 stage.py "$tmp/observe"
flags="-ffile-prefix-map=$tmp=/gr86-observe -ffile-prefix-map=/$tmp=/gr86-observe -ffile-prefix-map=$PWD=/gr86-trace"
"$cli" --config-file "$DISPLAY_CONFIG" core list | grep -E '^esp32:esp32 +3\.3\.6 '
"$cli" --config-file "$DISPLAY_CONFIG" compile \
  --build-property "compiler.c.extra_flags=$flags" \
  --build-property "compiler.cpp.extra_flags=$flags" \
  --build-property "compiler.S.extra_flags=$flags" --build-path "$tmp/build" --jobs 6 \
  --fqbn 'esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=16M,PSRAM=opi,PartitionScheme=default_8MB' \
  --output-dir "$out" "$tmp/observe"
python3 identify.py "$out" "$tmp/observe"
cmp "$out/profile.json" profile.json
cmp "$out/observe.ino.bin" GR86RX10-bench-only.bin
echo 'PASS bench-only application, ELF, partition and staged-source identities'
