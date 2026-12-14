# Reproduce the B3-E2 checks

Use an unpacked copy. Verify hashes first. The CAD project is the authoritative starting point. The previous E1-based packet remains separate. Files under reference are baseline data used to select stress cases, preserve test requirements and compare the pin changes.

    sha256sum --check --quiet SHA256SUMS
    python3 -B tools/verify.py
    python3 -B tools/test_gate.py
    python3 -B tools/gate.py forms

The last command returns 2 with the blank forms. Run it on a separate, completed return directory to check completeness. Never edit the blank templates to record measurements. A complete packet still requires independent review.

## CAD, assembly and host

Use Python 3.11+, KiCad CLI 10.0.6 for schematic checks, KiCad 9.0.9 CLI and pcbnew Python for plots and board geometry, Poppler, and a Python environment with Shapely 2, Gerbonara, NumPy and ReportLab. Set K9, PCB and CAM to the corresponding executable paths. Rerun in a scratch copy because plotting and identity generation overwrite evidence. These checks assume the supplied PCB. Refill zones in the native project after edits, then rebind and retest.

    kicad-cli pcb drc --schematic-parity --refill-zones --format json -o evidence/drc.json cad/GR86_Rev1.kicad_pcb
    sh tools/replot.sh "$K9" "$PCB" "$CAM"
    for face in top bottom; do pdftoppm -scale-to 1600 -png cam/drawings/assembly-$face.pdf evidence/$face; done
    "$CAM" tools/geometry.py
    python3 -B tools/travelers.py fresh-forms
    python3 -B tools/station.py
    python3 -B tools/test_gate.py
    python3 -B tools/gate.py forms > evidence/hold.json

Compare fresh-forms with the blank originals. Regenerated files may have different timestamps, paths and IDs. If the PCB changes, keep the old returns separately and replace the entire blank template set before rebinding. Do not carry approvals across hashes.

## Electrical simulations

Build the solver with C++17. Use NumPy for dense scoring and transient analysis. Set NGSPICE to an absolute binary path. From the package root, run the following on a scratch copy. JOBS limits worker count. Clear RESUME, SKIP, RB_K, PULL_U, C102_N and OUT_U before starting.

    export JOBS=8 OPENBLAS_NUM_THREADS=1
    cd power
    g++ -O3 -std=c++17 passives.cpp -o passives
    python3 -B -m unittest -v test_fa26 test_shared
    values=34000,5490,180,2550,2400,2,100,200,15
    for run in fullFinal phaseB refineB nominal minimum; do python3 -B design.py "$run" "$values"; done
    python3 -B mismatch.py
    for run in opposite length open; do python3 -B split.py "$run" "$values"; done
    LEGS=2 LOAD_DELAY_NS=0 "$CAM" dense.py
    "$CAM" recovery.py article > ../results/restart47.csv
    "$CAM" check_article.py ../results/band47.csv
    "$CAM" cross.py ../results/cross47.csv
    "$CAM" fall.py ../results/fall47.csv
    "$CAM" startup.py
    cd ..
    "$CAM" tools/report.py
    python3 -B tools/verify.py

The nine entry values check R121, R124, C126 in pF, R122, R123, parallel branch count, µF per polymer, total ceramic µF and µH. The issued suites use one-based CSV line numbers with the first data row at 2. The previous fullA run selects near-limit cases. Only fullFinal represents the released-for-review population. The startup comparison intentionally includes both capacitor values. The witness files exercise previously failing capture traces. Do not substitute simulated results for physical traveler entries.
