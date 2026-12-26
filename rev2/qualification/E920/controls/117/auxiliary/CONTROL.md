# Issue 117 • rejected external clock trial

Both lots on HOLD. This archive keeps the rejected 3.3 V supply, the release timing exposure and the original negative controls. Its tables and adjacent README describe that design alone. No ordering file belongs to this archive.

The [board](../cad/GR86_Rev1.kicad_pcb) has SHA-256 `f2f08690b45dc6c98c9b0c0ea7343e271a301d5869c8cb60dd1bdfffa0ce4af6`. U151 is LM63625DQPWPRQ1. U156 uses LTC6990HS6#TRMPBF with SET 80.6 kΩ, DIV grounded and OE tied to its own filtered supply. R181 and C176 filter Y. R179 and R180 scale the clock. R182 biases SYNC above ground during Hi-Z. R175 maintains a defined free-running fallback. U1402 delays sensor excitation. [Pin and substitution tests](pins.py) use the [archived native netlist](../checks/native.xml).

## Why this circuit was replaced

The [TI data sheet](https://www.ti.com/lit/ds/symlink/lm63625-q1.pdf#page=16) leaves startup in automatic mode before the end of soft start. Even a valid clock before enable can leave 1.8 to 10 ms of PFM exposure after charging. Minimum pulse current, discharge to zero and a final transition into PWM can raise the output while the downstream loads remain small. Neither a PFM restart voltage nor a guaranteed lock waveform was available. The applied trigger and response profiles are engineering challenges. No assumption about their probability is required to reject this implementation.

* [Fixed frequency](pickup-step-HOLD.csv) passed 5,504 selected routed steps with +1.0854 and +0.4935 mV after guards. [Linear analysis](pickup-ac-HOLD.csv) passed 2,304 selected cases at ≥73.988° and ≥7.259 dB.
* [Locked operation](sync-loop-HOLD.csv) passed 5,472 cases at ≥78.948° and ≥8.309 dB. The [phase and overlap study](sync-phase-HOLD.csv) preserves 18 misses in 768 doubled-jitter and extra-current cases. ±1% was an inspection proposal. The [LTC6990 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ltc6990.pdf#page=3) gives typical jitter. It does not warrant that bound over life. [Clock loading and timing](oscillator.py) include component drift, pulse widths, SET return, output loading, supply filtering and off-state controls.
* [Paired startup](sync-coupled-HOLD.csv) applies both supply histories at the corresponding loads and packet periods. The Y range was 4.71306–4.90937 V across both meshes. At 650 mA, 16/256 exceed the local upper guard by up to 3.102 mV. At 1 A, 464/512 fail with −63.921 mV local and −38.332 mV remote. Expanding Y by another 30 mV raises that result to 480/512 and −65.0155/−39.3933 mV. [Pulse-to-PWM handoff](sync-turnover-HOLD.csv) retains explicit delayed and saturated-controller cases.
* [Installed DC](terminals-HOLD.csv) gives a +4.902 mV minimum at R814.1 and +94.64 mV on the active card. The thin isolated supervisor spur cannot carry the board's 717 mA total. Those forced loads and a dedicated 30 mA spur stress remain visible. The [tracking result](../interlock/tracking-native-HOLD.csv) gives +0.9473 mV at the selected life boundary, with −1.2368 mV for the adverse condition. The old upstream warning misses independent slow falls. Its fast removal calculations confer no slow-fall credit.

The [LTC6990 listing](https://jlcpcb.com/partdetail/AnalogDevices-LTC6990HS6TRMPBF/C689907) and [Yageo SET listing](https://jlcpcb.com/partdetail/YAGEO-AT0603BRD0780K6L/C855970) establish candidate identity only. SET drift sums opposed effects and includes a separate sulfur sensitivity from the [Yageo AT series](https://www.yageogroup.com/content/Resource%20Library/Datasheet/PYU-AT_51_ROHS_L.pdf). The supply and timing guard still require physical characterization.

## Replay

In this directory run `bash replay.sh --quick` to check the board binding, stored solver records, signals and both paired supply inputs. Run `JOBS=3 bash replay.sh --full` to extract the geometry and regenerate the electrical comparisons. Use the same KiCad 9 Python in `PY`, NumPy and Shapely Python in `CAM`, ngspice 39 in `NGSPICE`, GNU C++17 and Python 3.11. All regeneration runs in a disposable directory. The reader restores the original relative paths and imports the common historical E912 and E917 qualifications and E6 extractor. The [extraction manifest](extracted-HOLD.csv) pins both live foil solvers. The 117 comparison, coupled and quick phases were individually exercised. The combined wrapper was checked in quick mode.

The historical protocol check uses [the four pinned source files](firmware-HOLD.sha256) in this archive. They are read-only inputs for the original GPIO, recorder and clock checks. They do not form a build, image or flashing package. The [current receiver verification](../../../interlock/README.md) covers the issued application. The archived [board header](../firmware-source/firmware/rev1/cca_telemetry/src/board.h) retains the same GPIO mapping. The recording files have the following SHA-256 values.

| Recording file | SHA-256 |
|---|---|
| recorder.cpp | c05d3a4d368508bea0c3c5fd6c5ea24481dc0fb91ba78da6b5fd6fa646cd5e45 |
| media_gate.h | ad9dcb30e76d96fc5b7cca9ffada5c2f9e603d7286688c4b527709ec625c4b57 |
| sd_dividers.h | 4d298e859eec25d69e3db21523afa845d67cb1324447c59ab199399ee96802df |
