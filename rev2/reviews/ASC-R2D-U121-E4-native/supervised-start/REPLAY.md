# Reproduce E4.9

Use KiCad 9.0.9, Python 3.11, a C++17 compiler, awk and ngspice 39 with XSPICE modules. Use ngspice 45.2 with KLU for the independent cold-start replay. The released E3 CAD archive is SHA-256 `8171134e789b60201504aa425f52d863e155e387bec25171376227bcb5ff3a2c`. The vendor library SHA-256 is `45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287`. The replay scripts verify the model, protected MAIN source or issued CSV identity wherever applicable. [E3 archive](../../ASC-R2D-U121/editable-PWR-E3.zip) · [TI library](https://www.ti.com/lit/zip/SNVMBL1)

Run from this directory. Set `TI_MODEL` to the extracted LM5146-Q1_TRANS library and `NG_SHARED` to the KLU-enabled libngspice. For a standalone ngspice distribution, supply the installed XSPICE directory via `--modules` on the vendor-model commands.

```sh
mkdir -p work/e3 work/trial
python3 -m zipfile -e ../../ASC-R2D-U121/editable-PWR-E3.zip work/e3
python3 -m zipfile -e ../../ASC-R2D-U121/editable-PWR-E3.zip work/trial
python3 -m zipfile -e schematic-delta.zip work/trial
kicad-cli sch export netlist --format kicadxml -o work/e3.xml work/e3/cad/GR86_Rev1.kicad_sch
kicad-cli sch export netlist --format kicadxml -o work/native.xml work/trial/cad/GR86_Rev1.kicad_sch
kicad-cli sch erc --exit-code-violations -o work/erc.rpt work/trial/cad/GR86_Rev1.kicad_sch
python3 replay/contract.py work/e3.xml work/native.xml power-contract.json work/trial/cad work/contract
python3 replay/dc.py work/native.xml power-contract.json work/dc
python3 replay/loop_grid.py work/native.xml power-contract.json work/loop
python3 replay/refine_loop.py work/native.xml power-contract.json work/loop/summary.json work/loop-refined
python3 replay/matrix.py work/native.xml power-contract.json work/matrix
python3 replay/audit.py work/matrix work/audit
python3 replay/hiccup.py work/native.xml power-contract.json work/hiccup
python3 replay/reservoir.py work/native.xml power-contract.json work/reservoir
python3 replay/main.py work/native.xml power-contract.json ../../../ASC-R2D/tools/system_models/keycycle.cir work/main
python3 replay/issued.py work/native.xml power-contract.json ../../ASC-R2D-power-eco work/issued
python3 replay/issued_refine.py work/issued work/issued-fine
python3 replay/edge.py work/native.xml power-contract.json "$TI_MODEL" work/edges
python3 replay/clock.py work/native.xml power-contract.json ../../ASC-R2D-power-eco/timing.csv "$TI_MODEL" work/clock --timeout 300
python3 replay/warm.py work/native.xml power-contract.json "$TI_MODEL" work/warm
python3 replay/closed_clock.py work/warm work/closed --duration 350 --window 40 --timeout 600
python3 replay/vendor.py work/native.xml power-contract.json "$TI_MODEL" work/cold
python3 replay/klu.py work/cold/vendor.cir --library "$NG_SHARED"
python3 replay/startup_parasitics.py work/native.xml power-contract.json "$TI_MODEL" work/parasitics "$NG_SHARED"
python3 replay/enable_window.py work/native.xml power-contract.json work/brownout --pairs 68100/3830
python3 replay/cold_trap.py work/native.xml power-contract.json "$TI_MODEL" work/trapezoidal
python3 replay/losses.py work/native.xml power-contract.json ../../ASC-R2D-power-eco/main.csv work/losses
sha256sum -c SHA256SUMS
```

The loop grid varies each branch's capacitance, ESR (0, 10, 40 or 120 mΩ), return inductance (15 or 100 nH), damper resistance (±1.9375%) and damper inductance (0.5 or 5 nH) independently. Identical branch permutations give identical admittance. Every stage CSV row summarizes all 32 compensation profiles, gives the number rejected and identifies the profiles with the lowest phase and gain margins. The JSON gives the factor order. The finer replay samples 4,097 log-spaced frequencies for each limiting curve. Error-amplifier gain and bandwidth, PWM gain and delay are model assumptions. Active current limiting and soft start require time-domain tests.

The averaged transient includes the low or high DC-resistance and leakage extrema, correlated with the source-row reference. Regulated sampling starts at 6 ms. A negative-control row connects a discharged bank directly. The TI pulse fixture seeds local VIN, COMP, TP122 and winding current from the 7.5 ms averaged sample. It holds COMP and records actual modeled gate crossings from 16 to 24 µs plus the rail drift in that interval. The separate feedback-connected warm run starts from a precharged rail. The full cold-start circuit uses the unchanged vendor library. Each fixture's reported time window and initial conditions matter when comparing results.
