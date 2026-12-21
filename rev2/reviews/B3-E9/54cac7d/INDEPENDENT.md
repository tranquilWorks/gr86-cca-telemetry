# GR86 Rev 2 | Independent E9.17 review

20 December 2026 · [54cac7d](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/54cac7d0291095b82b5039dad1e5ee04d0370cc3) · **Hold both 25-board orders**

**Keep the new regulator as the lead candidate. Test a version without the auxiliary C206 branch before investing in another charge controller.** The original current-limit failure did not recur in the new 14 V simulation. Recording readiness, supply margins and physical routing remain open. The earlier manufacturing archive describes a different board.

## What changed and what passed

- Compared the remote head with the [handoff](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/1b364fa7f97cd8fa0cc339321da8eb25008f4547). All 545 changed files concern the new engineering project and its review. Both historical inputs passed the identity check. The fast verifier checked 541 sealed files.
- Opened the [native project][cad] with KiCad 10.0.8, exported the netlist and 21 schematic sheets and inspected sheets 4, 5 and 9. All 285 nets matched the submitted pin memberships. ERC showed only the documented unused U153 PG exclusion. After refilling zones, DRC agreed exactly with the [open list][opens] across 41 nets. **96 connections are missing**, including nine on 5V_VIN, eight on +3V3 and seven on 5V_SW. No additional DRC or parity violations appeared under the project settings.
- U121 is now LM76002QRNPRQ1 with 18 µH L121, forced PWM and a new land pattern. The simulated 1 ms forced write at 14 V produced **zero early current cuts in 500 starts**, compared with 187 in 566 complete periods on the prior model. Peak inductor current was 1.032 A. The different control architectures and sample windows preclude interpreting the counts as an SD error rate. The electrical stimulus deliberately runs even when the recording gate fails.
- U405 now charges a separate Eaton C407 GNSS store. The 1,600-case screen has 52.55 mV minimum margin beyond the 2.05 V guarded backup floor after 300 s on and 1,800 s off. Only 8.38 µA of additional leakage remains at the limiting corner. Eaton specifies nominal leakage after 100 hours at 5 V. Verify short initial charging, hot leakage, partial restarts, actual RTC continuity and position reacquisition separately.

## 1. Decide what C206 must do

The [readiness logic][logic] requires the main 3.3 V rail and C206 to stay within 2 mV. The forced service case reaches 78.4–79.6 mV mismatch. Even assuming zero capacitor leakage and an ideal switch, the 1 kΩ R168 bleed through 4.7 Ω R158 drops **15.67 mV at 3.35 V**. Waiting longer cannot remove that DC error. The 330 Ω R171 also limits incremental support from the fully charged capacitor to roughly 0.30 mA for a 100 mV droop while the bypass is off.

I repeated the 24 fitted, metered cases of the [averaged 3.3 V model][wave], matching three archived extrema in each case. I then disconnected the auxiliary load in the initial operating point and transient equations, leaving the regulator, rail capacitors, wiring model and applied loads unchanged.

| Metric | E9.17 baseline | Auxiliary branch disconnected |
|---|---:|---:|
| Worst bus minimum, 180 mA SD step | 3.181613 V | 3.182076 V |
| Worst source peak, 630 mA load release | 3.475889 V | 3.475942 V |
| Largest absolute change among bus minimum, bus maximum and source maximum | Reference | 0.62034 mV |

Both versions breach the 3.46 V source ceiling on the large release. In the disconnected trial, 40 µF effective local capacitance instead of 25 µF reduced the 20 kHz model peak to 3.451657 V. The 10 kHz stress still reached 3.511611 V. These are sensitivities. Changing capacitance also changes the real control loop.

**Next decision.** Establish the required transient or hold-up interval at the actual loads. Compare local decoupling alone against dedicated storage under bias, temperature, startup, SD and radio peaks, release, rapid power cycling, rail discharge and restart. Keep C162 and GNSS C407 separate. If a simpler circuit meets the functional requirements, explicitly retire obsolete branch-specific tests with rationale. If hold-up is essential, show a discharge path capable of delivering the required current. Preserve current limits, safe reset, honest timestamps and autonomous recovery. Keep the present readiness failure open until that decision.

## 2. Close both sides of the 5 V budget

I applied the wider resistor limits already present in [the static calculation][divider] to the [switching model][logic]. The first row reproduced the archived corners.

| Divider assumption | Minimum T during maxLDO charge | Maximum P during upperLowC16 release | Lower / upper margin |
|---|---:|---:|---:|
| Submitted dynamic case | 4.902421 V | 5.096680 V | +1.921 / +2.820 mV |
| 100 K and 500 ppm on main legs, original trim tolerance | 4.900076 V | 5.099100 V | −0.424 / +0.400 mV |
| Project 125 K and 1,000 ppm stress | 4.895163 V | 5.104225 V | −5.337 / −4.725 mV |

The target is 4.9005–5.0995 V. These are opposite tolerance corners, not measurements or predicted field aging. A nominal setpoint shift alone cannot recover both. Bound ratio drift after soldering and over life, compare tighter tracking, and reduce transient excursion. Repeat all four nodes with routing drop and realistic load edges. Verify stability, prebias and thermal margin with the selected parts. Review applicability of the legacy 13 mV feedback ripple floor against the new controller's peak-current control and compensation requirements. Avoid injecting artificial noise to meet that old screen.

**Input collapse.** In the [fitted 100 µs fall cases][slew], EN exceeds VIN by 0.703 V in the refined nominal case and 2.313 V with adverse timing. TI specifies an EN maximum of VIN + 0.3 V. Establish the physically possible fall envelope at both pins, account for retained charge, and provide clamping or coordinated discharge if the bound cannot be met. This is a forced stress with unresolved physical applicability. Crank dropout permission does not authorize overstressing a pin. Also resolve the 930 mA inclusive limit, F101 duty and 60 °C thermal case.

## 3. Resolve C407 insertion and factory sourcing

The E9.17 [slot model][fit] assumes 1.90 × 0.85 mm plated slots. At 0.5° yaw, 0.52 mm maximum lead diameter, 12.3 mm maximum pitch and 25 µm residual centering error, the lateral margin changes as follows.

| Slot undersize / position allowance | Calculated spare |
|---|---:|
| Project 50 / 50 µm | +11.33 µm |
| Published 80 µm undersize, project 50 µm position | −3.67 µm |
| Published 80 / 75 µm, used together conservatively | −28.67 µm |

The last case treats the published position allowance as relative lead error. Common translation could be absorbed in assembly. Even the width-only change removes guaranteed clearance under the other model assumptions. Obtain a tighter finished-slot and pair-position guarantee or revise the lands. Recheck annular ring, aspect, neighbor clearance, lead forming, vent and tooling. Eaton prohibits IR or convection reflow for this pack. Require a confirmed factory secondary solder process.

[Factory ledger][factory] totals 366 SMT and ten manual factory placements per board. Owner installation remains U401 PA1616D only. Of 162 factory MPNs, four lack catalog codes in the ledger (R155, L121, D122, R123), 34 lack stock data and 12 more were historically short for one 25-start floor. No live inventory, assembly acceptance, stack approval or landed quote was obtained. Confirm the six-layer stack, registration, holes, mask, via treatment and USB impedance before final routing. Reissue all manufacturing files after closure.

## 4. Inspection and evidence

The earlier impossible UTC and out-of-window record cases now trigger refusals in the offline tests. The partial nonblank first read also holds both targets. A distinct traceability issue remains in [reacquisition][custody]. In a disposable station test, two incomplete erased logger reads and two independent signed dispositions permitted an I04 receipt sequence A → B → A with fresh I05 requests. The third attempt reached packaging. Check receipt uniqueness across the complete chain, including retries, and test both targets. This required signed authorizations. No automatic release occurred. Rebind acceptance to the completed 376-placement build before physical use.

**Replay limits.** I ran the checksum and input checks, the standard verifier, a fresh converter replay, all five auxiliary SPICE decks and the independent cases. The auxiliary checks passed. Local tools were KiCad 10.0.8 and the ngspice 44.2 shared library with a scratch batch adapter. The archived toolchain specifies KiCad 9.0.9 and 10.0.6 plus ngspice 39. I did not recreate that exact environment.

The fresh converter comparison **failed** its strict numerical match on the input transient table. Thirteen of fourteen tables matched, including all 62 switching cases. The 24-case input replay differed in 25 fields beyond tolerance. The largest turnoff voltage difference was 43.7 mV in key-cycle case 16. No recorded margin changed sign and start/stop counts agreed. Reproduce under the pinned solver, compare the traces and interpolate threshold crossings before changing tolerances. Keep this as an open reproducibility issue.

All eight inspection commands passed in the full checkout, including representative and routine trials. All 16 physical dispositions remain blocked. The synthetic station still uses the prior control population.

## Reproduce the added tests

From a trusted, clean checkout at the reviewed SHA, use Python 3.11+, GNU C++17 and the repository's OpenSSL test dependencies. The companion script in this review directory runs against the sealed E9.17 input. From the root of this handoff branch run the following.

~~~bash
python3 -B rev2/reviews/B3-E9/54cac7d/GR86_E917_Checks_54cac7d.py --custody
~~~

This runs the two dynamic corners, reservoir comparison, slot calculation and synthetic receipt reuse. Exit zero means the findings reproduced. For the stock checks follow [VERIFICATION.md][verify]. No physical tests or order actions were taken.

## Primary references

- [TI LM76002-Q1, sections 6.1, 7.3.1 and 7.3.9](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf)
- [Vishay TNPU series, endurance tests on page 6](https://www.vishay.com/docs/28779/tnpue3.pdf)
- [Eaton PHV electrical limits, outline and solder process](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf)
- [JLCPCB capabilities, hole position and plated slots](https://jlcpcb.com/capabilities/pcb-capabilities)

[cad]: https://github.com/tranquilWorks/gr86-cca-telemetry/tree/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/cad
[opens]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/checks/unrouted-HOLD.csv
[logic]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/buck/switched.cpp
[wave]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/auxiliary/waveform.py
[divider]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/buck/design.py
[slew]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/buck/slew-HOLD.csv
[fit]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/design/fit.py
[factory]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/factory/lots-HOLD.csv
[custody]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/operator/custody.py
[verify]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/54cac7d0291095b82b5039dad1e5ee04d0370cc3/rev2/qualification/E917/VERIFICATION.md
