# Loaded 5 V rail and high-side drive

**E4.28 remains on hold.** The 16 V bootstrap test now clears 7 V and the revised supply starts once in all eight paired tests. High-input switch current and unfinished routing still block fabrication. [Revised CAD, voltage and current tests, and open work](refit/README.md)

Keeping the LM5146-Q1 VIN pin on the protected power input raised the simulated low-input rail above 4.90 V. The auxiliary source supplies the controller bootstrap and a separate UCC27517A-Q1 upper gate driver. The controller draws VCC through its internal regulator. E4.27 now includes the driver, its enable interlock and the LT8364 auxiliary supply in the native schematic. KiCad 9.0.9 reopened the archive with zero ERC findings. The netlist check verified 141 power-sheet parts and 368 parts elsewhere. The PCB with verified connectivity is E4.26B. The E4.27 layout is in progress. [Editable E4.27 schematic and frozen lands](native-schematic.zip) · [Power sheet](power-sheet.pdf) · [Reopened ERC](reopened-erc.rpt) · [Pin and part checks](native-check.json) · [E4.26B PCB](../routing-closure/README.md)

| Powered test | Lowest TP122 | Lowest BST–SW | Shortest off-time |
|---|---:|---:|---:|
| 7.8 V, 0.99 A, clock held high, externally biased controller, 82 Ω | 4.87156 V | 9.219 V | 295.8 ns |
| Same line, load and clock, controller on protected input, 82 Ω | 4.93485 V | 9.156 V | 280.8 ns |
| Same line, load and clock, controller on protected input, 47 Ω | 4.93476 V | 9.156 V | 282.5 ns |
| 16 V, 0.15 A, locked clock, controller on protected input, 47 Ω | 4.97123 V | 7.727 V | 891.7 ns |

These are complete cycles at the end of a precharged 200 µs simulation at the 9.49 V auxiliary setting and 13 ns nominal driver delay. The externally biased comparison used a 0.5 ns maximum step. The protected-input trials in the table used 0.75 ns. The 16 V, 82 Ω run stopped early. Both 47 Ω runs passed the timing, feedback ripple, winding current and regulated voltage screens in their measured windows. The low-input run had at most 1.062 A winding current. TI characterizes the controller's pulse timing at 7 V BST–SW. [Protected-input results](internal-vcc-windows.csv) · [Earlier externally biased comparison](separate-feed-windows.csv) · [Transistor-current measurements](internal-vcc-driver-edges.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

The separate upper driver uses 3.3 Ω on charge and a diode with 0.22 Ω on discharge. The modeled low-side network uses a 1 nF capacitor, 47 Ω charge resistor and a diode with 2.2 Ω on discharge. The warm fixture accounts for the auxiliary input current, 65% conversion efficiency and a 120 mA output limit. It assumes a precharged bias supply. [Driver data](https://www.ti.com/product/UCC27517A-Q1) · [Diode model and wiring in the replay decks](replays.zip)

## Fitted driver and clock loss

At the same 0.5 ns maximum step, wiring the controller VIN to the protected input raised the 7.8 V, 0.99 A, frozen-high case from 4.871562 to 4.934717 V with the same 82 Ω low-side charge resistor. The 47 Ω case reached 4.934614 V. At 16 V and 0.99 A with the clock held low, the 13 ns simplified driver produced a 26.25 ns upper command in the measured window, below the 50 ns screen. The output stayed above 4.935 V. [Matched cases](matched-windows.csv)

The schematic-bound driver uses the fitted resistor values, three 100 nF reservoir parts, a 2.4 V rising input threshold and a 1.0 V falling threshold. Eight deliberate wiring faults were rejected. Changing R191 in the netlist changed the resistor in the generated deck. At 16 V input and 0.15 A, the 135 nF effective reservoir and fast drive produced a 6.8745 V minimum BST–SW during the early powered window. The timing screen requires 7 V. The 210 nF nominal-speed case reached 7.0154 V. The gate source resistance, delay, effective capacitance, bootstrap-loop inductance and actual installed temperature remain important. [Bound-driver results](native-driver-windows.csv) · [Mutation checks](binding-controls.json) · [TI gate-driver specifications](https://www.ti.com/lit/ds/symlink/ucc27517a-q1.pdf#page=5)

## Pickup on the E4.26B board

The electrostatic field solve used the actual filled copper and pad geometry of E4.26B. At 7.8 V and 16 V, nominal coupling and a 2× sensitivity with 200 Ω monitor source resistance gave zero false comparator crossings in the 28–68 µs windows. The smallest remaining COMP margin was 181 mV. Injecting an additional 33 pF from the switch node into the COMP monitor produced 44 and 35 false crossings respectively. The coarsest grid was 0.20 mm and the finest was 0.09 mm. The guarded parallel-plate check gave 0.395117 pF against 0.395118 pF analytically. Repeat on the finished E4.27 copper and check magnetic and common-return coupling. [Signed margins and fault controls](pickup28-decisions.csv) · [Refined high-line controls](pickup-refined28-decisions.csv) · [Geometry, extraction code and field results](monitor-coupling.zip)

## Startup and the auxiliary converter

In the first protected-input cold replays at 8 V and 16 V the integrator stopped before the first upper-gate rising edge. TP122 was below 10 mV. The cold baseline also included two 2.3 mA controller idle-current terms. Use the one-term corrective fixture before estimating startup margin. Other candidate configurations and numerical controls have their own accepted endpoints in the index. A truncated run provides no startup or regulated-window result. [Per-run outcomes](replay-index.csv) · [Input decks, solver logs, accepted samples and cycle records](replays.zip)

The fitted LT8364 power stage passed all 44 forced-switching cases across 3.8–20.173 V input and 35–120 mA output. Worst switch current was 3.5854 A against the 3.6 A review guard and 4 A datasheet minimum limit. Lowest modeled stage efficiency was 79.07%, highest drain voltage was 36.00 V and highest rectifier reverse voltage was 41.72 V. L124 bypasses R197 at low frequency and R197 damps the rectifier edge. The earlier undamped high-line case gave 3.912 A. The output clamp used for these tests cannot establish closed-loop regulation or startup. [All stage trials](bias-stage.csv) · [Switch circuits and logs](bias-stage.zip) · [LT8364 specifications](https://www.analog.com/media/en/technical-documentation/data-sheets/lt8364.pdf#page=3)

The LT8330 calculation cleared 3,584 DC and continuous-conduction timing combinations. Its separate switched-stage fixture cleared only five of 18 finite-edge cases. The LT8364 trial uses a larger switch, a lower frequency and two 22 µH XGL6060-223MEC windings. The fixture commands PWM and clamps its output to measure delivered current. Closed-loop startup, regulation and thermal performance still need testing with the fitted supply and representative parasitics. [Individual inputs and results](bias-stage.csv) · [Circuits and logs](bias-stage.zip) · [LT8364 electrical limits](https://www.analog.com/media/en/technical-documentation/data-sheets/lt8364.pdf#page=3) · [Winding data](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6060/xgl6060-223/)

## Replay

Extract the replay archive and select the case in the index. The index identifies the controller filename and SHA-256. Reconstruct it in the case’s solved directory using the TI LM5146-Q1 transient library with SHA-256 `45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287`. The tool checks both the stock and reconstructed bytes. Select the case’s input directory for the runner because it contains the output-vector commands. Copy the reconstructed controller there under the filename from the index.

```sh
python3 model_delta.py "$TI_MODEL" "model-edits/$MODEL_SHA.json" "$CASE/solved/$MODEL_FILE"
cp "$CASE/solved/$MODEL_FILE" "$CASE/input/$MODEL_FILE"
python3 "$REPLAY/gate_klu.py" "$CASE/input" "$OUTPUT" "$NGSPICE_LIB" "$NGSPICE_MODULES" --method damped --step .75 --start-us 150 --end-us 200 --save-partial
```

The example reproduces the three protected-input rows of the table. Each other warm case records its method, window and maximum step in `solved/result.json`. Cold cases use `klu_stream.py` and `cold_observations.py`. The indexed samples retain full-window extrema for completed warm solves. The per-cycle summary uses only complete cycles in the final 24 µs. [Replay tools](../replay) · [Ordering review](../HUMAN-REVIEW-BEFORE-ORDERING.md)
