# ASC-R2D voltage review

The later [routed PWR-E2 review](../ASC-R2D-power-eco/README.md) contains the main-rail and cold-start fixes, the sensor PCB and updated verification.

**Hold the order.** The fitted sensor supply comes within 0.161 mV of the 4.90 V limit in the TPS63070 switching simulation. The proposed change clears the earlier sensitivity sweep. Its turn-on behavior and the separate main-supply failure keep it out of the fabrication package.

## Editable schematic

The patch changes R507, R1404 and C501, adds feedback capacitor C1409, and adds polarized reservoir C507 at the sensor rail. I applied it to a clean copy of the issued KiCad project and re-exported the netlist. Both the fitted and trial schematics passed ERC with zero violations. All 1,088 existing pin connections match. The four new capacitor pins land on their intended nets, including C507's positive terminal on OIL_5V. The changed lands, placement and routing still need a trial PCB. [Editable patch](voltage-trial.patch) · [Two changed schematic sheets](trial-schematic.pdf) · [Native pin and part report](native-verification.json)

## Sensor supply

The test puts the full 0 to 75 mA step on J704, the connector with the largest modeled supply-plus-return resistance. It uses a 1 µs load edge and the original 4.90–5.10 V board limit. The native BOM and nets were re-exported from the issued KiCad schematic. The regulator is in forced PWM mode.

| Simulated circuit | Assumed control-loop sweep | Meaning |
| --- | --- | --- |
| Fitted ASC-R2D | 28 of 48 passed, 4.824254–5.173158 V | The new test reproduces every issued minimum and maximum within 2 µV. |
| R507 from 0.30 Ω to 0.020 Ω and R1404 from 12 Ω to 14.3 Ω | 37 of 48 passed | Less series loss helps. These two substitutions alone leave failing cases. |
| Same substitutions, 220 nF across R1401 plus R1402 and a 220 µF reservoir between OIL_5V and ground | 384 of 384 passed, 4.907272–5.092347 V | This leaves 7.27 mV to the closer limit. The smallest estimated phase margin was 31.98°. Hardware stability and the available capacitor land remain open. |

The 384 cases cross the 48 issued combinations with two feedback-capacitor values, two reservoir values and two reservoir ESR values. The effective ranges are 176–242 nF, 160–264 µF and 20–80 mΩ. Each revised case runs for 5 ms. The independent loop model includes a single current pole at five times its natural frequency. It omits switching, startup, eFuse limiting, and semiconductor temperature dependence. [Full per-case results](feedback.csv)

## Manufacturer switching model

The test uses Texas Instruments' TPS63070 transient model, Final 1.00, dated July 22, 2016. The 20,676-byte library has SHA-256 `251545a36d3a9d9295eb00a061f622ef492035feacaaef2a61bf33f606caddb8`. The retrieved copy matches the complete digest reported independently. The simulator read the library without edits. The model covers PWM/PFM operation, enable and current limiting. Its release notes exclude temperature effects and operating and shutdown currents. [TI model listing](https://www.ti.com/product/TPS63070#design-tools-simulation) · [Pinned model copy](https://github.com/chevalierid/alan-setup/blob/cf122ced7b84a18475356bcdca4c6fbbecd24047/fab/kicad/libraries/pspicetilib/TPS63070_TRANS.LIB) · [Independent checksum](https://github.com/WKDev/designhouse/blob/b27cf017b92bf5b5ab46b14d45cc01199392af82/01-stm32g474-board/simulation/resume-20261105/TPS63070_CONVERGENCE.md)

Each four-case test crosses 4.90 and 5.10 V input with the low and high feedback corners. It uses 35% effective ceramic capacitance, the assumed 250 mΩ U501 on-resistance, the 100 °C copper values and a nominal 1.5 µH inductor. It applies the 100 K divider drift and ±1% reference budget externally. The source resistance is assumed to be 15 mΩ. Input ripple, capacitor ESL, sensor cable and converter temperature effects require separate evidence. [Converter specifications](https://www.ti.com/lit/ds/symlink/tps63070.pdf) · [Inductor specifications](https://www.coilcraft.com/en-us/products/power/high-voltage-inductors/xfl/xfl4020/xfl4020-152/)

With the sensor rail established, all four fitted-board runs passed the load step, 4.900161–5.093097 V. The two resistor changes increased that range's lower bound to 4.911761 V and lowered its upper bound to 5.083515 V. With U501 forced on from power-up, the fitted connector peaked at 5.144059 V and the two-resistor trial at 5.135485 V. That diagnostic bypasses the physical eFuse slew control. A connector powered through the actual eFuse has a different start. [Fitted results](fitted.csv) · [Two-resistor results](trim-study.csv)

The fitted low-side run reached 4.900165 V with a 2.5 ns maximum step, compared with 4.900161 V at 5 ns. The close result persists at the finer timestep. [Finer-step repeat](refined.csv)

With the proposed capacitors precharged, all four switching runs stayed within **4.919517–5.082679 V**. Independent buffers tracked the live capacitor-terminal voltages during setup and disconnected at 0.70 ms. The candidate circuit then handled the load application at 1.00 ms and release at 1.30 ms. This tests a powered circuit. In the separate discharged-capacitor trial, the connector was at 3.952–4.032 V and still rising at 1.65 ms. One 5 ns run stopped at 1.141 ms due to a solver convergence error. The same circuit completed with a 2.5 ns maximum step. The physical eFuse ramp has a much longer timescale. [Powered circuit results](precharged.csv) · [Discharged circuit results](compensated.csv) · [Completed finer-step retry](cold-retry.csv) · [Simulator decks and logs](ngspice-evidence.zip)

## Protection and readiness

U501's fitted 2.2 µF timing capacitor sets the protected output ramp. Extra reservoir capacitance draws current while that output rises. With all 75 mA of sensor load already present, the added 220 µF calls for as much as 142.32 mA in the ramp calculation. The TPS26600 specifies an 80 mA minimum short-circuit limit at 5 V across its switch and an 85 mA minimum overload limit at 1 V across it, under the published test conditions. Exceeding those values can slow or interrupt startup. Actual behavior depends on the sensor's turn-on current and U501's response. [eFuse specifications, sections 7.5 and 9.3.4](https://www.ti.com/lit/ds/symlink/tps2660.pdf)

The schematic trial increases C501 to 47 µF. This keeps the modeled peak at 78.16 mA or less across the selected corners, at the cost of a 0.59–2.97 s ramp to 5 V. At 22 µF the peak is 81.74 mA. The calculation includes a 35% lower bound on effective timing capacitance, 120% upper output capacitance and the limits on timing current and ramp gain. It does not establish a guaranteed current threshold at 5 V input. Qualification must cover actual eFuse turn-on, restart with a precharged output, all four loaded sensors, the allowable time to the first valid pressure sample, and fault clearing with the extra stored energy. [Ramp and current results](inrush.csv)

## Main 5 V supply and order status

The separate U121 main supply still fails the 0.15 to 0.99 A stress step. A 264 µF effective, 15 mΩ local reservoir reached 4.860569–5.093182 V in the additional 32-case test. Even 1,200 µF at 15 mΩ reached only 4.860523 V on the low side. This trial used the issued LM5013 solver and crossed line, reference, connected bank, temperature assumptions and load model. The low-voltage failure rules out a reservoir-only repair. [Main-supply cases](core-reservoir.csv) · [Issued main-supply and first-article status](../../ASC-R2D/verification/qualification.md)

These are circuit trials. The factory BOM, schematic, PCB and films still describe the fitted R2D. Keep the supplier packet on hold until the selected circuit and physical layout pass the voltage, protection and qualification checks. The unresolved screen, harness and supplier checks are in the [order review](../../ASC-R2D/HUMAN-REVIEW-BEFORE-ORDERING.md).

## Replay

Use Python 3, KiCad CLI, ngspice with PSpice compatibility and XSPICE code models, and a C++17 compiler. Run from the repository root with a fresh scratch directory. Set the model path to the downloaded library. The program checks its digest. A switching run returns 1 for an out-of-window measurement or an incomplete simulation. Each CSV distinguishes those outcomes.

```sh
study=rev2/reviews/ASC-R2D-voltage
model=/path/to/TPS63070_TRANS.LIB
work=$(mktemp -d)
python3 "$study/check_trial.py" "$work/kicad" "$work/native-verification.json"
cp "$work/kicad/fitted.xml" "$work/native.xml"
python3 "$study/feedback.py" "$work/native.xml" "$work/feedback.csv"
python3 "$study/inrush.py" "$work/native.xml" "$work/inrush.csv"
python3 "$study/core_reservoir.py" "$work/native.xml" "$work/core-reservoir.csv"
for variant in fitted trim compensated precharged; do
    python3 "$study/switching.py" "$model" "$work/native.xml" "$work/$variant" "$work/$variant.csv" --variant "$variant"
done
python3 "$study/switching.py" "$model" "$work/native.xml" "$work/refined" "$work/refined.csv" --case 4.9 .35 -1 .25 --step-ns 2.5
python3 "$study/switching.py" "$model" "$work/native.xml" "$work/cold-retry" "$work/cold-retry.csv" --variant compensated --case 4.9 .35 1 .25 --step-ns 2.5
```
