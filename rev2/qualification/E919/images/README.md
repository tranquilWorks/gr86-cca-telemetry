# E9.19 offline images • HOLD

No flashing, purchase or production authorization. Use the [operator sequence](../operator/SEQUENCE.md) only after independent approval. A byte comparison cannot identify the attached unit, determine fuse policy, prove a power interlock or protect calibration on hardware.

The [checked build](build-check-HOLD.txt) compares the logger against all 8 MiB of the external Arduino merged output. An [independent rebuild](rebuild-parity-HOLD.csv) in a separate scratch checkout with one compiler job matched the application, bootloader, partition table, flash arguments and merged image byte for byte. The [input manifest](../firmware-source/firmware/rev1/SOURCE_MANIFEST.json) pins the sketch and build profile. The logger carries source ID `82605d1414cad94f` once at byte 199720, little endian. Its 870,784-byte application leaves 2,471,552 bytes in a 0x330000-byte slot. The [healthy worker capture](worker.csv) uses the same E9 worker in a compiled host fixture. The [inspection verifier](../inspection/verify.py) regenerates that fixture and binds its clock to both station paths.

The Waveshare 28141 display retains the E9 application and partition table. Its [held blank bundle](display-blank-HOLD.zip) is byte-identical to the [previously checked display](../../E914/operator/display-blank-HOLD.zip). No display source change or fresh display compilation is claimed. Reconstruct the entire 16 MiB blank display independently. Its partition map uses only the low 8 MiB.

Run these commands from E919. They operate on files only.

~~~bash
python3 -B images/verify.py
python3 -B images/flash_check.py logger --assembly ESP32-S3-N8R2/profile7/H2 --mib 8
python3 -B images/flash_check.py display --assembly 28141/ESP32-S3/OPI --mib 16
~~~

For a clean logger comparison use Arduino CLI 1.3.1, ESP32 core 3.3.6 and the vendored NimBLE-Arduino 2.3.6. Set TMPDIR outside the checkout and set ESP32_CORE to the installed hardware directory ending in esp32/3.3.6. The [build recipe](../firmware-source/firmware/rev1/build.sh) supports ARDUINO_CLI and ARDUINO_CLI_CONFIG. Verify a fresh output without writing to this directory.

~~~bash
export FIRMWARE_BUILD_DIR="$(mktemp -d "$TMPDIR/gr86-build.XXXXXXXX")"
bash firmware-source/firmware/rev1/build.sh
python3 -B images/verify.py --build "$FIRMWARE_BUILD_DIR" --init "$ESP32_CORE/tools/partitions/boot_app0.bin"
~~~

With the same inputs, `--refresh` regenerates only the pinned logger files and [offline challenge receipt](provisioning-HOLD.json). It refuses a changed merged image, application or profile. A real revision requires independent review of every changed pin, complete rebinding, renewed station verification and fresh physical qualification. Keep the [logger bundle](logger-blank-HOLD.zip) separate from the display bundle. Never use the factory blank procedure on a provisioned board.

The verifier checks whole-image SHA-256 trailers, flash headers, partition integrity, offsets, sizes, application identity, capacity, full blank reconstruction and 37 negative controls. These include a crossed bundle, an altered or missing component image, an old logger application and manifest, NVS overlap and incorrect full readbacks. The [native identity](../inspection/binding-HOLD.json) binds the offline inputs to the candidate population and traveler.
