# GR86 telemetry Rev 2 • E9.18 independent engineering review

**Disposition — continue engineering. Hold both 25-board orders.** The next work is still possible on the desk. Keep the simpler power architecture for the next experiment. Correct the recorder’s response to invalid power, demonstrate margin with realistic simultaneous loads, fix the inspection criteria and resolve fabrication limits before final routing.

Reviewed [46335289198b70774fc418dd278a1ee20d9ddbed](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/46335289198b70774fc418dd278a1ee20d9ddbed) on `design/asc-r2d-e918-power-closure`, a direct child of `047d1e2`. All relative engineering paths below start at [rev2/qualification/E918](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/46335289198b70774fc418dd278a1ee20d9ddbed/rev2/qualification/E918). Board SHA-256 is `3b471e125da322533aa67cd65d43598c4593fc36c95a2a2042048dbfd5eca7b1`. The [submitted decision](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/46335289198b70774fc418dd278a1ee20d9ddbed/rev2/reviews/B3-E9/54cac7d/RESULTS.md) also holds both orders.

## What improved

- The circuit removes all 16 components of the C206 branch. Its old tracking criterion conflicted with the resistive load. C162, controlled discharge and the separate GNSS store remain. The new build has 11 fewer factory placements per board than E9.17.
- The revised feedback network and delayed U405 enable improve the modeled 5 V behavior. The replayed 14 V recorder case qualifies 500 switching starts during a 1 ms write with zero current cuts. That establishes electrical eligibility for the stimulus. Successful filesystem writes still require measurement.
- The Q121 follower improves positive EN overshoot. The separate SD bleed and revised CT connection are present in the netlist. C407 now uses two circular holes. Its modeled insertion reserve is about 68 µm at 0.5° and becomes negative at 2°. Factory support and insertion control remain necessary.
- E9.18 correctly rejects the old signed A → B → A receipt reuse. A separate exception still permits an invalid display record.

## 1. Enforce power qualification in the recorder

The timing oracle in `auxiliary/sequencing.py::transactions` cancels eligibility on PG loss and requires another 20 ms of validity. The E9 recorder bound by `buck/recorder.py` does not implement that veto. I compiled the same worker with the existing storage host fixture. I changed the simulated GPIO48 input and event logging only. The card remained seated and the CPU kept running. Times are relative to worker start, independent of any vehicle input delay.

| Power-good held low | Observed host operation |
|---|---|
| No dropout | Mount, write and header sync at 664 ms |
| 630–700 ms | SD enable at 639 ms, mount, write and sync at 664 ms, data at 679 ms |
| 640–655 ms | Write at 664 ms, only 9 ms after return |
| 800–940 ms during retry | Re-enable at 854 ms, mount, write and sync at 879 ms |
| 1,600–1,800 ms | Sync at 1,672 ms |

The worker made zero GPIO48 reads in these tests. Other firmware modules do read the pin. The tested source is [the frozen E9 logger](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/46335289198b70774fc418dd278a1ee20d9ddbed/rev2/qualification/E9/firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp). The repository-root recorder has a different digest. Bind the next proof to the actual firmware intended for flashing. These are host calls, with no evidence of physical card damage or successful persistence.

**Closure.** Latch loss of power-good, invalidate pending qualifications and inhibit new media operations. Define safe handling of an in-flight transaction, including failure to complete. Never credit an interrupted sync. Establish a fresh 20 ms rail dwell, independent card discharge and startup intervals, and the correct contact state before retry. Power-good can be early and cannot independently prove the tight analog limits. Establish a measured time budget from loss detection through the last possible command. If there is insufficient notice, resolve that in hardware. Test the actual firmware, boot and retry paths. Keep the permitted crank dropout, show an explicit time gap, and demonstrate durable logging and BLE within five seconds of the applicable F1 recovery event.

## 2. Cross SD startup with the upper reference corner

The 92-row recorder table reproduces, including 24 fitted cases. Its base names omit `upperLowC16` from `buck/stimuli.csv`. I applied the one-attempt immediate-card overlay (`study=1X`, `sd_edge=1960`) to all 32 `service_study` rows. All 32 writes were eligible, but one startup, `upperLowC16`, crossed the peak winding limit. The companion reproducer focuses on that case and its controls. I exercised the unmodified recorder harness with 2.50 nF ±2%, the fast 1,960 µs charge ramp, 34.476 µF card bank and immediate 180 mA draw. A paired sensitivity reduces concurrent digital demand from 470 to 440 mA for the first 20 ms. It changes no fitted part.

| Input | Time step ceiling | Winding peak | Transfer peak |
|---|---:|---:|---:|
| Submitted hot16 control | 100 ns | 1.248473 A | 925.066 mA |
| upperLowC16, 98 mΩ | 100 ns | 1.254512 A | 920.738 mA |
| upperLowC16, 57 mΩ | 100 ns | 1.254510 A | 920.635 mA |
| upperLowC16, 98 mΩ | 10 ns | **1.254324 A** | 920.702 mA |
| Same, 30 mA staged | 10 ns | **1.225707 A** | 892.184 mA |

The stock write eligibility flag covers a different interval than the startup peak. The fine case exceeds the project's 1.25 A winding criterion by 4.32 mA. The 930 mA transfer criterion still passes and the simulation records zero current-limit cuts. This is a local 16 V simulation with a deliberately pessimistic card load. Determine the attainable local voltage after the input network.

**Closure.** First test a bounded quiet interval by delaying radio or auxiliary demand during every SD start. Instrument the load to prove the reduction. If that cannot be enforced, co-design the CT value and access delay. Increasing CT alone consumes the 620 µs slow-case reserve. The [TPS22917 timing table](https://www.ti.com/lit/ds/symlink/tps22917.pdf) gives typical values. Verify ramp, settling, current, retry and recovery together. Sweep all service cases with one, two and three attempts, with and without immediate draw. Account explicitly for the 10 mA uncertainty in each relevant current screen.

## 3. Determine the installed 3.3 V operating envelope

I reran the 108 one-millisecond simultaneous-load cases with C170 fitted, including its tolerance endpoints. The test reuses the project's controller, paths, 5 mV guard, phases, edge rates, temperatures and two reference signs. Only the effective capacitor values and the additional opposing R155/R156 drift term change. The third capacitance is the effective switched card bank, including board passives. The columns show the worst signed margins across each set.

| Local / distributed / card in µF | Added drift per main leg | Failed cases | Low margin | High margin |
|---|---:|---:|---:|---:|
| 40 / 38 / 12 | 500 ppm | 0/108 | +0.952 mV | +1.004 mV |
| 40 / 38 / 12 | 1,000 ppm | **108/108** | −1.361 mV | −1.389 mV |
| 40 / 38 / 8 | 500 ppm | 0/108 | +0.180 mV | +0.231 mV |
| 40 / 38 / 22.1 | 1,000 ppm | 0/108 | +0.684 mV | +0.682 mV |
| 44 / 42 / 12 | 1,000 ppm | 44/108 | −0.631 mV | −0.589 mV |
| 48 / 46 / 12 | 1,000 ppm | 0/108 | +0.030 mV | +0.102 mV |

These conditional design screens cannot predict board yield. E9.18 already shows a smaller drift study at W0514 and W0694 in `auxiliary/switched-HOLD.csv`. The approximately 0.64 mV figure describes the deficit in one row. Margin in that row moves from +1.673 to −0.638 mV, a loss of about 2.31 mV. The wider sweep makes that distinction important.

**Closure.** Establish one defensible installed divider budget for initial error, temperature, solder heat, aging, humidity and tracking. Confirm the selected tolerance and grade with current supplier data. Prove minimum effective capacitance under DC bias, temperature and aging, and separately bound maximum integrated startup charge. Test card-off, partial charge and card-on conditions. Do not rely on the card to stabilize a rail before it is powered. If the envelope cannot be supported, change the load sequencing, compensation, accuracy or converter. Adding a fourth local 22 µF part already fails the startup calculation. Preserve the low-capacitance and high-ESR failures. The 25/25 µF case still misses seven of twelve full load steps with 4.00 dB gain margin. The 5 V stressed loop reaches 4.58 dB. Require at least 45° phase and 6 dB gain margins in the supported range and correlate with hardware.

## 4. Bound negative EN excursions

In `buck/protection.py::ramp`, start with the 16 V, 50 µs forced-collapse stress. At 2.0 V threshold and model KP 0.04 the project's maximum capacitance set gives −0.207 V. Its doubled MOS capacitance set gives −0.33647 V at 25 ns and −0.33652 V at 12.5 ns. [TI's LM76002-Q1 limits](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) put EN at −0.3 V to VIN + 0.3 V absolute, and 0 V to VIN recommended. The doubled model is a sensitivity. The [BSS123Q data sheet](https://www.diodes.com/datasheet/download/BSS123Q.pdf) specifies capacitances at 25 V. Verify them across the falling waveform.

**Closure.** Establish the actual input slew range and voltage-dependent parasitics. Record both EN minimum to AGND and maximum relative to local VIN, including uncertainty. Verify reverse conduction, retained supervisor bias, threshold chatter and fast retries. If a supported condition fails, revise the drive or clamp and repeat both polarity checks. Keep input fault, fuse, magnetic and thermal measurements open.

## 5. Correct two acceptance errors

| Check | Reproduced false pass | Required behavior |
|---|---|---|
| A03 GNSS retention | In two separate synthetic 1,800 s outages the real staged inspector accepted a 2.14 V guarded backup minimum with U405 powered throughout, or C407 limited to 0.01 V throughout. | Measure the charger input upper bound, enable state, store voltage and signed R413 current with uncertainty. Prove continuous loss of charge after the defined transition. Reconcile C407 with the backup pin through R412. Reject both traces along with missing coverage and renewed charging. |
| I05 blank-unit exception | A short all-FF logger dump was accompanied by an unexpected two-byte nonblank display dump. The hold preserved both. An erroneous but valid independent reacquisition approval still permitted both simulated claims and packaging. | Restrict this exception to the documented untouched logger-only failure. Reject extra target data, prior claims, nonblank bytes and unexpected records before reacquisition and again at pack. Retain the legitimate A → B → C control and the historical reuse rejection. |

A03 checks are in `operator/rails.py::reserve` and the staged `inspect_run.retention`. The modeled GNSS reserve remains 52.55 mV with just 8.38 µA extra leakage after 300 s on and 1,800 s off. Physical retention, hot leakage and reacquisition are open. I05 is governed by `operator/SEQUENCE.md` and `operator/custody.py`. All evidence used here was synthetic.

## 6. Resolve geometry and factory feasibility before routing

I opened the native files in KiCad CLI 10.0.8, exported a fresh netlist and 21-sheet PDF, and visually checked sheets 04, 05, 09 and 13. The pin sets on all 276 nets match the submitted XML. No ERC findings or exclusions, schematic parity errors, or other configured DRC violations appeared. The 84 open connections match the 34-net hold list exactly. They include ten on 5V_VIN, seven on 5V_SW and six on +3V3. The previous 96 fell partly because of deleted circuitry. Routed power behavior and return continuity are still unknown.

I repeated the header study on disposable copies using the project design rules. All 42 header lands changed together and the 1.02 mm drill stayed fixed. Each run refilled zones and reported all track errors.

| Land OD | Clearance pairs | Distinct tracks | Pins | Logic / protected / raw | Mask bridge flags |
|---|---:|---:|---:|---:|---:|
| 1.55 mm as drawn | 0 | 0 | 0 | 0 / 0 / 0 | 0 |
| 1.64 mm trial | 32 | 29 | 18 | 20 / 9 / 3 | 0 |
| 1.70 mm trial | 48 | 40 | 20 | 31 / 10 / 7 | 7 |

`design/geometry.py` uses a fixed 0.150 mm trial threshold. At 1.70 mm that reproduces the 27 tracks at 14 pins for logic but misses the 0.250 and 0.600 mm rules. Seven expected footprint library mismatches from temporary pad edits are separate. Use the native rules and recheck mask after any pad change. Require approved finished bore, registration, annular ring, terminal insertion and gauge limits. If 1.55 mm cannot be built reliably, plan the actual reroutes before committing the pad change.

**Supplier package.** Prepare a new unsent feasibility request. The linked E9.15 RFQ explicitly references an E9.14 package and a 6 µH BOM. Replace the identities and counts, including 18 µH L121, W-grade R155, PHV-5R4V474-R, 797 round plated holes including 749 vias, four plated slots and 21 NPTH for the current study. Recount after routing. Resolve 46 fill-and-cap and 33 tent-or-cap requests by face. Confirm pressed six-layer stack, copper, etch, mask and controlled impedance tolerances, both USB orientations, C407 insertion and post-SMT solder, J1201 stakes, U401 dry lands and all five DNP locations. Require zero opens and fresh power, return, signal-integrity, drill, mask, stencil and mechanical checks for the routed revision.

**Orderability.** The plan assigns 355 SMT and ten through-hole placements to the factory per board, including 52 factory through-hole joints when the USB shell stakes are counted. U401 PA1616D is the sole owner-installed component, with 20 joints. This division still needs factory acceptance. Of 163 factory MPNs, 39 lack comparable historical stock and 11 others were short for one lot. Together these cover 66 placements per board. Two additional lines fall short for the combined historical floor. L121 Würth 7443551181 and D122 Nexperia BZT52H-C24-QX lack mapped codes and are already included in the 39. Use the [Würth identity](https://www.we-online.com/en/components/icref/onsemi/NCP4060A-NCP4060AGEVB-Buck) and [Nexperia listing](https://www.digikey.com/en/products/detail/nexperia-usa-inc/BZT52H-C24-QX/17296076) only to identify parts for intake. Confirm exact JLC inventory or accepted Global Sourcing, losses, pack sizes, date codes, month-six allocation and landed cost for both dates. Historical balances do not establish current shortages or availability.

## Independent verification record

- Verified direct ancestry, all 596 inventory entries, the repository fast verifier, `auxiliary/report.py --spice`, and the complete 12-command `inspection/verify.py` transcript. All passed, including preserved adverse cases and 16 blocked physical dispositions.
- Rebuilt 14 buck tables from the design, loop, protection and recorder jobs. Twelve matched byte for byte, including the 92 recorder rows. The local shared ngspice 44.2 run differs from the submitted ngspice 39 slew and trace tables. Largest observed absolute numerical field differences were 6.12 µV on INA maximum and about 0.01 µV on EN minus VIN in the trace. Keep the original numerical gate.
- This was an independent targeted replay. The complete pinned dual-KiCad and ngspice 39 `--full` build, physical tests, live allocations and factory approvals remain outside this review. No supplier submissions, purchase, board release, or repository edits were made.

## Reproduce the independent cases

Use a trusted checkout at `46335289198b70774fc418dd278a1ee20d9ddbed`. Run the companion file from the repository root with external temporary storage. Set `NGSPICE` to the path of your batch executable if it is outside PATH. The script uses Python 3.11+, GNU C++17, OpenSSL, KiCad CLI, ngspice and the existing host fixture dependencies. Any named group can also run separately.

~~~bash
python3 -B /path/to/GR86_E918_Checks_4633528.py rails sd pg cad en inspect
~~~

Exit zero reproduces the historical findings, including failures. Keep this file as a baseline. The repaired candidate needs new assertions that require the safe outcomes on its own sources and artifacts.
