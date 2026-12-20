# GR86 Rev 2 · Independent engineering review of E9.16

**Hold both 25-board orders. Proceed with a power redesign.** [8d9e71d](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9) on `design/asc-r2d-e916-power-decision` is one commit after the assignment. It changes the analysis and inspection procedures. The physical product is still E9.13, tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. The retained E9.14 manufacturing archive still describes the rejected configuration. No new PCB, replacement regulator implementation or qualified assembly was issued.

## Decision for the next revision

| Item | Recommendation | Reason |
|---|---|---|
| LM5164, issued 6 µH | Replace U121 | Repeated current limiting during a normal modeled write, independent of crank. |
| LM5164, 18 µH trial | Stop further passive tuning | Small remaining step reserve, early ramp reversal and repeated short switching intervals. |
| LM76002QRNPRQ1 | Retain as an engineering candidate | Better current reserve, but the proposed operating mode, voltage accuracy, control loop and protection need a design decision before routing. |
| U153 and C206 | Implement controlled shutdown or prove equivalent behavior | At the upper initial capacitance tolerance, the worst modeled spare to 4.2 ms is only 34.8 µs. |
| C407 | Redesign the store and charging circuit if the 30-minute requirement stands | The issued part misses the first retention test in 1,560 of 2,560 model combinations. Charge-current approval alone cannot close retention. |
| Production test | Keep the new prewrite checks. Correct the UTC check. | The tool accepted an outage attributed to a reset that had already occurred. |

## 1. What I verified

I verified the [parent assignment](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/reviews/B3-E9/f4c8288/PERSISTENT.md) and the 101-file delta. All changed files are under E916 or the reviews. The checksum and [E9.16 verifier](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/VERIFICATION.md) passed, including 97 files plus inventory, seven frozen trees and 298 local links and anchors. The incoming E9.15 four-trace checker passed. I also ran the representative and routine inspection suites. They passed with synthetic evidence, including the representative path's 63 refusals. All physical dispositions remain blocked.

I recounted cut end times and short periods in all 20 retained pulse archives. The case counts match the [decision table](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/power/decision-HOLD.csv). The model indexes 6,397,628 pairs across 142 windows. Its archive retains selected windows and exceptions. I did not regenerate the complete switched simulation, rebuild CAD or measure hardware. The proposed replacement has only an analytical study.

| Modeled case | Independent check | Interpretation |
|---|---|---|
| Issued 14 V write, 821 mA external command | 138 early switch endings in the original replay, 192 with stateful loads | Revised load sequencing changes the count. Both models flag the same issue. The count alone cannot establish corrupted data. |
| Trial, 16 V step | +5.91 mA at 1.25 ns and +7.08 mA at 0.3125 ns | Too little room to assume away remaining uncertainty. |
| Trial, slow startup | 7.40 mV decline in windowed means at about 0.26 V | A project ramp violation well before CPU release. |
| Loaded hot crank, workFine | 513 intervals below 1 µs. Of those, 14 begin after four-node voltage recovery, zero while CORE is asserted. | Startup behavior needs disposition. No evidence of sustained 1.29 MHz or an active logger failing from these intervals. |
| 8 V dip control | Zero short periods in the recovery window and no simulated reset | Keep as a separate control. A 5 V crank interruption remains permissible. |

Count a cut by its termination time, even if the next switching start is outside the write window. In the stateful issued run, 191 cut pairs lie wholly inside the window and the last cut ends just before its boundary. This explains the count of 192. See the [archived cases](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/power/pulses).

## 2. Resolve the replacement before committing the layout

The [replacement proposal](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/power/REPLACEMENT.md) changes DDA-8 to a 30-pin WQFN and changes the control architecture. JLCPCB lists [C2868071](https://jlcpcb.com/partdetail/TexasInstruments-LM76002QRNPRQ1/C2868071). Its availability and assembly for both lots are unconfirmed.

**Light-load voltage is the first discriminator.** The proposal grounds SYNC/MODE. [TI LM76002-Q1](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) sections 6.8 and 7.3.2 identify a typical positive no-load offset in automatic mode. With 39.9 kΩ over 10 kΩ, nominal PWM is 1.006 × 4.99 = 5.01994 V. Applying the example 2% offset gives 5.12034 V, 20.84 mV above 5.0995 V. This is a sensitivity using a typical no-load figure from different test conditions. The real load and offset must be established. The 14 V, 18 µH, 500 kHz ideal continuous-conduction boundary is approximately 179 mA, above the 150 mA idle assumption. This does not predict the actual offset at idle.

Using the study's ±0.1% resistors and ±60 nA bias allowance, the 0.987 V low PWM corner requires nominal upper resistance ≥39.754 kΩ. The illustrative +2% offset at 1.006 V would require ≤39.594 kΩ at the opposite resistor corner. These bounds do not overlap. A divider tweak alone cannot cover both assumptions. Compare forced PWM, automatic mode and a bounded preload with minimum actual loads, startup, prebias, shutdown, reverse current, heat and quiescent draw. Keep the 4.9005–5.0995 V system limits inclusive of distribution, ripple, error and transient response.

**Trace the old ripple rule to its purpose.** The [LM5164](https://www.ti.com/lit/ds/symlink/lm5164.pdf) uses feedback ripple for constant-on-time control. The new converter uses internally compensated peak current-mode control. A 13 mV peak-to-peak feedback floor through a plain 4.99 divider implies about 65 mV peak-to-peak at the rail. The worst static headroom is only 14.15 mV on one side. Keep the requirement open pending a documented applicability decision. Do not inject extra ripple for compliance. For the new converter define gain and phase margin, load-step and release, output noise, startup and mode-transition evidence. Compare the retained network with TI Table 2's 5 V/500 kHz example and account for the actual downstream poles.

**Check the weakest protected-input part.** The [issued netlist](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E913/checks/native.xml) ties U123 pin 5 and U121 input to 5V_VIN. [TPS3701](https://www.ti.com/lit/ds/symlink/tps3701.pdf) specifies 36 V operating and 40 V absolute maximum on VDD. The proposed buck's 60 V ceiling cannot qualify the entire node. The [SMCJ24A](https://www.littelfuse.com/assetdocs/tvs-diodes-smcj-datasheet?assetguid=37388813-0d6d-4329-969b-1aa8b7614ac1) has a 38.9 V clamp specification at its rated test pulse on an upstream node. It does not establish the voltage at U123. Bound the exact disconnect, pulse, ringing, IC terminal and temperature conditions before applying transients. Do not apply the 40/60 V calculation rows directly to the assembled shared input.

## 3. Shutdown and backup

**U153.** [Discharge results](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/power/discharge-HOLD.csv) at 680 and 816 µF each pass 216 modeled cases with minimum margins of 357 and 34.8 µs. All 60 misses occur in the 1,432.08 µF stress group, outside the initial ±20% part range. Do not report the 1.42 ms miss as an ordinary production failure. The [TPS22953](https://www.ti.com/lit/ds/symlink/tps22953.pdf) blocks reverse current after disable. Explicitly verify RUN falling, actual cutoff time, C206 voltage, R165/Q152 stress and reset on a rapid restart. Show the interlock remains effective when its control rail collapses.

**GNSS.** The [backup proposal](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/manufacturing/README.md) changes the footprint and adds a 3.6 V charging supply. [Eaton PHV-5R4V474-R](https://www.eaton.com/content/dam/eaton/products/electronic-components/resources/data-sheet/eaton-phv-supercapacitors-cylindrical-pack-data-sheet.pdf) lists leakage after 100 hours. That does not establish leakage after a 300 s charge in a hot dash. At 0.2961 F, 3.42 V, 189 Ω plus 0.60 Ω ESR and 298 s effective charge, I calculate a capacitor leakage ceiling of 160.12 µA for a constant drain through charge and retention. That leaves about 10.12 µA over the assumed 150 µA, with receiver and board currents accounted separately. Verify hot and aged distributions. Include the 22.1 mA initial charging draw under the 930 mA system ceiling. A JLCPCB lead for the proposed LDO is [TPS70936DBVR C92247](https://jlcpcb.com/partdetail/TexasInstruments-TPS70936DBVR/C92247). Both it and the supercapacitor require actual factory allocation and fit approval.

## 4. Reproducible timestamp defect

The new [gap check](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/operator/gap.py#L61-L66) correctly identifies missing verified coverage. Its present containment test accepts a physically inconsistent interruption as review evidence. In the [synthetic witness](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/checks/synthetic-gap-HOLD.json), the verified times are 21.000 and 30.000 seconds within the same minute. The restored logger is already 8.000 seconds into its boot at 30.000. That implies a boot near 22.000. The CLI accepts 28.700–29.200 as the alleged cause, starting 6.7 seconds after the boot. It returns REVIEW ONLY. This is an operator verification gap, with no demonstrated on-board timestamp failure.

In [gap_test.py](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/tools/gap_test.py), exercise the same valid card with `utc_start=1797206428700000` and `utc_end=1797206429200000`. Require explicit refusal on timing grounds. Check the last prior records and first restored records against boot time, measured reset, F1, drift and acquisition uncertainty. Preserve the distinction between a nine-second gap in verified time coverage and the actual power outage. Bind the result to each A01 reset and repeat with drift, boundary, retry and delayed UTC acquisition fixtures.

The [host recorder test](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/checks/attempts-HOLD.csv) reached durable sync in 1.872 s normally and 3.448 s after one seated sync fault. The latter leaves 256 ms under the five-second target after the inherited reset allocation, before additional overhead. Measure from F1 through actual BLE and durable SD sync on the same unit.

## 5. Ordering decision

Keep U401 PA1616D as the only owner installation, 20 joints per board and 500 per lot. The current split assumes 356 SMT and ten factory manual placements plus the USB shell stakes. Recalculate after the redesign. The [priority ledger](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9/rev2/qualification/E916/manufacturing/priority-HOLD.csv) retains two unconfirmed IDs, R155 and C407, 13 historical shortages for 25 units and 28 unknown stock entries. These overlap. No new live quote or allocation was established. The 1.70 mm header pad alternative affects 27 track segments across 14 pins. Establish signed process and stack limits before rerouting. Update manufacturing files only after the design decision and rerun the affected checks.

## Reproduce the independent checks

From the repository root, run the [historical checker](GR86_E916_Checks_8d9e71d.py) against the frozen E9.16 inputs. Use the E9.16 Python environment. It reads the archived traces, recomputes the divider, discharge and backup sensitivities, and invokes the real gap CLI on synthetic data in temporary storage.

~~~sh
python3 -B rev2/reviews/B3-E9/8d9e71d/GR86_E916_Checks_8d9e71d.py
~~~

On 8d9e71d the independent check intentionally exits 1 when the impossible attribution is accepted. Keep this comparison frozen. Use a separate test against the new CLI for the fix, including the exact rejection reason. The repository baseline checks should still pass. No supplier submissions, ordering, hardware changes or repository writes were made for this review.

## E9.17 assignment

Follow [PERSISTENT.md](PERSISTENT.md) on `design/asc-r2d-e917-power-redesign`. The review above applies to the E9.16 evidence and E9.13 physical baseline.
