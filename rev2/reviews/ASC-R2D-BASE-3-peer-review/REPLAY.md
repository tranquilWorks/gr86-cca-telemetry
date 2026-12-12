# Reproduce the BASE-3 peer review

Use the [BASE-3 package](../ASC-R2D-U121-E4-native/base-logger/base-3/README.md) at b23dde27fbca67c15f71b02d3dac8077167e73a5. Run the release checksum command and unpack per [REPLAY.md](../ASC-R2D-U121-E4-native/base-logger/base-3/REPLAY.md) to an empty working directory. Keep a copy of the original results. Set REVIEW to the absolute directory containing this file. Run from the root of the expanded verification archive, with the service package expanded at station and the full-input waveforms available at full-input.

Use a clean shell with Python 3.11+, NumPy, ngspice and a C++17 compiler. The checks here used ngspice 44.2 via its shared library, KiCad 10.0.8 and the issued behavioral models. The commands use the normal ngspice CLI. Unset any previous test overrides. Use absolute paths for NGSPICE if overriding it. The original output files are kept in this review for comparison. Analog event counts may vary with integration settings.

```sh
sha256sum -c SHA256SUMS
export NGSPICE="$(command -v ngspice)"
export ISSUED_CASES="$PWD/issued"
cp -a results submitted
c++ -O3 -std=c++17 tools/system.cpp -o system
c++ -O3 -std=c++17 tools/phase.cpp -o phase
python3 tools/native_cutoff.py
python3 tools/reviewer_unload.py
python3 tools/coupled.py
cmp submitted/reviewer-cutoff.csv results/reviewer-cutoff.csv
cmp submitted/native-reviewer-unload.csv results/native-reviewer-unload.csv
cmp submitted/coupled.csv results/coupled.csv
python3 "$REVIEW/replay_front.py" > replay-front.csv
python3 "$REVIEW/path_loss.py" > replay-path.csv
python3 "$REVIEW/probe_r135.py" > replay-probe.csv
python3 "$REVIEW/probe_pair.py" > replay-pair.csv
python3 "$REVIEW/replay_step.py" > replay-step.csv
(cd station && python3 tools/test_base_profile.py && python3 tools/test_service.py && python3 tools/test_interrupted_service.py && python3 "$REVIEW/replay_blank.py")
```

The cmp checks were exact here. If a toolchain produces different floats, compare stimulus, verdict and margins by row. The CSV scripts exit successfully when a **measurement** succeeds. Read the rows for failed criteria. Do not import trial values as a new BOM.

## Single-case reproduction

From the verification root, this uses the released full_input.py with the released deck. Only R135 changes between runs.

```sh
(
cd front
python3 - <<'PY'
import json, os
os.environ.update(json.load(open('config.json')))
import full_input
for resistance in ('1500k', '1515k'):
    os.environ['FRONT_R135'] = resistance
    row = full_input.one((8.260, .99, .25, 1, 'falling'))
    print(resistance, row)
PY
)
```

Expect a steady nominal case, followed by multiple transitions from 110 to 140 ms in the +1% case. In the submitted model, recovery is measured from 180 to 200 ms. The complete front end has an average power load and a 300 µF rail surrogate. Its active flag is the enable switch, so edge counts are neither MCU reset counts nor switching cycles. The separate C++ model uses a switched converter with a simplified source. The five coupled tests feed saved upstream voltage forward into the switched model. They do not close the loop between actual switched input current and the harness.

## What the extra files test

| Runner and saved output | Scope |
| --- | --- |
| [replay_front.py](replay_front.py) · [front.csv](front.csv) | Four original trip controls, both directions, R135 and threshold corners, lighter load or lower resistance, then an exploratory resistor. Uses the released pass rule. |
| [path_loss.py](path_loss.py) · [path.csv](path.csv) | Logs U101 allow, U123 release crossing 1 V, U121 active, local VIN, EN and average rail. Compares two separate loss reductions. Counts transitions during the hold only. |
| [probe_r135.py](probe_r135.py) · [probe.csv](probe.csv) | Protected source on UVLO row 2, 0.99 A, hot/fast. Uses −2.25% R135, opposite divider tolerances, 397/400 or 403/413 mV falling/rising, ±25 nA bias sensitivity and 11 µA IQ. The bias sweep is a sensitivity assumption at 400 mV. |
| [probe_pair.py](probe_pair.py) · [pair.csv](pair.csv) | Low-line continuation at 20 mV increments and two timesteps. Each candidate also gets timing row 238 with both branch resistances and 33 unload offsets at two timesteps. Low-line and release sweeps use the corresponding tolerance states, not one measured board. |
| [replay_step.py](replay_step.py) · [step.csv](step.csv) | Changes only the zero-slew rising load edge in a temporary phase.cpp. UVLO line 736 hot, 51 offsets of 0–5 µs in 100 ns increments at each of three timesteps. The unload instant stays fixed. |
| [replay_blank.py](replay_blank.py) | Host-only FlashFixture with a blank device and a simulated cut at byte 16,387. Both re-entry attempts currently refuse. CAL, esptool, CAN and recording hardware are mocked. |

## CAD check

Use KiCad CLI ERC and DRC with schematic parity, XML netlist, and CSV position export in mm with DNP excluded. Check each factory reference against the XML supplier MPN, footprint, value, maker, LCSC field and against its position, rotation and side. In the expanded factory folder the supplied IPC file is drawings/electrical-test.d356.

```sh
python3 native-tools/check_copper_connectivity.py factory/fabrication factory/drawings/electrical-test.d356 cam.json
```

A fresh KiCad 10.0.8 IPC-D-356A export pads records to 80 characters. The shipped export and comparison helpers reject padded units/end records. On a temporary copy only, set the auxiliary origin to (0,0) as the release helper does. Export with kicad-cli pcb export ipcd356 and strip only trailing blanks on each line of the comparison copy. Leave coordinate columns intact. Retain the supplied production file. Equivalent net membership was verified by comparing sets of terminal groups by record type, reference/pin, layer and XY, ignoring net labels and record order. Both IPC versions passed the copper check. Update the helpers to accept trailing padding with fixed-column test fixtures.
