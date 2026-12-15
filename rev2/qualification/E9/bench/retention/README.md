# RB1 • isolated GNSS retention experiment

[Native project](RB1.kicad_pro) · [schematic](RB1.pdf) · [top copper and legend](RB1.svg) · [PCB](RB1.kicad_pcb) · [BOM](BOM.csv) · [locations](placements.csv) · [screen](screen.txt)

This 62 × 40 mm two-layer laboratory board tests an alternative to E9's single reservoir. **Do not install RB1 in a vehicle or order the E9 logger on the strength of these results.** Its 25 mm tall fast capacitor does not fit the existing 12 mm envelope. This board deliberately leaves the logger CAD, RF keepout and procurement baseline unchanged. Routing the experiment onto the main board requires measured leakage, thermal headroom, signed fabrication rules and an enclosure decision.

## Circuit

J1.1 is a current-limited, switched **3.3 V** input. J1.2 and J2.2 are ground. J2.1 is FAST, the backup output. Never apply 5 V. C2 is rated only 3.6 V. Pin 1 on both headers and both electrolytics has a square pad. Use a polarized and labeled test loom and match the silkscreen before energizing. The two [2-position header](https://www.harwin.com/products/M20-9990245) footprints are unkeyed. The test harness must prevent swapping input and output.

U1 and R1 charge C1 immediately. U2 and R2 independently charge C2. U3 and R3 supply FAST from STORE once C1 falls below the stored voltage. Each active-low CE senses the far end of its own limiter. Separate sense and load paths make the voltage across each resistor observable. Do not connect C1 directly to C2. The common rear ground plane is continuous. Measure differential currents as (TP1 − J2.1)/R1, (TP2 − TP4)/R2 and (TP3 − J2.1)/R3 using actual four-wire resistance readings. Prefer isolated high-impedance probes. Include probe current in the drain budget.

* [TI LM66100DCKR](https://www.ti.com/lit/ds/symlink/lm66100.pdf) uses DCK-6, 0.65 mm pitch, 0.90 × 0.40 mm lands at 2.20 mm row spacing. Pins 1, 2, 3 and 6 are IN, ground, CE and OUT. The CE comparison can require 250 mV to turn on and up to 80 mV of opposite differential to turn off. Verify remote sense stability, reverse current, body diode behavior, slow rail collapse and initial conditions below 1.5 V. Each input has 1 µF local ceramic bypass. The remote sense topology has no validated manufacturer macromodel here.
* [Nichicon KL](https://www.nichicon.com/getmedia/4d20532b-3c34-4ede-b997-d41a63e4243a/e-ukl.pdf) UKL0J222MHD is a low-leakage 2200 µF 6.3 V radial part, 12.5 × 25 mm. Its 27.72 µA limit at 20 °C after two minutes does not bound the first two seconds or high temperature. Check polarity and lead forming before assembly.
* [KEMET FMR0V334ZF](https://search.kemet.com/download/specsheet/FMR0V334ZF) is 0.33 F discharge-rated, −20/+80%, 3.6 V, −40 to +85 °C, 5 mm pitch, up to 11 × 7 × 12 mm. Its 50 Ω at 1 kHz does not establish DC ESR. The 0.3 mA figure after 30 minutes of charging is **not** a guaranteed 75 µA off-state drain. Require manufacturer confirmation of repetitive charge current and allowable pulses. RB1 is a test vehicle for that uncertainty.

## What the screen establishes

[2,160 combinations](corners.csv) cover 3.15/3.30/3.465 V sources, nominal and tolerance/aging cases for each reservoir, 0.2/5 Ω fast ESR, 50/200 Ω store ESR, ±1% limiters, 0/200 ms lost startup and five combined currents. The [calculation](envelope.py) binds values to the netlist. Charge follows a first-order RC from zero with 20 mV path allowance and 250 mΩ switch resistance. Each stage sees the entire assumed drain during charge. Discharge uses constant current. The long bound ignores fast-stage energy and subtracts 250 mV hysteresis, 1 ms assumed handover and series drop. The model assumes prompt reverse isolation, regulated supply and a functioning switch above its operating threshold. It excludes internal 470 Ω charge assistance from retention but includes its current in peak load. These are conditional engineering bounds. No vendor leakage distribution, switch transient, rail ramp or actual GNSS start is simulated.

| Total drain | Both intervals passing | Minimum after 2 s on then 10 s off | Minimum after 600 s on then 1800 s off |
|---|---:|---:|---:|
| 28 µA | 432/432 | 2.898 V | 2.489 V |
| 75 µA | 432/432 | 2.509 V | 2.093 V |
| 100 µA | 360/432 | 2.302 V | 1.832 V |
| 150 µA | 224/432 | 1.888 V | 1.308 V |
| 300 µA | 16/432 | 0.646 V | 0 V |

The last all-pass integer point is 83 µA. Use **75 µA maximum including uncertainty** as the trial budget. The [five-cycle screen](repeated.csv) uses consecutive 2 s / 10 s interruptions without credit for handover. The 46.615 mA initial upper estimate on a fully discharged start excludes normal GNSS operation. That exceeds the 40 mA allocation used in E9's GPS branch model even before adding the receiver. At 1.8 V across U403 it represents about 84 mW extra during initial charging. Verify the rail first. Do not extrapolate to allowable continuous draw, interruption with C2 already full, or a shorted capacitor.

## Lab sequence

1. Inspect polarity, pin 1 and actual dimensions. Prove the current limit, overvoltage interlock below 3.6 V and discharge tool on an isolated supply. Begin with an independent current sink at FAST. Sweep the **combined** load after subtracting measured self-drain and instrument loading. Do not backdrive FAST. Measure both capacitor voltages before handling. Use a rated resistive discharge fixture between trials.
2. Start below 0.10 V on both stages. Capture J1, FAST, STORE, all three differential currents and reverse current. Repeat first-crank, five interruptions, 600 s precharge and 1800 s outage. Include cold, hot, aged parts, partially charged restarts and slow fall. Verify no rail rebound or module backfeed. A brief dip below 2.0 V fails the test.
3. Only after proving the power budget, use an isolated PA1616D carrier with the switched GPS rail and a common return. The receiver's [internal diode and path](https://cdn-shop.adafruit.com/product-files/5186/5186_PA1616D_Datasheet.pdf) must match the actual revision. Never parallel RB1 with E9 C407. Compare E9 separately with the same captures and sky conditions. Observe U401.4, PPS, fix, UTC, RF behavior and time to usable navigation. The module cannot track during the outage.
4. Save original high-bandwidth captures and conservative extrema per interval. See [evidence checks](../first-article/README.md). Reject a missed threshold, a combined drain above 75 µA, excessive charging load, prohibited reverse current or an unsupported envelope. The first-article lead must approve a smaller implementation or mechanical change before any main-board ECO.

Run bash run.sh with K9, K10 and PY as described in the [E9 verification guide](../../VERIFICATION.md). Run python3 envelope.py for the bounds. The project owns its symbol and footprint libraries. KiCad [9](drc) and [10](drc10) report zero violations, disconnected items or parity mismatches. [ERC](erc) reports zero issues. The symbols use passive pins, so layout.py independently checks pin functions and topology against the exported netlist. KiCad checks cannot establish electrical behavior or polarity on assembled parts.
