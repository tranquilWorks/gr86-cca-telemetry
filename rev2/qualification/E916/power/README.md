# Replace U121 before production • E9.16 • HOLD

**Stop passive tuning.** The issued LM5164 still limits a normal 14 V write. The 18 µH, 21.5 kΩ and two 10 µF trial improves that result but loses monotonic rise and the per-period recovery guard. The [replacement study](REPLACEMENT.md) selects LM76002QRNPRQ1 for engineering evaluation. No BOM, copper, firmware or current limit changed. Neither board is approved for ordering.

[Decision rows](decision-HOLD.csv) · [Case inputs and inherited judge flags](inputs-HOLD.csv) · [All phases](phases-HOLD.csv) · [Signed current audit](balance-HOLD.csv) · [Trace format and execution](../VERIFICATION.md) · [Inherited limits](../../E915/power/README.md)

**Current assessment.** Read the [leakage and isolation recheck](charge/README.md) first for the ten matched challenges. It includes fitted C206 and C162 leakage estimates, discharge and restart measurements. The original seven reproductions and the first 13 stateful runs below remain intact for comparison. The [replacement feedback calculation](REPLACEMENT.md#simultaneous-voltage-and-ripple-test) identifies a simultaneous voltage and ripple constraint even on the proposed part.

## Reproduction before correction

Rebuilt the seven [independent cases](../../../reviews/B3-E9/f4c8288/INDEPENDENT.md) on the pinned issued CAM. At 14 V, 821.142 mA and 1.25 ns, the original 6 µH / 23.7 kΩ case gives 138 early terminations and 566 complete write periods. At 16 V with 18 µH, 21.5 kΩ, 25SVPD10M at C131/C136 and unchanged 16SVT100M at C507, the 0.3125 ns step leaves +5.707 mA to 1.25 A. The 0.625 ns slow rise loses 27.361 mV between the first pulses near 603 and 892 µs. No threshold changes.

The high-bank 10 → 5 → 10 V reproduction uses the legacy lumped bank and its original timing. The second allocation keeps total current equal and scales the 27/0/68/55 mA branches together during the taper. This removes the −6.13 mA sensor artifact. In 24–29 ms count pairs with both starts strictly inside and period strictly below 1 µs. Both starts must follow a milestone. Columns overlap.

| Reference allocation | dt ns | Pairs | Short | After PG5 | After four-node guard |
|---|---:|---:|---:|---:|---:|
| Original | 1.25 | 3,045 | 719 | 39 | 17 |
| Original | 0.625 | 3,046 | 720 | 40 | 18 |
| Nonnegative | 1.25 | 3,046 | 720 | 40 | 18 |
| Nonnegative | 0.625 | 3,047 | 720 | 39 | 17 |

All four match the archived starts, modeled ends and cuts pair by pair. Minimum 775 ns, longest run one. These comparisons establish repeatability only. The reference topology still applies precharge at a predetermined instant. Use it for comparison only.

## Stateful experiment

The [adapter](../tools/physical.py), [state definitions](../tools/states.inc) and [loads](../tools/loads.inc) step from discharged capacitors through actual elapsed solver time. No charge assignment at 5.81 ms, skip to release, or restart voltage reset. The inherited PRECHARGED_UF environment name supplies a capacitance. In the corrected runs the three downstream capacitors remain in the linear network. A common series voltage is solved from the summed response to columns 7–9 to enforce the instantaneous U152 path limits. X and Y are corrected for that drop. P is L121.2, A is C127.1, S is the feedback takeoff, T is distribution. Voltage limits apply at **all four**. Check the full downstream [acceptance contract](../../E912/REVISION.md) independently.

| Circuit | Conditional state law | Unverified dependency |
|---|---|---|
| U121, U123 | Keep line ramp, cutoff, restart, FB, peak / valley latch, eligible demand and minimum off timers. PG5 uses the 5 µs filtered estimate. | Fit bias, threshold, propagation, minimum pulse and hot prebias behavior. Protected local line is imposed. F1 and transient clamps require separate proof. |
| U152, C162 | R162/R163 and 0.44 or 3.432 µF on C168. Paired EN rise/fall 0.65/0.56 or 0.75/0.64 V. SNS on filtered output 3.588/3.164 or 4.466/3.953 V. Falling deglitch 5 µs, SNS retry 2 ms. CT delay 0.5 ms then 16.883 or 31.411 ms/V current allowance through the slew interval. | [TPS22953](https://www.ti.com/lit/ds/symlink/tps22953.pdf) blocks reverse flow **after disable**. Model on-state bidirectionally after ramp and allow 10 µs turnoff response then zero or 11 µA reverse leakage. Check actual startup blanking, VBIAS validity, partial CT, reverse response and filter. The 2 µs SNS filter and ramp approximation do not certify silicon delay. |
| U154, U151, U202 | ISO_PG and valid upstream supply gate RUN, with 4.38/4.50 V reset sensitivities, 5 µs screen and 140/560 ms release. Buck above 3.5 V ramps to 3.36 V in 1 ms. PG3 proxy requires >3.19 V for 50 µs. Shared CORE requires PG5, PG3 and >3.1 V. CPU requires >3.11605 V for 180/420 ms. | Verify actual [MAX811M](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX811-MAX812.pdf), RUN, pullups, U151 PG, feedback and U202 pin thresholds. The integrated local 127.5 and 312 µF are aggregate charge sensitivities. The latter deliberately exceeds the fitted 149.292 µF sum. See separate discharge challenge below. |
| U153, C206 | R169/R170 drive bulk enable. Paired rise/fall 2.583/2.226 and 3.034/2.589 V. CT charges 680 or 1,432.08 µF after 0.5 ms. Retain voltage, R168 1 kΩ bleed and 11 µA leakage. Allow reverse through R158 plus switch, 0.33 Ω, into the 4.8 Ω discharge model. | Test active Q152/R165 conduction, off-state leakage, deglitch and overlap. The switching model opens U153 at the falling threshold. The [tail test](discharge-HOLD.csv) varies additional delay independently. |
| Oil, GNSS and auxiliaries | U1401 excitation on CORE with 44 µF and 1 ms rise, 5 ms decay. U501 after 4.294 V. Idle 1 mA and off 5 µA oil. U403 enable follows X with 1.2/0.4 V proxy and local input >2 V. GPS rises to 55 mA in 100 µs, decays in 10 µs to 5 µA. Auxiliary demand 26 mA or 1 mA before CORE in late sensitivity. | Reconcile the actual startup currents, UVLO and 15 ft harness. Capture PA1616D main and backup currents independently. No unsupported negative demand or credit for stored energy in a consumer. |
| Logger and load | 68 mA digital idle envelope includes static draw, separate divider/leakage floor, ramp charging at assumed 80% conversion, 400 kHz activity. Gate activity on CPU, CORE, oil settled and bulk settled. Apply the service or stress command at the prescribed edge. | The activity is an electrical demand, never an SD event. Verify real PWM, CPU, card, RF and display overlap. CORE loss does not guarantee immediate firmware shutdown. Compare fast shedding and retained digital operation. |

All stateful demand minima are nonnegative. The worst four-node startup maximum on these cases is below 5.0995 V. [Audit](balance-HOLD.csv) verifies the switching network residual, U152 constraints and C206 charge balance separately. The C206 residual stays below 1 nA. In this first model the branch reaches 3.370 mA at the scripted write, with calculated recharge below 1 nA and no readiness misses. Require ≤5 mA total and ≤0.5 mA charging **including errors**, no renewed charging during traffic and repeated checking after each release. These are reduced supply models with separate energy sources for the downstream regulators. They do not close a transistor-level power balance or prove reset timing.

## Electrical decision

The experiment uses nominal 14 V ordinary operation and 16 V low-bank long-command stresses. External write of 821.142 mA plus 8 mA shunt/leakage and 10 mA uncertainty gives 839.142 mA inclusive. The 912 mA stress uses **all** 930 mA inclusive. Keep duty, average load and IL peak distinct. Any extra charge current must fit the same total. Read actual phase values in the CSV. The issued control uses the inherited 145.455 µF combined reservoir scaling. It cannot bound the fitted pair by itself.

| Stateful case | dt ns | Startup reserve mA | Step mA | Write mA | Early write ends | Finding |
|---|---:|---:|---:|---:|---:|---|
| issued, 14 V | 1.25 | −270.066 | −169.226 | −169.267 | 192 | 204 startup cuts. Recurrent limiting at service demand. |
| line14, trial | 2.5 | +584.354 | +241.788 | +245.034 | 0 | 1.259 mV mean reversal still fails. |
| step, trial | 1.25 | +401.328 | +5.908 | +43.167 | 0 | Little tolerance to unmodeled error. |
| stepFine | 0.3125 | +401.597 | +7.077 | +43.590 | 0 | Smaller time step changes the phase of the limiting pulse. |
| slowFine | 0.625 | +485.735 | +38.860 | +74.968 | 0 | 7.400 mV mean reversal and 8.600 mV raw. |

At 16 V the step stress uses 11.52 µH, 13.2 µF pair, 24 µF combined polymer, ×1.15 timer and 21.6978 kΩ, 50 ns blanking and delay. At release +51.024 mA and 4.9492–5.0031 V at 1.25 ns. Step +5.908 mA is before residual uncertainty. A 10 mA positive IL prediction error alone would make it −4.092 mA. This is a separate sensitivity on the peak estimate. Do not count the same uncertainty twice. At 0.625 ns slow start uses 12.96 µH, 16 µF polymer, 100 ns delays and 4.75 ms startup. Between the first two pulses at 603.198 and 929.971 µs, complete 25 µs S means drop from 0.267311 to 0.259911 V. PG5 rises at 4.950 ms, four-node guard at 5.211 ms, RUN at 205.322 ms, CORE at 206.321 ms and CPU release at 386.249 ms. The monotonicity violation precedes consumer boot.

Keep [E9.15 sensitivities](../../E915/power/README.md#limits-parts-and-independent-checks) including 18 µH ±20% with up to another 20% loss, 11.52–21.6 µH, 22 mΩ ±10% at 20 °C, temperature and winding qualification. Preserve effective C127+C128 at 13.2, 16.5, 39.6, 97.02 and 102.96 µF including the separate bias, tolerance, temperature and life challenges. Preserve individual polymer ±20%, mismatch and ESR range. Neither the new focused cases nor the earlier 50–150 ns timing sensitivities guarantee the full joint distribution. Require vendor bounds and aged, hot and cold measurements. Keep prior causal-load and separate-leg challenges. No passive or BOM acceptance from the lumped model.

## Crank and clock rule

Reference time zero in this table is the scripted load origin after 520 ms of uninterrupted simulation or 1,250 ms for late5. Cold times remain absolute. Take the line down from 10 V at 10 ms over 1 ms, hold to 24 ms, return over 1 ms. The 5 V interval permits interruption. A return to service must still meet all project gates. At 8 V this is a dip test only. Hot short-command cases use 21.3022 kΩ, ×0.85 timer, 12.96 µH, 102.96 µF ceramics and 24 µF polymer.

| 24–29 ms | dt ns | All | <1 µs | Before or at PG5 / after | Before or at guard / after | While CORE high | Shortest ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| idle5 | 1.25 | 2,533 | 405 | 368 / 37 | 392 / 13 | 0 | 776.25 |
| idleFine | 0.625 | 2,533 | 406 | 369 / 37 | 393 / 13 | 0 | 775.625 |
| work5 | 1.25 | 2,577 | 442 | 405 / 37 | 429 / 13 | 0 | 775 |
| ride5 | 1.25 | 2,661 | 512 | 475 / 37 | 499 / 13 | 0 | 775 |
| workFine | 0.625 | 2,663 | 513 | 476 / 37 | 499 / 14 | 0 | 775 |
| late5 | 2.5 | 1,533 | 0 | 0 / 0 | 0 / 0 | 0 | 1,417.5 |
| work8 | 2.5 | 3,972 | 0 | 0 / 0 | 0 / 0 | 0 | 1,240 |

Idle runs release the earlier 912 mA stress to 150 mA. Loaded runs reapply the service command at 9 ms. Work5 removes digital activity over 50 µs following lost readiness. Ride5 and workFine retain digital activity through lost CORE until actual rail disable or CPU reset. Late5 bundles the longer delays, lower initial auxiliary draw and larger charge stresses. Its isolation sequence differs. A favorable timing combination cannot clear the other legal starts.

**workFine** has 518 early ends, 299.280 µs blocked, −34.114 mA peak reserve and 3.555694 V trough in interruption. PG5 returns at 26.683 ms and guard at 26.731 ms. The last short pair ends 29.213 µs after guard. CORE returns at 167.337 ms and CPU at 347.265 ms. Final loaded P/A/S/T 4.94983–4.95255 V. Late CPU release 1,025.660 ms. The 8 V control holds 4.93280–4.95524 V during the dip with no reset. Retain the downstream flags in the 5 V rows. The steady-window meter is insufficient for interruption qualification.

Across stateful trials, the minimum write FB ripple is 22.246 mV, +9.246 to 13 mV. Regulated quartet gate 4.9005–5.0995 V, upper limit also during rise. Require monotonic startup, full downstream checks, no recurrent limiting, ≤1 MHz and **every** interval ≥1,001 ns + 2 dt. At 1.25 ns the 775 ns witness misses by 228.5 ns. At 0.625 ns it misses by 227.25 ns. Minimum observed stateful off-time spare is 0.000029 ns, effectively zero at this resolution. No production margin inferred. Short pairs alternate with longer ones. The maximum run is one. A 775 ns pair alone does not establish sustained 1.29 MHz operation.

[TI LM5164 Rev D](https://www.ti.com/lit/ds/symlink/lm5164.pdf#page=12) ``6.3.4–6 describe nominal 3 ms soft start, inverse-VIN on-time and peak termination with valley holdoff. 21.3022 / (10 × 2.5) × 0.85 gives 724.275 ns. Shortest commanded time must exceed 50 ns. Apply 50 ns minimum off, 250 ns for on below 300 ns. Test 1.25/0.95 A floors, distinguishing 1.50/1.20 A typical. Obtain written interpretation of the 1 MHz statement during alternating minimum-off intervals, detection latency, blanking, prebias and restart. The controller abstraction and project rule do not establish a silicon defect. No waiver taken.

## Isolation and discharge

The [signed paths](balance-HOLD.csv) show modeled reverse through enabled U152 to −0.153 A and through U153 to −0.539 A. The effective discharge path reaches 4.318 mJ in late5, which includes an oversized local capacitor sensitivity. Do not substitute that integral for a measured Q152 or R165 pulse rating. R169/R170 sense +3V3. While +3V3 falls, the switch can remain enabled long enough for C206 to replenish it. RCB begins only after disable. Do not assume immediate isolation when RUN drops.

[Independent two-node decay](../tools/tail.py) uses the actual [27 capacitors](../../E912/checks/power/U151-capacitors.csv) totaling 95.7 µF nominal, 149.292 µF high, tested at 40/95.7/150 µF. Begin both nodes at 3.46 V after a conditional 78.1 µs overlap and freewheel allowance. Integrate the coupled RC analytically until U153.EN crosses the [divider limits](../../E912/checks/power/switch.csv) plus 0/15/50 µs. Then isolate C206 and continue local exponential decay. R158 plus switch 0.30–0.40 Ω, R165 4.418–4.982 Ω, other series loss 0–0.75 Ω. Includes the constant-on reverse-feed hazard above the falling threshold. Ignore consumer drain and R168 in this upper-time sensitivity. Assume Q152 conducts, no new drive, no post-disable injection. Check stored and dissipated energy independently. This omits possible earlier VBIAS dropout, later drive and switch dynamics. Require real scope evidence.

[Results](discharge-HOLD.csv) have 60 misses among 216 rows at 1,432.08 µF, an inherited extreme. Worst time 5.620 ms, **−1.420 ms** to 4.2 ms. At 680/816 µF minima +0.357/+0.035 ms. Worst R165 integral 5.331 mJ across the table. Neither average power nor generic copper proves pulse capability. Keep the [failed-isolation and freewheel challenges](../../E912/checks/power/CRM-screen.json).

**Design action.** Qualify shutdown of U153 from RUN in addition to the existing divider. Use a fail-low, power-off-safe open drain that holds EN below 0.30 V at ≥1.2 mA sink when RUN is absent, releases high impedance with <1 µA leakage, and cannot power an unpowered rail. Verify all supply orders, GPIO isolation, CT restart, added load on U154 and no artificial glitch. Guarantee actual reverse cutoff within 50 µs including delays. Even holding +3V3 at 3.46 V for that entire additional interval, the conditional isolated screen gives ≤2.231 ms to 0.30 V. Retain existing freewheel criteria, no rebound, no replenishment and ≥140 ms repetition spacing. Prove on the bench or redesign the isolation path. This proposal is outside the issued board.

## Input and heat

[Duty calculation](duty-HOLD.csv) takes independent maxima across 24 local 10–16 V intervals per load in the [inherited inlet model](../../E915/power/supply-HOLD.csv). With 839.142 and 930 mA inclusive, the two-level hot RMS equality occurs at stress fraction (0.600² − Iservice²)/(Istress² − Iservice²). Issued 0.556106/0.620544 A gives 66.93%. Trial 0.550406/0.612530 A gives 78.97%. Continuous stress misses hot F101 by 20.544/12.530 mA. At 60 °C ambient the trial has +20.277/+12.888 K to 125 °C at 43.4 K/W but −19.051 K at 70 K/W under stress. The [prior turn-on screen](../../E912/checks/protection/pickup.json) reaches 798.899 mA, only +1.101 mA to peak. These are idealized limits. No RMS allowance for omitted inrush, switching ripple, neighboring sources, production spread or rapid resets can be claimed.

Keep 12–16 V **at F1**, hot loop ≤0.100 Ω, local steady VIN 10–16 V, F101 ≤0.800 A peak/0.600 A hot RMS, F1101 ≤0.900/0.750 A, F1 ≤1.80 A and both fuse curves. Measure simultaneous currents including D101, BOX and fault retries over the worst installed duty. Integrate squared samples over all applicable hot windows and include instrument errors, fuse I²t and temperature derating. Require junction upper bound ≤125 °C and effective path ≤43.4 K/W in the enclosure. Installed duty, harness, efficiencies and temperature remain unknown. No continuous 8 V rating.

## Automatic recovery

The [compiled E9 recorder probes](../checks/attempts-HOLD.csv) keep the worker's actual retry logic and use synthetic media, scheduling and time. Zero means event absent. A prior file forces collision handling and must survive. The stock test covers wraparound. An added probe starts the worker at 200 ms to put every attempt on one boot timeline. Original short card-presence windows that end before sync remain **no sync** even after successful remount and write. Four additional `-stays` fixtures leave the card seated to 4,300 ms instead of 1,750 ms after worker start. No production timeout or deadline changed.

| Case | First durable telemetry sync from simulated boot | Spare after 1,296.036 ms inherited reset allocation |
|---|---:|---:|
| Normal | 1,872 ms | +1,831.964 ms |
| Mount retry, stays | 2,087 ms | +1,616.964 ms |
| Removal during discharge then stable | 2,084 ms | +1,619.964 ms |
| Seated data fault then retry | 2,460 ms | +1,243.964 ms |
| Seated sync fault then retry | 3,448 ms | **+255.964 ms** |
| Failed retries, persistent faults, failed header or sync without successful retry, early removal | Missing | Block |

The [reset budget](../../E912/checks/power/restart.csv) includes a **test allocation** of 150 ms from qualifying F1 to in-range 5 V. It does not guarantee a bound on boot ROM, application or media timing. Keep original [A01](../bench/first-article/ATP.md), [capture rules](../bench/first-article/CAPTURES.md) and [timestamp procedure](../operator/SEQUENCE.md#timestamped-recovery). Use the original F1 crossing with ignition for every start. Require max(first durable telemetry sync, automatic BLE) − good + 2 × edge error ≤5,000,000 µs. No credit for a mount, file creation, buffered write, advertising request or new time origin on retry.

The [synthetic gap](../checks/synthetic-gap-HOLD.json) spans UTC 1797206421000000 to 1797206430000000 µs, 9.000000 ±0.000700 s of missing coverage. The [new CLI](../operator/gap.py) independently reopens both recording families. A damaged segment, disputed ordering or an unverified endpoint cannot close the gap. Offline evidence does not establish physical automatic recovery.

For each separately authorized article, synchronize F1 and ignition, D101 and fuses, VIN, SW, IL, FB, P/A/S/T, TP124/153, ISO EN/SNS/PG, RUN, U151, U153, R158, C206, R165, U202, excitation, antenna and BOX. Capture cold, loaded, intermittent power, crank hold and return, idle, brownout and hot retry. Require ≤1 reset per dip, no persistent chatter, discharge and settled bank before release, both logger and display automatic recovery. Preserve raw SD bus, detect, socket power and attempts, write and fsync, independent card decode, UART boot IDs and challenges, radio sniffer evidence, UTC PPS/RMC, display and software gaps. Demonstrate physical time, CAN and pressure readiness under the [full limits](../../E912/REVISION.md) before acceptance.
