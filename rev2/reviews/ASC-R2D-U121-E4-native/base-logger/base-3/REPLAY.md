# Reproduce the BASE-3 verification

From the release directory run `sha256sum -c SHA256SUMS`. Extract the verification ZIP in an empty directory. All commands below run there. Verify its inner manifest before writing new results. Extract the KiCad ZIP to `board/cad`, the factory ZIP to `factory`, and the waveform ZIP separately. Copy the waveform archive’s `full-input` folder beside `tools`. Keep a separate copy of the archived `results` for comparison.

## Switched regulator

Use Python 3.11 or later and a C++17 compiler. The three input tables in `issued` specify the cases. The driver rejects a mismatch between KiCad's component and pin data, the factory BOM and the regulator model. The 32 hard-connected output-bank controls are expected to fail. Compare each row’s verdict to `expected_pass`. Compare analog results using the integration step printed in each row. The auxiliary frequency retest includes four steps down to 0.625 ns.

```sh
sha256sum -c SHA256SUMS
export ISSUED_CASES="$PWD/issued"
mkdir -p replay/extrema results
c++ -O3 -std=c++17 tools/sync.cpp -o regulator
c++ -O3 -std=c++17 tools/phase.cpp -o phase
c++ -O3 -std=c++17 tools/system.cpp -o system
c++ -O3 -std=c++17 tools/current.cpp -o current
c++ -O3 -std=c++17 tools/wake.cpp -o wake
python3 tools/regulated.py board "$PWD/regulator" replay/operating.csv
python3 tools/native_cutoff.py
python3 tools/window.py
python3 tools/reviewer_unload.py
python3 tools/unload_trace.py
python3 tools/coupled.py
python3 tools/edge_dips.py board "$PWD/system" replay/brownout.csv
DENSE_EDGE=1 python3 tools/edge_dips.py board "$PWD/system" replay/dense.csv
python3 tools/low_line_sweep.py board "$PWD/system" replay/low-line.csv
python3 tools/frequency_retest.py board "$PWD/regulator" replay/frequency-retest.csv
python3 tools/tolerance_retest.py board "$PWD/regulator" replay/tolerance.csv
python3 tools/extrema.py board "$PWD/regulator" replay/operating.csv replay/extrema
python3 tools/branch.py board "$PWD/regulator" replay/operating.csv replay/branch.csv
python3 tools/silicon.py board "$PWD/regulator" replay/operating.csv replay/silicon.csv
python3 tools/current.py board "$PWD/current" replay/operating.csv replay/branch-current.csv
python3 tools/wake_check.py board replay/operating.csv "$PWD/wake" replay/wake.csv
```

Evaluate the original 55 cutoff stimuli at each of the three comparator corners in the first 165 rows of `results/reviewer-cutoff.csv`. The remaining 264 rows widen the coverage. For a held dip, inspect the enable and reset counts, hold classification, rail range, CCM ripple and recovered rail. The local grid examines each transition at 1 mV in both directions. A passing sustained CCM plateau has at least 12 mV feedback ripple and TP122 within 4.90–5.10 V. Source settings precede fixture drop. The coupled replay feeds the recorded BUCK_FEED voltage into the switch network and saves the regulator-pin voltage separately. [LM5164-Q1 data sheet](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf) · [TPS3701 data sheet](https://www.ti.com/lit/ds/symlink/tps3701.pdf)

## Full input circuit and sensor measurements

Install ngspice and NumPy and put KiCad CLI on PATH. The first command derives the nominal input configuration from the native XML and factory BOM. The source circuit includes D101, Q101, the fuse, harness and return. R109 is a 0 Ω link represented with 5 mΩ of parasitic resistance. The load changes with enable and output voltage. FA24 compares that current model with the real logger.

```sh
export NGSPICE="$(command -v ngspice)"
python3 tools/bind_front.py board front/native-front-contract.json front/config.json
python3 front/run_from_config.py triple-main
python3 front/boundaries.py
python3 front/corner_replay.py
python3 front/events3.py
python3 front/refine_events.py
python3 downstream/reset_screen.py board/cad/GR86_Rev1.kicad_sch replay/reset-work replay/reset.json
python3 sensor-replay/reviews/ASC-R2D-power-eco/sensor_screen.py board/evidence/native.xml replay/four-port.csv
(cd sensor && python3 -m unittest test_fa29)
```

The archived boundary results are `front/boundary-grid.csv`. The replay writes `front/triple-grid.csv`. Six source disturbances are modeled at two corners each. If trapezoidal transient integration fails to converge, the event driver retries using second-order Gear at half the maximum step. The event refinement repeats those three cases at one quarter of the original step. The switching waveform archive also includes both phase integration steps at the limiting unload; the PDF plots the rail directly from those captures.

The pressure model uses fresh positive and return-path resistances from the final copper. To regenerate the underlying meshes use a Python installation with KiCad PCBNEW, NumPy, Shapely 2 and gerbonara. The `film_sha256` fields identify the four copper and two drill files used.

```sh
python3 native-tools/copper.py board/cad/GR86_Rev1.kicad_pcb replay/copper.json
python3 publication-tools/final_mesh.py board factory/fabrication native-tools replay/returns-010.json .10
python3 publication-tools/final_mesh.py board factory/fabrication native-tools replay/returns-015.json .15
python3 publication-tools/res_mesh.py board factory/fabrication fixtures native-tools .15 replay/reservoir-ground.json
```

## Service station

Extract the service archive into a separate directory, verify its manifest and follow its README. The host fixture exercises interruption, recovery and identity checks using the firmware images shipped for this board. On a real unit, FA24/FA26 also require aligned PG, processor reset, rail currents and SD continuity. The J201 traveler records actual transfer speed and elapsed time.

```sh
sha256sum -c SHA256SUMS
python3 tools/test_base_profile.py
python3 tools/test_service.py
python3 tools/test_interrupted_service.py
```

