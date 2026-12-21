#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# Resolve caller-relative overrides before fixing the compiler working directory.
if ! cli_program=$(command -v -- "${ARDUINO_CLI:-arduino-cli}"); then
  echo "Arduino CLI was not found: ${ARDUINO_CLI:-arduino-cli}" >&2
  exit 1
fi
[[ $cli_program == /* ]] || cli_program="$PWD/$cli_program"
cli=( "$cli_program" )
if [[ -n ${ARDUINO_CLI_CONFIG:-} ]]; then
  cli_config=$ARDUINO_CLI_CONFIG
  [[ $cli_config == /* ]] || cli_config="$PWD/$cli_config"
  cli+=(--config-file "$cli_config")
fi
# Arduino-ESP32 3.3.6 and this repository's NimBLE-Arduino 2.3.6.
if ! "${cli[@]}" core list | awk '$1=="esp32:esp32" && $2=="3.3.6"{ok=1} END{exit !ok}'; then
  echo "Install esp32:esp32@3.3.6 with arduino-cli." >&2
  exit 1
fi
fqbn='esp32:esp32:esp32s3:USBMode=default,CDCOnBoot=default,MSCOnBoot=default,DFUOnBoot=default,UploadMode=default,CPUFreq=160,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,DebugLevel=none,PSRAM=enabled,LoopCore=1,EventsCore=1,EraseFlash=none,UploadSpeed=115200'
source_id=$(python3 "$root/firmware/rev1/tools/build_source_id.py")
echo "GR1 build input SHA-256 $source_id"
# Arduino core diagnostics embed compiler date/time. Use the date of the
# integrated development baseline so two checkouts build the same image.
export SOURCE_DATE_EPOCH=1796515200
output_dir=${FIRMWARE_BUILD_DIR:-${TMPDIR:-/tmp}/gr86-rev1-build}
mkdir -p -- "$output_dir"
output_dir=$(cd -- "$output_dir" && pwd -P)
# CLI 1.3.1 changes link order above 30,000 characters of object paths.
# A fixed-length, real scratch path keeps the selected link mode independent
# of the requested artifact destination. The CLI resolves symlinks.
build_dir=$(mktemp -d /tmp/gr86-fw.XXXXXXXX)
trap 'rm -rf -- "$build_dir"' EXIT
# Both spellings occur in Arduino-generated compiler paths on Linux.
prefix_flags=""
for mapping in "$root=/gr86-src" "$build_dir=/gr86-build"; do
  prefix_flags+=" \"-ffile-prefix-map=/$mapping\" \"-ffile-prefix-map=$mapping\""
done
# GCC includes its working directory in ELF debug information. The ESP image
# embeds the ELF digest, so invoking the script from outside the checkout matters.
cd -- "$root"
"${cli[@]}" compile --fqbn "$fqbn" --warnings all --jobs "${BUILD_JOBS:-4}" \
  --build-property "compiler.c.extra_flags=$prefix_flags" \
  --build-property "compiler.cpp.extra_flags=$prefix_flags -DGR86_E9 -DGR86_SOURCE_ID=0x${source_id:0:16}ULL" \
  --build-property "compiler.S.extra_flags=$prefix_flags" \
  --library "$root/libraries/NimBLE-Arduino" --build-path "$build_dir" \
  "$root/firmware/rev1/cca_telemetry"

# The CLI export switch also writes under the source sketch. Publish the full
# successful build here so binaries and intermediate objects remain available.
cp -R -- "$build_dir/." "$output_dir/"
python3 - "$build_dir" "$output_dir" <<'PYTHON'
import json
from pathlib import Path
import sys

scratch, output = sys.argv[1:]
database = Path(output) / "compile_commands.json"
commands = json.loads(database.read_text())
for command in commands:
    for field in ("directory", "file", "output", "command"):
        if field in command:
            command[field] = command[field].replace(scratch, output)
    if "arguments" in command:
        command["arguments"] = [arg.replace(scratch, output) for arg in command["arguments"]]
database.write_text(json.dumps(commands, indent=2) + "\n")
PYTHON
