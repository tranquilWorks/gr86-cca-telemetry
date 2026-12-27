# E9.22 firmware and calibration

Build from the repository, with the [E921 toolchain](../../E921/images/README.md). Use a new working directory outside Git. This folder contains the changed files. The preparation step copies the pinned E921 dependencies and applies these complete replacement files locally. Use this issue's manifest, PCB, pin assignment, calibration and tests together. Historical notes and sample captures copied alongside the tools have their original effectivity.

```sh
work=$(mktemp -d)
bash rev2/qualification/E922/firmware/prepare.sh "$work/gr86"
cd "$work/gr86/candidate"
export PYTHONDONTWRITEBYTECODE=1
bash firmware-source/firmware/rev1/check.sh
for probe in card_trip recovery dropouts parking read_faults
do
    python3 "recorder/$probe.py"
done
bash display/test.sh
bash dash-link/check.sh
FIRMWARE_BUILD_DIR="$work/logger" bash firmware-source/firmware/rev1/build.sh
bash dash-link/build.sh "$work/box" dash_link
```

GPIO47 now reads the retained SD permit. U601 P7 controls D605. The worker requires low before power, high after 90 ms and 20 ms more with the permit asserted. It checks the level on each access, rejects a falling permit even with lost interrupt delivery and refuses a late interrupt from an already cleared trip. A busy card can still lose recent unsynced writes. Test actual media.

The BOX still accepts the phone pressure channel. MONITOR shows “OIL VIA WIRE” because phone values carry no acquisition time. WIRED and HYBRID use the timed link. Do not use the phone as a pressure alarm or assume 20 updates per second at arbitrary phone delays. The second rendering in `monitor_cadence.h` deliberately reproduces the former unsafe indication as a control. Only the first rendering represents MONITOR.

## Metered oil calibration

Oil calibration version 6 uses 22/38 nominal gain. Version 5 coefficients are incompatible. Historical sessions remain readable. AUX signals remain uncalibrated. Their nominal connector transfer is 121 × 4.02/1004.02. Keep raw counts.

On an isolated fixture with all senders and external feeds disconnected, inhibit U501 by joining TP511 to **TP509**, its private return. Verify low SHDN and FLT and a disabled output. Never tie the private return to the instrument earth. Use an isolated current-limited stimulus to J701.1 with return J701.2. Independently measure both at the connector. Interlock the stimulus to remove drive if the inhibit contact opens. Limit source current to 5 mA, ramp at ≤10 V/s and wait for settled readings.

1. Use `CAL FIXTURE ON` only while core rails are healthy and the port fault is asserted. Normal samples remain invalid. Fixture samples expire on release, core failure or after 60 s. Renew only under the same verified conditions.
2. Drive 4.905 and 5.095 V. Check each with `CAL REF <meter_V>` and set `CAL ADC EXC 0 <meter_V>` and `CAL ADC EXC 1 <meter_V>`, using the actual two readings. Require 4.90–5.10 V including uncertainty and ≥100 mV separation at the converter. Use `CAL FIXTURE RAW <meter_V>` for an independent paired signal and excitation sweep with a calibrated source on J701.3.
3. Return both drives to zero, disconnect, issue `CAL FIXTURE OFF` and remove the inhibit. Verify recovery with no port fault. Fit SIG using `CAL ADC SIG` with actual excitation and the metered 10% and 90% stimuli. Repeat the paired sweep without changing saved coefficients. Include cross-channel errors. Save only justified residual bounds using `CAL VERIFY SIG` and `CAL VERIFY EXC`. Reboot, repeat the sweep and check the identity, version, CRC and readings. No automatic zero or pressure advice on unqualified data.

Host tests cannot measure fixture contacts, physical inhibition, calibration, timing of light on the panel, or card retention.
