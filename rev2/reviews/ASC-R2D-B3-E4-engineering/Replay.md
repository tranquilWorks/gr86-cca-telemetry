# Reproduce the B3-E4 checks

Run `sh tools/check_packet.sh` at the root of the unpacked archive for the offline regression. A passing result confirms the packet still reports HOLD. It includes the ten input mutations, the power analysis unit tests and gate tests. The commands below explain the individual stages.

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
    export values=34000,5490,180,2550,2400,2,100,200,15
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

## B3-E4 regression

Run these checks from the package root without optimization. Verify SHA256SUMS before any replay. The second command checks the submitted artifacts without rebuilding firmware. Use a fresh copy for the regeneration steps below.

    python3 -B tools/verify.py
    python3 -B tools/review_check.py
    python3 -B tools/test_gate.py
    python3 -B tools/test_cost.py

Use the CAM environment for geometry after replotting. The paths script also rechecks assembly. The raw path solver ignores plane connections. Use the independent IPC continuity result for electrical connectivity.

    "$CAM" tools/routes.py
    "$CAM" tools/paths.py
    "$CAM" tools/engineering.py
    "$CAM" tools/oil.py
    "$CAM" tools/compare.py
    "$CAM" tools/usb.py
    for tag in E2 E4; do "$CAM" tools/branch.py "$tag"; done
    python3 -B power/port.py
    (cd power && "$CAM" front_bounds.py)
    for run in edge80 edge120 tight80 tight120 resolve convergence; do (cd power && python3 -B edge_study.py "$run" "$values"); done
    python3 -B power/cycles.py
    python3 -B tools/bounds.py
    python3 -B tools/register.py
    python3 -B tools/review_check.py

Export NGSPICE as above. Reuse the nine values from the baseline command. The E4 PCB is authoritative. To replay the layout edits on a scratch copy, run the following before replotting. The script loads control/E3.kicad_pcb. The ratings step also accepts the normalized E4 schematics. The older plan, layout and entry scripts document E2 to E3 only.

    "$PCB" tools/revise.py
    python3 -B tools/ratings.py

New CAD exports may have fresh UUIDs. Any identity change needs a new review and complete rebind.

For firmware set ARDUINO_CLI and ARDUINO_CLI_CONFIG to the local tool and its pinned configuration, using the versions in service/firmware/build-identity.json. Use an empty external build directory. The compile log preserves toolchain warnings.

    export FIRMWARE_BUILD_DIR="$(mktemp -d)"
    (cd firmware-source && bash firmware/rev1/build.sh)
    bash firmware-source/firmware/rev1/check.sh
    python3 -B tools/recertify.py "$FIRMWARE_BUILD_DIR"
