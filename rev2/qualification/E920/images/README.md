# E9.20 offline image evidence · HOLD

Both lots remain on hold. No device was contacted or flashed. Use these files for engineering comparison only. Programming requires the reviewed board binding, station and operator sequence, blank-device evidence and independent approval.

The [source manifest](../firmware-source/firmware/rev1/SOURCE_MANIFEST.json) pins 58 logger inputs and the profile 7 H2 recipe. The [build check](build-check-HOLD.txt) verifies the entire 8 MiB Arduino merged output. The logger embeds source ID `34592db3afd2cf86` once at byte 200252, little endian. The 876,624-byte application leaves 2,465,712 bytes in its 0x330000-byte slot.

Two logger compilations used separate source trees, fresh build directories and different parallelism. The [comparison](rebuild-parity-HOLD.csv) checks the application, bootloader, partition table, flash arguments, ELF and entire merged file. The [display recipe](../../E9/display/build.sh) produced the same Waveshare 28141 image as the held display package, including the application, loader, partitions, full 16 MiB reconstruction and embedded ELF identity. The display has one new compilation, so its second-build column is empty. Its partition map uses the low 8 MiB. The [station clock](worker.csv) is a separate compiled host control.

## Verify the files

Run from E920. The 40 negative controls include older logger packages, applications and manifests, altered manifests and file contents, wrong targets, overlapping offsets, truncated readbacks and incorrect board profiles. The complete expected readback digests appear in the build check. A readback digest alone cannot establish device identity, blank state, fuse policy or power interlock behavior.

~~~bash
python3 -B images/verify.py
python3 -B images/flash_check.py logger --assembly ESP32-S3-N8R2/profile7/H2 --mib 8
python3 -B images/flash_check.py display --assembly 28141/ESP32-S3/OPI --mib 16
~~~

## Rebuild in scratch

Use Arduino CLI 1.3.1, esp32 core 3.3.6, the vendored NimBLE-Arduino 2.3.6 and the pinned build scripts. Set `ARDUINO_CLI` and `ARDUINO_CLI_CONFIG` to the local CLI and configuration. Set `ESP32_CORE` to the installed core directory ending in `esp32/3.3.6` and `TMPDIR` to an external scratch location. Each target stays in its own directory.

~~~bash
work="$(mktemp -d "$TMPDIR/gr86-images.XXXXXXXX")"
cp -a firmware-source "$work/"
FIRMWARE_BUILD_DIR="$work/a" BUILD_JOBS=3 bash firmware-source/firmware/rev1/build.sh
FIRMWARE_BUILD_DIR="$work/b" BUILD_JOBS=1 bash "$work/firmware-source/firmware/rev1/build.sh"
DISPLAY_CLI="$ARDUINO_CLI" DISPLAY_CONFIG="$ARDUINO_CLI_CONFIG" bash ../E9/display/build.sh "$work/display"
init="$ESP32_CORE/tools/partitions/boot_app0.bin"
python3 -B images/verify.py --build "$work/a" --init "$init"
python3 -B images/rebuild.py "$work/a" "$work/b" "$work/display" "$init"
for side in a b; do
    python3 -B auxiliary/slot_driver.py "$work/$side/cca_telemetry.ino.elf" "$ESP32_TOOLS"
    python3 -B images/route.py "$work/$side/cca_telemetry.ino.elf" "$ESP32_TOOLS"
done
~~~

The [linked route check](route.py) matches the ELF to the issued image and reproduces the [instruction addresses](matrix-HOLD.csv) on each build. It checks the [pinned slot initialization](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_sdmmc/src/sdmmc_host.c#L577-L779), the two mode-3 input calls before the first clock setup, the one-bit branch around extra channels and the later bus-width routine. The inactive CD and WP defaults skip the optional GPIO direction writes. Nine altered disassembly cases must fail. Run with `--record` on an independently reviewed new pair to refresh the address summary. Keep the [driver disassembly check](../auxiliary/slot_driver.py) alongside this check for both ELFs, with the installed ESP32 package tools directory as the second argument. The [build script](../firmware-source/firmware/rev1/build.sh) checks the archive, S3 register and HAL headers, and extracted driver object. The pinned Xtensa objcopy adds an alias for the original divider helper and permits a source-level override in a disposable object. No installed SDK files are edited or replaced. Only that temporary link input and the verified build receive the override. The recipe checks the actual ELF calls into the override and original helper. A direct IDE compile omitting these operations is unsupported. Requalify any change to the compiler, core or pins. See the [rate and phase controls](../recorder/README.md#sd-clock-controls).

The [rebuild comparator](rebuild.py) rejects shared logger outputs and compares each target to the issued files. Regeneration uses `verify.py --refresh` with the same build and initialization file, followed by `rebuild.py --record` with both logger builds and the display. A new design or firmware change needs reviewed pins, fresh binding of both packages, the traveler, station and inspection identities, and renewed qualification. Keep the [logger package](logger-blank-HOLD.zip) and [display package](display-blank-HOLD.zip) separate. Preserve all prior evidence and never use blank provisioning on a commissioned board.

## Publication check

The station's two-build replay runs [worker_lock.py](worker_lock.py) against both ELFs. Each must match the application descriptor. The [linked addresses](worker-lock-HOLD.csv) show the generation and permanent start latch under the same lock as the producer's first snapshot. The held path ends before the GPIO lease check. The [host ordering tests](../recorder/publication.py) cover the corresponding interrupted and delayed cases. These offline checks do not establish scheduling or timing on a physical board.
