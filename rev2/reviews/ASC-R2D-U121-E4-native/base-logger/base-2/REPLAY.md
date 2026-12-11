# Reproduce the BASE-2 electrical checks

Extract the verification ZIP. It includes the exact native XML and factory BOM used by the switch model. The three issued case tables retain the original row numbers. The firmware source archive is one directory above this review in the repository.

The following commands use a C++17 compiler, Python 3.11 and ngspice 39. Set NGSPICE to the full executable path if it is outside PATH. Run with a clean process environment so optional model-study variables have their defaults.

```sh
export ISSUED_CASES="$PWD/issued"
c++ -O3 -std=c++17 tools/sync.cpp -o regulator
c++ -O3 -std=c++17 tools/instrumented.cpp -o dip-regulator
c++ -O3 -std=c++17 tools/wake.cpp -o wake-regulator
c++ -O3 -std=c++17 tools/phase.cpp -o phase-regulator
c++ -O3 -std=c++17 publication-tools/current.cpp -o current-regulator
mkdir -p replay/extrema
python3 tools/regulated.py board "$PWD/regulator" replay/regulated.csv
python3 tools/edge_dips.py board "$PWD/dip-regulator" replay/threshold.csv
DENSE_EDGE=1 python3 tools/edge_dips.py board "$PWD/dip-regulator" replay/dense.csv
python3 tools/reference_window.py board "$PWD/dip-regulator" replay/reference-window.csv
python3 tools/reference_fine.py board "$PWD/dip-regulator" replay/reference-window.csv replay/extrema
python3 tools/selected_dips.py board "$PWD/dip-regulator" replay/diagnostic.csv
python3 tools/low_line_sweep.py board "$PWD/dip-regulator" replay/low-line.csv
python3 tools/dip_wave.py board "$PWD/dip-regulator" replay/threshold.csv replay/dense.csv replay/extrema
python3 tools/extrema.py board "$PWD/regulator" replay/regulated.csv replay/extrema
python3 tools/unload_phase.py board "$PWD/phase-regulator" replay/phase.csv
python3 tools/silicon.py board "$PWD/regulator" replay/regulated.csv replay/silicon.csv
python3 tools/frequency_retest.py board "$PWD/regulator" replay/frequency-retest.csv
python3 tools/tolerance_retest.py board "$PWD/regulator" replay/tolerance-retest.csv
python3 tools/branch.py board "$PWD/regulator" replay/regulated.csv replay/branch.csv
python3 tools/current.py board "$PWD/current-regulator" replay/regulated.csv replay/current.csv
python3 tools/wake_check.py board replay/regulated.csv "$PWD/wake-regulator" replay/wake.csv
python3 tools/compact_ripple.py board/evidence/native.xml board/evidence/BOM.csv replay/ripple.csv.gz board/driver synchronous 6.90
mkdir -p replay/sensor
python3 sensor-replay/reviews/ASC-R2D-power-eco/sensor_screen.py board/evidence/native.xml replay/sensor/four-port.csv
python3 tools/front.py front board/evidence/native.xml "$(command -v ngspice)" replay/front-events.json
```

Compare the CSV numeric fields and row counts. Compiler floating-point differences can shift the phase of a switching edge. Recheck any threshold crossing with the finer timesteps. The waveform archive contains the fine-step limiting traces. Each trace has a case suite, peer row and silicon condition in the filename; the time column gives the sampling intervals.

The native project uses KiCad 9.0.9. Extract the separate KiCad ZIP and run ERC and PCB DRC with schematic parity. The absolute-origin IPC-D-356, four copper Gerbers and both drills are independently checked by native-tools/check_copper_connectivity.py using gerbonara and Shapely 2. The placement datum CSV uses positive X and negative Y on the artwork. The factory review ZIP includes actual top and mirrored underside placement drawings. Verify the SHA256SUMS in each archive with sha256sum -c SHA256SUMS after extraction.

The CAD binding checks every power component against its pin nets, ordered MPN, package and value. The standalone pressure and station tests use synthetic or calculated observations. Scope captures, physical flash readback and calibration observations belong to a serialized first article.


To independently check the archived numerical verdict, extract the verification ZIP in an empty working directory. Extract the KiCad ZIP inside `board/` and the firmware/station ZIP inside `station/`. From that working directory, run the following.

```sh
FIRMWARE_DIR=station/firmware python3 publication-tools/verify_summary.py board results 6.90 > checked.json
diff -u verification.json checked.json
```

The verifier ties the PCB, XML, pad results and firmware identities to the actual delivered bytes. The KiCad project goes in `board/cad/` for this replay. The guard checks the 40–120 mΩ issued branch interval, records every out-of-range diagnostic, and tests the 6.90 V prescribed-ripple floor against the independent static enable calculation and the lowest measured pulse-start voltage in the regulated dip plateaus.


The downstream 3.3 V and reset qualification can be replayed with KiCad and ngspice from the extracted project. It varies load, supervisor trip, hysteresis and delay with a 4.90 or 5.10 V upstream source.

```sh
python3 downstream/reset_screen.py board/cad/GR86_Rev1.kicad_sch replay/reset-work replay/reset.json
```

The LM4050A series-reference model covers reverse regulation, discharge through R126 and forward conduction during input loss. The independent 1,536-case sweep crosses both reference error limits with both enable corners and fast, 1 ms and 10 ms input ramps. The four timestep comparisons retain the previous frequency failure in `predecessors/47uF-frequency-retest.csv`. The measured-on-hardware reference start-up delay remains a first-article check.

The ground meshes were recomputed from the released CAM at 0.10 and 0.15 mm sensor-return pitch and at 0.15 mm reservoir-return pitch. Each solver output records its six input copper/drill hashes. The independent forward-path extraction uses the delivered native PCB. To replay the 0.10 mm mesh after extracting the factory ZIP into `factory/`, run the following with pcbnew, NumPy, Shapely 2 and gerbonara installed.

```sh
python3 publication-tools/final_mesh.py board factory/fabrication native-tools replay/returns-010.json .10
python3 native-tools/copper.py board/cad/GR86_Rev1.kicad_pcb replay/copper.json
```
