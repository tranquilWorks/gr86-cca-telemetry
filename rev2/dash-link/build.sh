#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
output=${1:?Supply a build directory}
mkdir -p "$output"
output=$(cd "$output" && pwd -P)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
issued="$here/../qualification/E9/display/dash"
source=$(cd "$here/../qualification/E920/firmware-source" && pwd -P)
target=${2:-dash_link}
case "$target" in
    dash_link)
        cp -R "$here/dash_link" "$work/"
        cp "$issued/dash.ino" "$work/dash_link/issued_wired.inc"
        cp "$issued"/{dash.h,glyphs.h} "$work/dash_link/"
        cp "$source"/firmware/rev1/cca_telemetry/src/protocol/{frame.h,frame.cpp,rev1_wire.h} "$work/dash_link/"
        board='FlashSize=16M,PSRAM=opi,PartitionScheme=default_8MB'
        ;;
    bench_cca)
        cp -R "$here/bench_cca" "$work/"
        python3 "$here/stage.py" "$work/bench_cca"
        board='FlashSize=8M,PSRAM=disabled,PartitionScheme=default_8MB'
        ;;
    *) echo "Use dash_link or bench_cca" >&2; exit 2 ;;
esac
cp "$here/bench_wire.h" "$work/$target/"
cli=( "${ARDUINO_CLI:-arduino-cli}" )
if [[ -n "${ARDUINO_CLI_CONFIG:-}" ]]; then cli+=( --config-file "$ARDUINO_CLI_CONFIG" ); fi
"${cli[@]}" core list | awk '$1=="esp32:esp32" && $2=="3.3.6"{ok=1} END{exit !ok}'
grep -Fx 'version=2.3.6' "$source/libraries/NimBLE-Arduino/library.properties"
fqbn="esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,$board"
export SOURCE_DATE_EPOCH=1796515200
cd "$work/$target"
props=$("${cli[@]}" compile --show-properties=expanded --fqbn "$fqbn" .)
core=$(sed -n 's/^runtime.platform.path=//p' <<<"$props")
test -f "$core/tools/partitions/boot_app0.bin"
packages=$(cd "$core/../../../.." && pwd -P)
prefix=""
for map in "$packages=/arduino/packages" "$source=/gr86/logger" "$work=/gr86/display"; do
    prefix+=" \"-ffile-prefix-map=/$map\" \"-ffile-prefix-map=$map\""
done
"${cli[@]}" compile --jobs "${BUILD_JOBS:-4}" --fqbn "$fqbn" \
    --build-property "compiler.c.extra_flags=$prefix" --build-property "compiler.cpp.extra_flags=$prefix" \
    --build-property "compiler.S.extra_flags=$prefix" --library "$source/libraries/NimBLE-Arduino" \
    --build-path "$work/build" --output-dir "$output" .
python3 "$here/bench_package.py" "$output" "$work/build/flash_args" "$core/tools/partitions/boot_app0.bin" "$target"
