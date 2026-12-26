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
link_dir=$(mktemp -d /tmp/gr86-sd.XXXXXXXX)
trap 'rm -rf -- "$build_dir" "$link_dir"' EXIT
# Both spellings occur in Arduino-generated compiler paths on Linux.
prefix_flags=""
for mapping in "$root=/gr86-src" "$build_dir=/gr86-build"; do
  prefix_flags+=" \"-ffile-prefix-map=/$mapping\" \"-ffile-prefix-map=$mapping\""
done
# GCC includes its working directory in ELF debug information. The ESP image
# embeds the ELF digest, so invoking the script from outside the checkout matters.
cd -- "$root"
# Keep the pinned IDF archive untouched. Preserve its helper under an
# alias in a temporary link input so the source override can delegate
# source selection and all native clock bookkeeping. No instruction patch.
props=$("${cli[@]}" compile --show-properties=expanded --fqbn "$fqbn" "$root/firmware/rev1/cca_telemetry")
sdk=$(sed -n 's/^compiler.sdk.path=//p' <<<"$props")
prefix=$(sed -n 's/^compiler.path=//p' <<<"$props")$(sed -n 's/^compiler.prefix=//p' <<<"$props")
archive="$sdk/lib/libesp_driver_sdmmc.a"
check_input() {
  [[ $(sha256sum -- "$1" | cut -d' ' -f1) == "$2" ]] || {
    echo "Unreviewed SDMMC input: $1" >&2
    exit 1
  }
}
check_input "$archive" 15157a1c1be09f29a811858f840557eae7099260cca317eaf98a25516125fcd0
check_input "$sdk/include/soc/esp32s3/register/soc/sdmmc_struct.h" 4c2f873d588245927ee19e6f32b55cdb2f84713ff8c1cf973b6492573069d347
check_input "$sdk/include/hal/esp32s3/include/hal/sdmmc_ll.h" fc4e9d66a847a4203387c30d0c570f358568d75392babf8cc30b6db5a40f6f1d
"${prefix}ar" p "$archive" sdmmc_host.c.obj > "$link_dir/native.o"
check_input "$link_dir/native.o" bf7e3a4931d48729931ccc665d5729e400d624dce06c8cea38936acb88768778
"${prefix}objcopy" --weaken-symbol=sdmmc_host_get_clk_dividers \
  --add-symbol=gr86_native_sdmmc_dividers=.text.sdmmc_host_get_clk_dividers:0,global,function \
  --weaken-symbol=sdmmc_host_start_command \
  --add-symbol=gr86_native_sdmmc_start=.text.sdmmc_host_start_command:0,global,function \
  --redefine-sym=gpio_reset_pin=gr86_sd_pin_reset \
  "$link_dir/native.o" "$link_dir/host.o"
check_input "$link_dir/host.o" 51f5a5c8cceca28747bd53951dd6ff2ea59462cfa5c867ca255acd38e9690687
"${cli[@]}" compile --fqbn "$fqbn" --warnings all --jobs "${BUILD_JOBS:-4}" \
  --build-property "compiler.c.extra_flags=$prefix_flags" \
  --build-property "compiler.cpp.extra_flags=$prefix_flags -DGR86_E9 -DGR86_SOURCE_ID=0x${source_id:0:16}ULL" \
  --build-property "compiler.S.extra_flags=$prefix_flags" \
  --build-property "compiler.c.elf.extra_flags=$link_dir/host.o" \
  --library "$root/libraries/NimBLE-Arduino" --build-path "$build_dir" \
  "$root/firmware/rev1/cca_telemetry"

# A build using the unmodified driver's narrow phase must not be issued.
# Confirm the effective Xtensa call path, including delegation to IDF.
python3 - "${prefix}objdump" "$build_dir/cca_telemetry.ino.elf" <<'PYTHON'
import subprocess
import sys

tool, elf = sys.argv[1:]
for caller, callee in (
        ("configure_pin$isra$0", "gr86_sd_pin_reset"),
        ("reset_pin_if_valid", "gr86_sd_pin_reset"),
        ("sdmmc_host_clock_update_command", "sdmmc_host_start_command"),
        ("sdmmc_host_start_command", "gr86_native_sdmmc_start"),
        ("sdmmc_host_set_card_clk", "sdmmc_host_get_clk_dividers"),
        ("sdmmc_host_get_clk_dividers", "gr86_native_sdmmc_dividers")):
    output = subprocess.check_output([tool, "-d", "--disassemble=" + caller, elf], text=True)
    calls = [line for line in output.splitlines() if "\tcall8\t" in line and "<"+callee+">" in line]
    if len(calls) != 1:
        raise SystemExit("Unverified SD clock call from " + caller + " to " + callee)
    print("Verified " + caller + " calls " + callee)
PYTHON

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
