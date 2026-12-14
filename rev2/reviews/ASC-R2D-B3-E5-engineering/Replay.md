# Reproduce the B3-E5 checks

Run `sh tools/check_packet.sh` at the root of the unpacked archive for the offline regression. A passing result confirms the packet still reports HOLD. It includes the ten input mutations, the power analysis unit tests and gate tests. The commands below explain the individual stages.

Use an unpacked copy. Verify hashes first. The CAD project is the authoritative starting point. The previous E1-based packet remains separate. Files under reference are baseline data used to select stress cases, preserve test requirements and compare the pin changes.

    sha256sum --check --quiet SHA256SUMS
    python3 -B tools/verify.py
    python3 -B tools/test_gate.py
    python3 -B tools/gate.py forms

The last command returns 2 because P02 has failed and the forms are blank. Run it on a separate, completed return directory to check completeness. Never edit the blank templates to record measurements. A complete packet still requires independent review.

## CAD, assembly and host

Use Python 3.11+, KiCad CLI 10.0.6 for schematic checks, KiCad 9.0.9 CLI and pcbnew Python for plots and board geometry, Poppler, and a Python environment with Shapely 2, Gerbonara, NumPy and ReportLab. Set K9, PCB and CAM to the corresponding executable paths. Rerun in a scratch copy because plotting and identity generation overwrite evidence. These checks assume the supplied PCB. Refill zones in the native project after edits, then rebind and retest.

    kicad-cli pcb drc --schematic-parity --refill-zones --format json -o evidence/drc.json cad/GR86_Rev1.kicad_pcb
    sh tools/replot.sh "$K9" "$PCB" "$CAM"
    for face in top bottom; do pdftoppm -scale-to 1600 -png cam/drawings/assembly-$face.pdf evidence/$face; done
    "$CAM" tools/geometry.py
    python3 -B tools/travelers.py fresh-forms
    python3 -B tools/station.py
    diff -r forms fresh-forms
    "$CAM" tools/routes.py
    "$CAM" tools/paths.py
    "$CAM" tools/engineering.py
    "$CAM" tools/oil.py
    "$CAM" tools/compare.py
    "$CAM" tools/field.py
    "$CAM" tools/distribution.py
    python3 tools/bounds.py
    python3 tools/process.py
    python3 tools/pair.py
    python3 tools/register.py

The E5 PCB is authoritative. In a separate scratch copy, "$PCB" tools/usb_eco.py replays the placement and routing changes from start/E4.kicad_pcb. The current schematic sheets are already marked E5. Refill, replot and compare geometry. UUIDs and timestamps can change. Any changed CAD hash requires new forms and fresh review. A replot can also change native XML or film hashes. Keep all approval data separate.

## Electrical simulations

Use an unmodified extraction for solver comparisons. Set NGSPICE and CAM to absolute paths. The C++ compiler must support C++17. Use a clean shell with no solver, board, UV, limit or resume overrides.

    export JOBS=8 OPENBLAS_NUM_THREADS=1
    unset RESUME SKIP RB_K PULL_U C102_N OUT_U
    g++ -O3 -std=c++17 power/passives.cpp -o power/passives
    python3 power/design.py fullE5 34000,5490,180,2550,2400,2,100,200,15
    cmp results/fullE5.csv results/fullCorrected.csv
    python3 power/dem_test.py
    (cd power && LEGS=2 LOAD_DELAY_NS=0 "$CAM" dense.py)
    python3 power/envelopes.py
    python3 power/observe.py
    for script in screen tune5 coils optimize window preferred trial; do python3 "power/$script.py"; done
    python3 tools/summary.py
    "$CAM" tools/report.py
    python3 power/port.py
    (cd power && "$CAM" front_bounds.py)
    (cd power && "$CAM" recovery.py article > ../results/restart47.csv)
    (cd power && "$CAM" check_article.py ../results/band47.csv)
    (cd power && "$CAM" cross.py ../results/cross47.csv)
    (cd power && "$CAM" fall.py ../results/fall47.csv)
    (cd power && "$CAM" startup.py)

The power/issued files retain old result columns as historical input data. Only the inputs drive the simulation. The old history and reference results have no release authority. Small floating-point differences across compilers or CPUs require investigation before refreshing a baseline.

## Release regression

Run these checks on a clean extraction. The packet script expects both the power checker and the release gate to return 2. Any other result fails this E5 baseline, including an unexpected pass. The power test forces HOLD even with all form validations stubbed successful. Actual measurements belong in a separate returned folder.

    sh tools/check_packet.sh
    python3 tools/power_check.py
    python3 tools/gate.py forms

For firmware set ARDUINO_CLI and ARDUINO_CLI_CONFIG to the local tool and its pinned configuration, using the versions in service/firmware/build-identity.json. Use an empty external build directory. The compile log preserves toolchain warnings.

    export FIRMWARE_BUILD_DIR="$(mktemp -d)"
    (cd firmware-source && bash firmware/rev1/build.sh)
    bash firmware-source/firmware/rev1/check.sh
    python3 -B tools/recertify.py "$FIRMWARE_BUILD_DIR"
