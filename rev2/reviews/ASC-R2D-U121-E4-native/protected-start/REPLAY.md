# Reproduce the 5 V engineering review

Run from this directory with KiCad 9.0.9, Python 3.11, awk and ngspice 39 with XSPICE modules. The E3 source ZIP SHA-256 is `8171134e789b60201504aa425f52d863e155e387bec25171376227bcb5ff3a2c`. The TI LM5146-Q1_TRANS library SHA-256 is `45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287`. Supply the vendor library locally. [Native source archive](../../ASC-R2D-U121/editable-PWR-E3.zip) · [TI vendor library](https://www.ti.com/lit/zip/SNVMBL1)

```sh
mkdir -p work/e3 work/trial
python3 -m zipfile -e ../../ASC-R2D-U121/editable-PWR-E3.zip work/e3
python3 -m zipfile -e ../../ASC-R2D-U121/editable-PWR-E3.zip work/trial
python3 -m zipfile -e schematic-delta.zip work/trial
kicad-cli sch export netlist --format kicadxml -o work/e3.xml work/e3/cad/GR86_Rev1.kicad_sch
kicad-cli sch export netlist --format kicadxml -o work/trial.xml work/trial/cad/GR86_Rev1.kicad_sch
kicad-cli sch erc --exit-code-violations -o work/erc.rpt work/trial/cad/GR86_Rev1.kicad_sch
python3 replay/contract.py work/e3.xml work/trial.xml power-contract.json work/trial/cad work/native
python3 replay/dc.py work/trial.xml power-contract.json work/dc
python3 replay/matrix.py work/trial.xml power-contract.json work/matrix
python3 replay/audit.py work/matrix work/audit
python3 replay/main.py work/trial.xml power-contract.json ../../../ASC-R2D/tools/system_models/keycycle.cir work/main
python3 replay/reservoir.py work/trial.xml power-contract.json work/reservoir
python3 replay/hiccup.py work/trial.xml power-contract.json work/hiccup
python3 replay/stability.py work/trial.xml power-contract.json work/loop
python3 replay/issued.py work/trial.xml power-contract.json ../../ASC-R2D-power-eco work/issued
python3 replay/issued_refine.py work/issued work/refined
python3 replay/edge.py work/trial.xml power-contract.json /path/to/LM5146-Q1_TRANS.lib work/edges
python3 replay/clock.py work/trial.xml power-contract.json ../../ASC-R2D-power-eco/timing.csv /path/to/LM5146-Q1_TRANS.lib work/clock
python3 replay/warm.py work/trial.xml power-contract.json /path/to/LM5146-Q1_TRANS.lib work/warm
python3 replay/startup_solvers.py work/trial.xml power-contract.json /path/to/LM5146-Q1_TRANS.lib work/solvers
python3 replay/vendor.py work/trial.xml power-contract.json /path/to/LM5146-Q1_TRANS.lib work/macro
python3 replay/klu.py work/macro/vendor.cir --library /path/to/libngspice.so
sha256sum -c SHA256SUMS
```

The XSPICE runners accept `--modules /path/to/ngspice/modules` for standalone distributions. Use a KLU-enabled ngspice 45.2 shared library for the last transient. Its runner raises an error if the solver stops early. The supplied schematic delta overlays E3 in a separate directory. Opening the parent PCB still opens E3 copper.

The issued replay checks both original CSV hashes and retains every input row. `source_row` starts at 1 for the first data record, excluding the header. Identical input decks share a SHA-256. The converter model uses the fitted network, a 470 mΩ external source plus R110, the issued bank type, capacitor derating, polymer capacitance/ESR/ESL, load form and waveform, reference polarity, and delayed shunt response. The energy-storage part values are scaled relative to the original 220 µF polymer. Controlled-bank rows run to 130 ms. Other issued rows run to 9 ms. The independent local sag tests run to 42 ms and the protected MAIN runs to 145 ms.

The predecessor used constant on-time and an injected FB ripple. The new controller uses a voltage-mode loop and a clock. For correspondence, the old timing-scale extremes select 830.5 and 904 kHz sensitivity stimuli, and the Type-3 passive signs select compensation tolerances. The averaged runs produce no gate edges. The separate TI pulse fixture pins local VIN, COMP and selected initial conditions to the averaged plateau at 7.5 ms and measures gate crossings during a subsequent 8 µs window. It also records rail drift. The forced COMP, ideal input and clock, nominal macro internals and 2.4 V gate threshold limit what that experiment establishes. Neither clock stimulus nor the 0.72 V dropout variant is a production limit.

In the loop calculation the two polymer branches vary independently. Exchanging the two physically identical capacitors gives the same admittance, so each distinct pair is tested once. The calculation assumes both auxiliary limiters are inactive, a voltage-mode CCM plant, a locally stiff source and typical error-amplifier behavior. In the protection screen the 128-cycle indicator comes from time continuously spent limiting in an averaged model. The LM5146 uses actual clocked valley decisions. [TI controller data, sections 8.3.10–11](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=24)

To reproduce the damped-bank alternative, run these after the native and DC exports. The parameter changes are made in the SPICE fixture. A stride of 13 selects every thirteenth issued row plus six targeted indices per source where present.

```sh
python3 replay/alternative_ac.py work/trial.xml power-contract.json work/alternative-loop
python3 replay/alternative.py work/trial.xml power-contract.json ../../ASC-R2D-power-eco work/dc/dc-extrema.csv work/alternative --stride 13 --ilim 523
```
