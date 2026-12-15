# E9 GPS backup on the logger

Fit **C407, KEMET FMR0H104ZF**, on the back of the logger. The existing [GPS sheet](../../cad/GPS.kicad_sch) and [PCB](../../cad/GR86_Rev1.kicad_pcb) already implement this circuit. No daughterboard, battery, unswitched vehicle supply or second charging source is needed. The earlier [RB1 study](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/0334cf325f94b6fc6b66a1e5465f8cef18dc95ce/rev2/qualification/E9/bench/retention) is retired. Exclude it from the order and all tests.

    GPS_3V3 ── U401 internal diode / 470 Ω assumption ── U401.4 VBACKUP
                                                          │
                                 GND ── C406 100 nF ──────┤
                                                          │
                                              R412 100 Ω  │
                                               pad 2 ─────┘
                                               pad 1 ───── C407 (+)
                                                           C407 (−) ── GND

[GlobalTop MT3333 applications, pp. 9 and 33](https://cdn.sparkfun.com/assets/parts/1/2/2/8/0/GTOP_Module_Application_Note.pdf#page=33) describes a diode, resistor and supercapacitor for RTC backup. The [PA1616D datasheet, pp. 5, 10–12 and 23](https://cdn-shop.adafruit.com/product-files/5186/5186_PA1616D_Datasheet.pdf) shows its internal path and a rechargeable cell example with 1 µF bypass. E9 adapts the supercapacitor approach with 100 nF local bypass and a removable 100 Ω sense resistor. The supplier has not characterized this combination. Check the actual module revision, cold boot while the capacitor charges, startup load and reverse current. Never attach a primary cell.

## What to expect

Assume a cold start after long storage. Use five minutes powered for the pit-stop test. The receiver can retain time and navigation state only. Tracking, PPS and logging require main power. No guaranteed hold time or instant fix.

| Assumed case | 2 s on, 10 s off | Fifth short cycle from empty | 5 min on, 30 min off | Fifth crank after precharge |
|---|---:|---:|---:|---:|
| Room, 28 µA | 0.088 V | 0.428 V | 2.455 V | 2.949 V |
| Slow charge, 28 µA | 0.036 V | 0.196 V | 2.131 V | 2.418 V |
| Cold stress, 45 µA | 0.097 V | 0.493 V | 1.166 V | 2.577 V |
| Aged hot stress, 75 µA | 0.106 V | 0.536 V | 0.498 V | 2.692 V |

The floor for retention is **2.0 V**. All six discharged first-crank scenarios miss it. Record the miss and check cold recovery. For the precharged crank sequence, apply 300 s on and 10 s off then four 2 s on and 10 s off cycles. The last column reports the final outage only. Require actual uninterrupted measurements before claiming retention.

[1,110 ngspice runs](results.csv) include six scenarios with five profiles each plus 1,080 pit-stop trials. At combined loads of 18, 28, 45, 75 and 168 µA, respectively 216, 192, 102, 24 and 0 of 216 trials met the floor. These counts describe chosen inputs and carry no probability. The [part specification](https://search.kemet.com/download/specsheet/FMR0H104ZF) gives charge-system capacitance. Neither 50 Ω at 1 kHz nor 150 µA after 30 minutes of charging guarantees discharge behavior. The 168 µA stress simply adds 150 µA to a typical 18 µA receiver estimate. Measure effective discharge capacitance, total drain and the module supply before relying on a particular case.

[The deck](e9.cir) assumes 10 µs rail edges, fixed diode drop, ideal isolation, effective capacitance and lumped series resistance. The grid spans 3.15–3.465 V, 0.15–0.50 V drop, 56–180 mF including degradation, 10–200 Ω and R412 ±1%. A single current sink on pin 4 includes leakage and tapers below 10 mV. A one-pole check agrees within 1 mV above 50 mV. The [older RC sweep](../../checks/backup.csv) places the full load behind the series resistance during charge, producing a slightly lower prediction. No RF, internal startup logic, rail impedance or electrochemical dynamics are modeled. The peak modeled charge branch reaches 6.56 mA. Adding even typical 34 mA acquisition puts the branch slightly above its prior 40 mA budget. Check TP404 ripple, regulator losses and peak current with other loads active.

Set NGSPICE to ngspice 39.3 and run python3 bench/retention/simulate.py from E9. The script checks part numbers and pin mapping against the exported design. Run python3 bench/verify.py to check the saved predictions.

## Assembly and reversible isolation

The [FM series guide, §2](https://search.kemet.com/component-documentation/download/datasheet/FM0H103ZF-L1.pdf#page=16) excludes reflow for this part. Install after reflow, positive lead to pad 1 on GPS_STORE, negative to pad 2 on GND. Use the 5 mm pitch and check the 11 × 7 × 12 mm rear envelope plus any stand-off. Confirm the current part-specific process with the assembler. Family hand-solder limits are tip below 400 °C and at most 3 seconds. Keep the tip away from the case.

If startup or leakage is troublesome, disconnect every power source including USB. Measure C407 and discharge it through an insulated rated resistor, then verify below 0.1 V and check for rebound. Never short the pins. Lift R412 or remove C407 to isolate the reservoir. Leave C406 in place. Inspect the pads and repeat the cold-start, rail and reception checks. Record the changed population against the serial and withdraw any retention claim. Do not bridge R412. Follow the [ITP](../first-article/ITP.md) and [ATP](../first-article/ATP.md).
