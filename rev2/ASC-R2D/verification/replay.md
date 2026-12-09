# Reproduce the engineering package

From the repository root, run the following in a Linux environment with KiCad 9.0.9 and 10.0.6, ngspice, a C++17 compiler, Python 3.11+, zstd, Arduino CLI 1.3.1 and esp32:esp32 3.3.6. Use the in-tree NimBLE-Arduino 2.3.6. CAM requires Gerbonara 1.6.3, Shapely 2.1, NumPy and PyMuPDF. Use an unused external work directory with space for the two firmware builds, native audit and films.

```bash
export KICAD_CLI=/path/to/kicad-9/bin/kicad-cli
export KICAD10_CLI=/path/to/kicad-10/bin/kicad-cli
export KICAD_PYTHON=/path/to/kicad-9/bin/python3.11
export KICAD10_PYTHON=/path/to/kicad-10/bin/python3.11
export CAM_PYTHON=/path/to/python-with-gerbonara-shapely-and-pymupdf
export CAM_PCB_PYTHON=/path/to/python-with-pcbnew-and-cam-dependencies
export PDF_LIB=/path/to/pymupdf/site-packages
export PCB_ASSURANCE_SRC=/path/to/pcb-assure-0.2.1/src
export ARDUINO_CLI=/path/to/arduino-cli
export ARDUINO_CLI_CONFIG=/path/to/arduino-cli.yaml
export NGSPICE=/path/to/ngspice
bash rev2/ASC-R2D/tools/replay.sh /tmp/gr86-independent-build
```

The script regenerates the native and supplier films, placement data, drawings, copper and drill checks, load-event models, ground mesh, service tests and both firmware builds. The checks bind models to actual pin assignments and parts. The new tree has its own formal run and seal. KiCad timestamps and PDF metadata can change between equivalent exports. Compare copper topology, source hashes, case results and firmware digests. Compare the issued files byte-for-byte with the submission SHA256SUMS. The [independent replay comparison](fresh-replay.json) includes every member of both ZIPs and the exact BOM, CPL, source archive, firmware identity, model CSVs and release verdict. Reproduce it with `python3 tools/compare_replay.py /tmp/gr86-independent-build/rev2/ASC-R2D` from the issue directory.

The final gate exits 2 when a regression or required case fails, and 3 when an unresolved design or production condition blocks release. Read `verification/release.json` to identify which. The audit framework reports its own findings-only verdict. An intact seal confirms the recorded bytes. The 35 first-article rows still require their individual observations and sign-offs.

```bash
cd rev2/ASC-R2D
sha256sum -c --quiet SHA256SUMS
python3 tools/assurance_archive.py unpack /tmp/gr86-issued-assurance
pcb-assure verify-evidence --run /tmp/gr86-issued-assurance
python3 tools/release.py --require-production
```

For controlled first-article evidence, set `QUALIFICATION_RECORDS` to a private directory when running `tools/formal_audit.sh`. Its `records.json` identifies the native `board_sha256` and uncompressed `app_sha256`. The `artifacts` list supplies each relative filename as `name`, `sha256` and `role`. Each `criteria` entry identifies the existing test ID, approval filename, approver, required methods and schema-defined check. An optional observation identifies its method, unit, interval or mapping, derivation, and raw filenames under `files`. Measured observations also require serial, instrument, operator and date. Input preparation checks the registered bytes. Reviewers establish the authority of the supplied records.


The passive redesign sweep consumes the ngspice decks from the fresh run. Run `python3 tools/sensor_distribution_study.py /tmp/gr86-independent-build/loop /tmp/sensor-distribution-trials.csv` from the issue directory to compare 42 alternative capacitor/series-resistor arrangements at the slowest assumed loop corner.
