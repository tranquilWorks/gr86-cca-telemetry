# E9.22 firmware and calibration

Build from the repository, with the [E921 toolchain](../../E921/images/README.md). Use a new working directory outside Git. This folder contains the changed files. The preparation step copies the pinned E921 dependencies and applies these complete replacement files locally. Use this issue's manifest, PCB, pin assignment, calibration and tests together. Historical notes and sample captures copied alongside the tools have their original effectivity.

```sh
work=$(mktemp -d)
bash rev2/qualification/E922/firmware/prepare.sh "$work/gr86"
cd "$work/gr86/candidate"
export PYTHONDONTWRITEBYTECODE=1
bash firmware-source/firmware/rev1/check.sh
for probe in card_trip recovery dropouts parking read_faults oil
do
    python3 "recorder/$probe.py"
done
python3 interfaces/links.py
python3 display/rate.py
bash display/test.sh
bash dash-link/check.sh
FIRMWARE_BUILD_DIR="$work/logger" bash firmware-source/firmware/rev1/build.sh
bash dash-link/build.sh "$work/box" dash_link
```

GPIO47 now reads the retained SD permit. U601 P7 controls D605. The worker requires low before power, high after 90 ms and 20 ms more with the permit asserted. It checks the level on each access, rejects a falling permit even with lost interrupt delivery and refuses a late interrupt from an already cleared trip. A busy card can still lose recent unsynced writes. Test actual media.

The BOX still accepts the phone pressure channel. MONITOR shows “OIL VIA WIRE” because phone values carry no acquisition time. WIRED and HYBRID use the timed link. Do not use the phone as a pressure alarm or assume 20 updates per second at arbitrary phone delays. The second rendering in `monitor_cadence.h` deliberately reproduces the former unsafe indication as a control. Only the first rendering represents MONITOR.

The [half-duplex driver](firmware-source/firmware/rev1/cca_telemetry/src/protocol/ports.cpp) asserts GPIO21 for 16 µs before loading the first byte on GPIO35. The [ESP-IDF handler](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_uart/src/uart.c) asserts RTS at FIFO load and releases it after transmission. At 250 kbaud each bit takes 4 µs. Budget 10 µs for the slower [SN65HVD1781](https://www.ti.com/lit/ds/symlink/sn65hvd1781.pdf) enable condition. The 240 µs BOX reply delay and the 12 ms reply grant are unchanged. On a failed enqueue, return to receive without waiting for a TX interrupt. The link tests inject both assertion and enqueue errors during USB reconnects. The separate bench sender uses 17/18 on a spare dev kit.

The [integrated simulation](display/route-rate-HOLD.csv) meets the 20/s limit for oil and RPM in 187 service cases (minimum 21, worst 20-change interval 962 ms plus 26.008 ms allowance). The extra setup time moved two samples across draw boundaries in the old 4.97 ms test. The regression checks every wire event against its original time plus 16 µs and pins both preceding readings at frames 1321 and 1818. Both slow-render controls still fail at 15 and 19. Rejoin and CPU stalls can interrupt data. Confirm start bits, turnaround, recovery and actual optical timing under load.

## Metered oil calibration

Oil calibration version 7 uses 10/16.8 nominal gain. Versions 5 and 6 have incompatible coefficients. Historical sessions remain readable. AUX signals remain uncalibrated. Their nominal connector transfer is 121 × 4.02/1004.02. Keep raw counts. The recorder verifies the firmware version and paired coefficients. Do not use calibration helpers, issued binaries or the example 4.024 V reference from the earlier source trees.

On an isolated fixture with all senders and external feeds disconnected, inhibit U501 by joining TP511 to **TP509**, its private return. Verify low SHDN and FLT and a disabled output. Never tie the private return to the instrument earth. Use an isolated current-limited stimulus to J701.1 with return J701.2. Independently measure both at the connector. Interlock the stimulus to remove drive if the inhibit contact opens. Limit source current to 5 mA, ramp at ≤10 V/s and wait for settled readings.

1. Use `CAL FIXTURE ON` only while core rails are healthy and the port fault is asserted. Normal samples remain invalid. Fixture samples expire on release, core failure or after 60 s. Renew only under the same verified conditions.
2. Drive 4.905 and 5.095 V. Check each with `CAL REF <meter_V>` and set `CAL ADC EXC 0 <meter_V>` and `CAL ADC EXC 1 <meter_V>`, using the actual two readings. Require 4.90–5.10 V including uncertainty and ≥100 mV separation at the converter. Use `CAL FIXTURE RAW <meter_V>` for an independent paired signal and excitation sweep with a calibrated source on J701.3.
3. Return both drives to zero, disconnect, issue `CAL FIXTURE OFF` and remove the inhibit. Verify recovery with no port fault. Fit SIG using `CAL ADC SIG` with actual excitation and the metered 10% and 90% stimuli. Repeat the paired sweep without changing saved coefficients. Include cross-channel errors. Limit initial installed ratio error to 0.00130 including independent metrology uncertainty. Use the [hot, loaded budget](../power/SENSORS.md#divider-pickup-and-calibration). Reject unrealistic slope or intercept, do not correct the measurement to fit. Save only justified residual bounds using `CAL VERIFY SIG` and `CAL VERIFY EXC`. Reboot, repeat the sweep and check the identity, version, CRC and readings. No automatic zero or pressure advice on unqualified data.

Verification now checks both channels together. Referred to the connector, keep each nominal endpoint within 40 mV, the sum of absolute fitted intercepts ≤100 mV and `(SIG_error + 0.94 × EXC_error) / (4.90 − EXC_error) ≤ 0.00130`. Use volts. The interlock permits EXC points only in fixture mode and SIG points only in normal operation. A successful settings write alone is insufficient. Check actual fit errors, valid flags and reported version after restart.

Host tests cannot measure fixture contacts, physical inhibition, calibration, timing of light on the panel, or card retention.

## Offline build checks and first programming

From the prepared `candidate` directory above, set `ESP32_CORE` to the Arduino ESP32 3.3.6 folder and `ESP32_TOOLS` to the adjacent package's `tools` directory. Both need absolute paths. These checks only read files.

```sh
python3 images/verify.py --build "$work/logger" --box "$work/box" \
    --init "$ESP32_CORE/tools/partitions/boot_app0.bin"
for inspect in worker_e922 clock route
do
    python3 "images/$inspect.py" "$work/logger/cca_telemetry.ino.elf" "$ESP32_TOOLS"
done
python3 interfaces/silence.py "$work/logger"
python3 images/flash_check.py logger --assembly ESP32-S3-N8R2/profile7/H2 --mib 8
python3 images/flash_check.py display --assembly 28141/ESP32-S3/OPI --mib 16
```

Two builds in separate directories matched both four-segment bundles, application and full flash bytes. The logger identifies source `e2449e49a0647ad4`. The [file and pre-boot readback pins](images/provisioning-HOLD.json) cover the second-stage loader, partition table, OTA selector and application. The bootloader image is the second-stage loader at address zero. The on-chip ROM itself is immutable. The reconstruction refused 48 faulty inputs including both superseded E9.21 packages. Linked checks include SD routing and GPIO setup, the worker critical sections, and both independent CAN1 inhibits. They rejected 9, 63 and 52 altered witnesses respectively. Confirm clock sequence, silence and fail-safe behavior electrically before any vehicle connection.

Keep SD, vehicle, phone and other peripherals disconnected during blank-board tests. After passive and current-limited power inspection, identify the actual module, flash size and security state in ROM download mode. Stop on mismatches, nonblank storage, unexpected security settings or unstable supply. Use the matching `*-blank-HOLD.zip` and its four offsets only for a confirmed blank target. Keep a used BOX's factory image and configuration safe. Do not use a blank image over a provisioned device. Use the station's no-autoreset procedure, compare a full readback with `--readback` before first execution, then release boot straps and reset. A normal boot changes mutable storage. Verify startup identity, missing-card behavior and configuration integrity before calibration or media tests.
