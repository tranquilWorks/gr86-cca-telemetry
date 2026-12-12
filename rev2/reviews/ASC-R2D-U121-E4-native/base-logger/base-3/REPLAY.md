# Reproduce the BASE-3 design checks

Extract BASE-3-verification.zip into an empty directory. Verify its SHA256SUMS there. Extract BASE-3-waveforms.zip into a separate directory and copy its full-input folder here to run the coupled replay. The archive contains the exact KiCad XML, factory BOM, the three issued test case lists, and C++ reference models. Use Python 3.11 or later and a C++17 compiler.

```sh
sha256sum -c SHA256SUMS
export ISSUED_CASES="$PWD/issued"
mkdir -p replay/extrema results
c++ -O3 -std=c++17 tools/sync.cpp -o regulator
c++ -O3 -std=c++17 tools/phase.cpp -o phase
c++ -O3 -std=c++17 tools/system.cpp -o system
python3 tools/regulated.py board "$PWD/regulator" replay/operating.csv
python3 tools/reviewer_unload.py
python3 tools/native_cutoff.py
python3 tools/window.py
python3 tools/coupled.py
python3 tools/edge_dips.py board "$PWD/system" replay/brownout.csv
DENSE_EDGE=1 python3 tools/edge_dips.py board "$PWD/system" replay/dense.csv
python3 tools/low_line_sweep.py board "$PWD/system" replay/low-line.csv
python3 tools/extrema.py board "$PWD/regulator" replay/operating.csv replay/extrema
python3 tools/branch.py board "$PWD/regulator" replay/operating.csv replay/branch.csv
python3 tools/silicon.py board "$PWD/regulator" replay/operating.csv replay/silicon.csv
python3 tools/tolerance_retest.py board "$PWD/regulator" replay/load-release.csv
```

The dip scripts write into results. Save a copy of the archived results before running them. For each operating row compare `pass` with `expected_pass`. All 32 hard-connected output-bank cases are intentional negative controls. For the threshold grid review both `pass_case` and `clean_hold`, including repeated starts during the hold. Case line numbers include the CSV header. The physical acceptance bands remain 4.90–5.10 V at TP122 and at least 12 mV of modeled CCM ripple. The grid uses source settings before fixture resistance. The coupled trace records voltage at the regulator pin separately.

For the complete H2 source use ngspice on PATH and Python with NumPy. Set NGSPICE to the absolute path of the executable. The front-end simulation includes diode, MOSFET, fuse, harness, return impedance, and input current that changes with regulator and output state. The switched replay takes that voltage waveform into the converter. Actual synchronized current, PG, ESP_EN, and SD behavior still require the first article.

```sh
export NGSPICE="$(command -v ngspice)"
COORD_UV=1 FRONT_R132=2.2k FRONT_R133=180k FRONT_C135=330p FRONT_R135=1100k FRONT_R103=36.5k FRONT_C134=10n FRONT_C103=10u FRONT_OUTPUT="$PWD/front/load-2.2k" python3 front/full_input.py
python3 front/boundaries.py
python3 front/events3.py
```

The switched driver binds MPN, nominal value, footprint and pins to the native netlist and BOM. Current-limit delay, switch losses, effective capacitance, source behavior and comparator propagation are explicit model assumptions. Fixed-window event counts divided by duration and pulse-to-pulse burst rates are separate results. Use the captured SW waveform, inductor current, temperature and probe uncertainty on the traveler. [LM5164-Q1](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf) · [TPS3701](https://www.ti.com/lit/ds/symlink/tps3701.pdf)

For service verification extract H2-service-station.zip separately, verify its manifest and run the host interruption tests before using the serial fixture. Its README covers enrollment, blank and field flows, receipts and recovery.

```sh
python3 tools/test_interrupted_service.py
```

