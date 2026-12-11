# Loaded 5 V rail and high-side drive

Keeping the LM5146-Q1 VIN pin on the protected power input raised the simulated low-input rail above 4.90 V. The auxiliary source supplies the controller bootstrap and a separate UCC27517A-Q1 upper gate driver. The controller draws VCC through its internal regulator. The proposed circuit is an electrical trial. The [latest editable board](../routing-closure/README.md) still has the earlier gate network.

| Powered test | Lowest TP122 | Lowest BST–SW | Shortest off-time |
|---|---:|---:|---:|
| 7.8 V, 0.99 A, clock held high, externally biased controller, 82 Ω | 4.87156 V | 9.219 V | 295.8 ns |
| Same line, load and clock, controller on protected input, 82 Ω | 4.93485 V | 9.156 V | 280.8 ns |
| Same line, load and clock, controller on protected input, 47 Ω | 4.93476 V | 9.156 V | 282.5 ns |
| 16 V, 0.15 A, locked clock, controller on protected input, 47 Ω | 4.97123 V | 7.727 V | 891.7 ns |

These are complete cycles at the end of a precharged 200 µs simulation at the 9.49 V auxiliary setting and 13 ns nominal driver delay. The externally biased comparison used a 0.5 ns maximum step. The protected-input trials in the table used 0.75 ns. The 16 V, 82 Ω run stopped early. Both 47 Ω runs passed the timing, feedback ripple, winding current and regulated voltage screens in their measured windows. The low-input run had at most 1.062 A winding current. TI characterizes the controller's pulse timing at 7 V BST–SW. [Protected-input results](internal-vcc-windows.csv) · [Earlier externally biased comparison](separate-feed-windows.csv) · [Transistor-current measurements](internal-vcc-driver-edges.csv) · [TI timing conditions](https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=9)

The separate upper driver uses 3.3 Ω on charge and a diode with 0.22 Ω on discharge. The modeled low-side network uses a 1 nF capacitor, 47 Ω charge resistor and a diode with 2.2 Ω on discharge. The warm fixture accounts for the auxiliary input current, 65% conversion efficiency and a 120 mA output limit. It assumes a precharged bias supply. [Driver data](https://www.ti.com/product/UCC27517A-Q1) · [Diode model and wiring in the replay decks](replays.zip)

## Startup and the auxiliary converter

In the first protected-input cold replays at 8 V and 16 V the integrator stopped before the first upper-gate rising edge. TP122 was below 10 mV. The cold baseline also included two 2.3 mA controller idle-current terms. Use the one-term corrective fixture before estimating startup margin. Other candidate configurations and numerical controls have their own accepted endpoints in the index. A truncated run provides no startup or regulated-window result. [Per-run outcomes](replay-index.csv) · [Input decks, solver logs, accepted samples and cycle records](replays.zip)

The LT8330 calculation cleared 3,584 DC and continuous-conduction timing combinations. Its separate switched-stage fixture cleared only five of 18 finite-edge cases. The LT8364 trial uses a larger switch, a lower frequency and two 22 µH XGL6060-223MEC windings. The fixture commands PWM and clamps its output to measure delivered current. Closed-loop startup, regulation and thermal performance still need testing with the fitted supply and representative parasitics. [Individual inputs and results](bias-stage.csv) · [Circuits and logs](bias-stage.zip) · [LT8364 electrical limits](https://www.analog.com/media/en/technical-documentation/data-sheets/lt8364.pdf#page=3) · [Winding data](https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6060/xgl6060-223/)

## Replay

Extract the replay archive and select the case in the index. The index identifies the controller filename and SHA-256. Reconstruct it in the case’s solved directory using the TI LM5146-Q1 transient library with SHA-256 `45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287`. The tool checks both the stock and reconstructed bytes. Select the case’s input directory for the runner because it contains the output-vector commands. Copy the reconstructed controller there under the filename from the index.

```sh
python3 model_delta.py "$TI_MODEL" "model-edits/$MODEL_SHA.json" "$CASE/solved/$MODEL_FILE"
cp "$CASE/solved/$MODEL_FILE" "$CASE/input/$MODEL_FILE"
python3 "$REPLAY/gate_klu.py" "$CASE/input" "$OUTPUT" "$NGSPICE_LIB" "$NGSPICE_MODULES" --method damped --step .75 --start-us 150 --end-us 200 --save-partial
```

The example reproduces the three protected-input rows of the table. Each other warm case records its method, window and maximum step in `solved/result.json`. Cold cases use `klu_stream.py` and `cold_observations.py`. The indexed samples retain full-window extrema for completed warm solves. The per-cycle summary uses only complete cycles in the final 24 µs. [Replay tools](../replay) · [Ordering review](../HUMAN-REVIEW-BEFORE-ORDERING.md)
