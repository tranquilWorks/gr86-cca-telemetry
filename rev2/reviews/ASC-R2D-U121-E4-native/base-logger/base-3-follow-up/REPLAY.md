# Replaying the follow-up

Verify the outer SHA256SUMS before extraction. Every ZIP has its own manifest. Extract control-KiCad.zip and control-factory.zip into separate directories. Extract the full-input directory from waveforms.zip beside tools in the verification directory before running the coupled replay. Raw trial CSVs are in power-trials.zip. Use the PCB digest in control-identity.json to identify this instrumented control. Extract H2-service-station.zip separately and run its seven tools/test_*.py programs from the package root. For FA26 capture reduction use bench/fa26.py in verification.zip. Lab reports and host/synthetic tests have separate directories.

To regenerate CAM from the shipped native board, run the following from the verification directory. Pass executable paths for KiCad 9, KiCad 10, Python with KiCad 9 PCBNEW, and Python with Gerbonara and Shapely. The first argument is the extracted CAD directory containing the project. The destination must be new. The script re-exports the schematic, plots native copper, removes owner-fit and omitted paste for the factory stencil, checks IPC connectivity, and recreates the BOM, CPL, drawings, drills and STEP.

```sh
sh rebuild/control.sh board/cad replay-factory "$KICAD9_CLI" "$KICAD10_CLI" "$PCBNEW_PYTHON" "$CAM_PYTHON"
```

The numerical tools use Python 3, NumPy and ngspice 39. From the root of verification.zip set NGSPICE to the ngspice executable and TMPDIR to a large writable directory, then run these commands. Output paths are disposable. Full-input sweeps can take time. The complete bare regulator tests also require a C++17 compiler.

```sh
mkdir -p replay results
python3 input_study.py loss100 replay/lower-loss-coarse.csv
python3 boundaries.py issued full replay/issued-boundaries.csv
python3 boundaries.py restart_memory full replay/restart-memory-boundaries.csv
python3 boundaries.py upstream_window full replay/upstream-monitor-boundaries.csv
python3 boundaries.py window_and_memory full replay/combined-boundaries.csv
python3 pvt.py window_and_memory focus replay/slow-and-fast.csv
python3 review_band.py replay/review-band.csv
python3 events.py replay/key-crank.csv
python3 fixture_study.py board/evidence/native.xml replay/fixture-dc.csv "$NGSPICE"
python3 bench/test_fa26.py
```

Each battery row stores its approach, load, round-trip resistance, ramp, integration step, hold signal, U121/U101 edge counts and recovery. The final scripts retain uncompleted simulations and report the retry integration method. Older exploratory CSVs predate the added U101 and restore-edge checks. Only the issued-control reproductions use the independent review's original stimulus timing. The 1 mV binary search and its ±3 mV neighbors apply independently to each load, approach, source and corner. Separate rows cover every integer millivolt from 8.200 to 8.270 V in the specified high-load subset. A verdict applies to the tested dwell, model and error envelope.

The C++ regulated replay binds the native extracted XML, BOM, pins and component values. Extract the CAD into board/cad for the downstream schematic check. The voltage-drop meshes use KiCad PCBNEW, NumPy, Gerbonara and Shapely. Supply the installed KiCad executable via KICAD_CLI, and extract the factory ZIP into factory. To rerun the original 55 control stimuli on three corners and the 132 unloads:

```sh
export ISSUED_CASES="$PWD/issued"
c++ -O3 -std=c++17 tools/sync.cpp -o regulator
c++ -O3 -std=c++17 tools/system.cpp -o system
c++ -O3 -std=c++17 tools/phase.cpp -o phase
python3 tools/regulated.py board "$PWD/regulator" replay/operating.csv
python3 tools/native_cutoff.py
python3 tools/reviewer_unload.py
python3 tools/coupled.py
python3 downstream/reset_screen.py board/cad/GR86_Rev1.kicad_sch replay/reset-work replay/reset.json
python3 sensor-replay/reviews/ASC-R2D-power-eco/sensor_screen.py board/evidence/native.xml replay/four-port.csv
python3 test_ipc.py native-tools board/cad/GR86_Rev1.kicad_pcb factory/fabrication factory/electrical-test.d356 "$KICAD_CLI"
```

The waveforms archive contains decks and plotted CSVs. Run ngspice -b on a selected .cir in an empty directory for all native integration samples in trace.dat. The gzip CSVs contain analog samples at approximately 25 µs plus every observed enable/protection transition and its neighbors. The battery source element uses SPICE's current-into-positive-terminal sign; negate it for current drawn by the board. Converter input current has its own column. PG, ESP_EN, actual logger current and SD continuity require the article. [Bench procedures](first-article.md)


## Crank and seated-card tests

Extract crank-replays.zip to a separate directory and set CRANK to its absolute path. From an extraction of verification.zip, run the four simulations with Python 3, NumPy and ngspice on PATH (or set NGSPICE to the batch binary). The reviewer used 44.2 and this replay used ngspice 39. Compare all CSV fields. The expected failures in the control and short dwell are part of the comparison.

```
python3 events.py "$CRANK/results/dynamic.csv"
python3 "$CRANK/review/return_sweep.py" > "$CRANK/results/returns.csv"
python3 "$CRANK/review/boot_load.py" > "$CRANK/results/boot.csv"
python3 "$CRANK/review/late_stop.py" > "$CRANK/results/late.csv"
python3 "$CRANK/check_replays.py" "$CRANK"
```

For the station, use a fresh extraction of H2-service-station.zip. The original reviewer reproducer now rejects both injected faults. Run the service suites and the saved synthetic joined test from the station root. Choose a new output path on each invocation. The fixture uses a simulated dip, genuine encoded record structures and a four-byte torn tail.

```
python3 "$CRANK/review/test_reducer_gap.py" .
for test in tools/test_*.py; do python3 "$test" || exit 1; done
S="$CRANK/synthetic"
python3 tools/crank_capture.py "$S/spec.json" "$S/scope.csv" "$S/bus.csv" "$S/before/00000001.GR1" "$S/card/00000001.GR1" "$S/card/00000002.GR1" "$S/card/00000003.GR1" result.json
```

Compare parsed JSON to synthetic/expected.json. For physical capture, follow station/protocol/crank.md (protocol/crank.md inside the station). The 12 V model endpoint and fixture recording windows define no new vehicle voltage or reboot deadline.
