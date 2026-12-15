# E9 independent review response

**[46c response and current decision](REVISION.md) · Engineering hold.** Historical rationale follows. Use the new limits and files linked above.

[December 15 implementation and hold decisions](ROUTING-RESPONSE.md) supersede the original commissioning and startup assumptions.

[Original review](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/d9469c1014020acbf021e477f75e25c175685396/rev2/reviews/B3-E9/README.md) · [Before](checks/review-before.txt) · [After](checks/review-after.txt) · [Regression results](checks/host-tests.txt) · [Target builds](checks/builds.txt)

**Prototype candidate on hold.** The software changes are implemented and exercised on the host. The power figures below define a limited first-article test proposal. The vehicle loads, fixture, display and materials have no physical sign-off. Require written DFM, exact allocations, budget and fit decisions before placing a small prototype order. A 25-unit run remains a separate decision.

## P1 • Power at the loads

[Allocations](checks/allocations.csv) give mA except the last column in A. [384 combinations](checks/concurrent.csv) cover 8, 12 and 16 V **local to U121**, 60 and 85 °C, 43.4 and 70 °C/W and 75–90% buck efficiency. Use the following **test limits** only if the actual hardware meets them. The historical_local_screen column preserves this earlier calculation. Use the revised phase limits for the current candidate. The inputs are bounded load scenarios, without a probability or a guaranteed maximum. Firmware does not enforce these allocations.

| At 8 V local, 80% U151 efficiency, 43.4 °C/W | Recording | SD write after C206 settles | Simultaneous peaks |
|---|---:|---:|---:|
| 3.3 V total | 538.44 mA | 773.44 mA | 1065 mA |
| U151 input | 503 mA | 722 mA | 995 mA |
| Total U121 including 8 mA local | 685 mA | 911 mA | 1213 mA |
| Estimated junction at 60 °C | 91.2 °C | 108.0 °C | 138.8 °C |
| Estimated junction at 85 °C | 116.2 °C | 133.0 °C | 163.8 °C |
| F1 combined with separate display | 0.869 A | 1.741 A | 2.023 A |
| Resistance only, excludes startup and diode losses | 8.224 V | 8.359 V | 8.458 V |

* Start the instrumented evaluation with local inputs of 8, 12 and 16 V and enclosure ambient ≤60 °C. Require measured thermal resistance ≤43.4 °C/W or repeat the analysis. At 70 °C/W the settled write allocation held at 60 °C predicts 137.4 °C. Exclude 85 °C sustained high load, all-peaks operation, an external active antenna and arbitrary extra loads. Brief crank interruptions may reset the unit. Measure recovery separately. Never infer pulse survival from steady dissipation.
* Treat every listed load as concurrent at 100% duty within its scenario, including BLE, card writes, passive CAN1, CAN2 controller and transceiver, terminated RS-485 and auxiliary digital loads. No credit for time averaging. U1102 gets 65 mA while driving, enough to screen a 3.4 V / 60 Ω ideal termination plus 8 mA. Check the actual [THVD2410](https://www.ti.com/lit/ds/symlink/thvd2410.pdf) and bias network. The 45 mA GNSS target includes headroom above typical 34 mA acquisition at 1 Hz. Firmware requests 10 Hz. Add 2 mA LDO/logic and the entire 6.556 mA empty-C407 peak simultaneously. Measure actual overlap, antenna bias, switched-bulk charge, radio peaks and hot card demand. Other digital includes IMU, expander, level translators, LEDs, pullups and ADC digital supply.
* The [LM63625-Q1](https://www.ti.com/lit/ds/symlink/lm63625-q1.pdf) and [TPS63070](https://www.ti.com/lit/ds/symlink/tps63070.pdf) efficiencies must be measured including magnetics. Derive required performance from current limits. For the historical 20 mA bulk comparison at 790 mA and 3.4 V, allowing 4.55 V minimum input, 0.99 A external ceiling and 180.5 mA for the other branches requires ≥72.9% U151 efficiency. Specifying ≥80% leaves about 72 mA unused. At the 78 mA sensor allocation (75 mA ports plus 3 mA local), 5.10 V and 4.65 V input, 80% allows 107 mA and 99.5 mW conversion loss. Allow 10 mA separately for R906 and analog circuitry and 10 mA for other +5V housekeeping. The [LM5164-Q1](https://www.ti.com/product/LM5164-Q1) 1 A ceiling includes the additional 8 mA. Require the measured U121 load ≤0.93 A for these trials. Exceeding an allocation calls for new limits or hardware before operating there.
* [Path extraction](checks/paths.csv) uses 125 °C minimum foil. Bound shared runs by applying the whole rail current to each end path separately. From 4.90 V at TP122 assume 50 mΩ per zero link or U152, R906 at 1.01 Ω, R153 at 12 mΩ, U801 at 150 mΩ, 30 mV return allowance per rail, minimum sources 3.20 V digital and 3.15 V GPS. At the settled allocation predicted minima are 4.679 V U151, 4.741 V U1401, 4.782 V analog, 3.119 V GPS, 3.118 V ESP, 3.040 V SD and 3.032 V for the longest modeled digital path. Require actual downstream rail, ripple, reset and peripheral limits including returns. Use the separate [sensor study](checks/sensor.csv) and measure TP505 and the far loom. Allow 0.25 Ω main branch including R110, 0.10 Ω common, 0.30 Ω display protection and 0.20 Ω screen loom. Screen F101 at 0.80 A and display at 1 A pending hot fuse and inrush evidence. Verify upstream protection, connector and common return at the combined peak. The display estimate is independent of U121.
* [60 finer-step runs](checks/refinement.csv) replay hot UVLO 1178 and 197 and timing 255, with 150 mA preload and four final loads. All passed. TP122 spans 4.91836–5.08962 V on the issued trials. The smallest residual at UVLO 1178 changes from 0.00789 to 6.88765 ns as steps shrink from 5 to 0.3125 ns. The solver enforces an off-time floor. This residual has no physical precision claim. Measure switching and restart under downstream load. [The full exact sweep](checks/regulator.csv.gz) reproduced byte for byte.

## P2 and P3 • Manufacturing

[708 exterior segments below 0.16 mm](checks/outer-review.csv) include 349 front and 358 back at 0.150 mm and one front at 0.157401 mm. The [capability table](https://jlcpcb.com/capabilities/Capabilities?type=1) and [copper guide](https://jlcpcb.com/help/article/jlcpcb-copper-weight) differ. Obtain a signed disposition of widths and spaces on both sides. Keep the native rules pending that decision. A 0.16 mm requirement triggers a native reroute with repeat DRC, returns, rail, coupon, impedance and CAM review. Preserve both USB structures and evaluate configurable driver damping if copper changes. [31 missing fitted bodies and three access checks](checks/fit-review.csv) need mechanical evidence. Verify case, lead forming, vibration, contact and antenna access. Land presence alone cannot clear fit.

The [0.160 mm routing study](bench/outer160/README.md) cleared all 152 routing errors on a copy. Nine 0.150 mm land gaps remain at U1301 and U1401. The RFQ now asks for separate written acceptance of those gaps. Original E9 copper and release status are unchanged.

[Procurement](bench/procurement/README.md) separates identity from allocation. TE pricing and quantity were withdrawn. The Yageo alternate was rescreened with the larger endurance allowance. The [request](bench/procurement/RFQ.md) covers both quantities and all seven [owner splits](bench/procurement/splits.txt). No requests sent, parts substituted or allocation claimed.

## Software evidence

| Finding | Disposition |
|---|---|
| R1 | Header and binding validated together. Continuations consume both records without copying either. [Three-segment replay](desktop/test_review.py) compares byte-identical data, reopens and checks sequence, truncation, CRC and identity faults. |
| R2 | Raw pressure uses SIG acquisition. Filtered pressure uses calculation. UTC is mapped independently. Missing timestamps stay missing. [Tests](desktop/test_review.py) cross the low-word timer wrap. |
| R3 | Explicit same-trip manifest validates ordered boot and unit identities plus source hashes. [Coverage](desktop/trip.py) reports only the bracketed interval and uncertainty. Filters never cross families. |
| D1 | Real Monitor refresh through framing and dash decoder passes with flags 0x07. Pauses and ended sessions have no explicit state bit. Stopped updates expire and invalidation clears the display. |
| D2 | Boxed 28141 is selected. The renderer has a 40 ms periodic target. Verify visible changes independently of subscription rate. |
| D3 | Counter changes latch DATA LOSS until a different valid boot. Full-media recovery uses powered-down card removal. See [software guide](SOFTWARE.md). |
| C1 | Station checks requested, stored and rebooted points, bounds, MAC, version, binding, write revision and CRC. Wrong persistent bounds abort. |
| C2 | The original probe still reports OBSERVED because it calls the runtime undervoltage guard directly. That guard must continue rejecting all 170 adverse cases. [The commissioning path](station/corners.py) separately tests the compiled sketch command, all 170 simulated runs with save and CRC reload and 10,880 gain/ADC endpoint pairs. No physical fixture qualification. |

See [ITP](bench/first-article/ITP.md) and [ATP](bench/first-article/ATP.md). Every physical row is pending.
