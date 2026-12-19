# GR86 Rev 2 · Independent E9.15 review

**19 December 2026 | [f4c8288](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/f4c828838075b42906d8e52d44cc10bdcd8d67c4) | HOLD both 25-board lots**

The new operator sequence is usable for review. The issued regulator still encounters current limiting in a modeled normal write. Accepting a crank dropout does not resolve that result. Keep the current order archive out of production. The next decision is whether the 18 µH alternative can start and recover with adequate margin or U121 needs a different converter.

## What changed and what I checked

The remote branch `design/asc-r2d-e915-closure` advanced from `2ca0b0f` to `f4c8288`. The [review package](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/README.md) adds evidence and inspection changes. The E9.13 physical tree remains `c86669ae021b219a9b6e173f3a81fd9aea3e728e`. None of the trial component values are in the factory package.

- I checked the E9.15 checksums, reran the [offline verifier](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/VERIFICATION.md), and ran both `tools/bench.py sequence` and `tools/bench.py routine-check`. They passed. The verifier checked 73 files plus inventory and the held package, which remains blocked.
- The repository records 259 simulations and 1,606 windows. I checked that evidence and ran seven focused solver cases separately. I used the existing regulator model, an independent KiCad native geometry extraction and extra pulse logging. The [companion ZIP](switching-HOLD.zip) includes the traces, inputs, reconstruction instructions and hashes. These are model results. No new fabrication, physical measurement, full CAD qualification, or live supplier allocation was performed.

## 1. Regulator decision

| Configuration | Evidence | Decision |
|---|---|---|
| Issued 6 µH, 23.7 kΩ | At 14 V and 821 mA external command, I reproduced 138 early turnoffs and 566 complete write periods. Write peak was 1.421 A at the modeled 1.25 A limit. | Hold. This happens during normal service in the minimum-threshold model. It does not establish lost records or resets in a real unit. |
| 18 µH, 21.5 kΩ, two 100 µF | The earlier favorable calculation used 145.45 µF combined effective capacitance. At 200 µF the [same family of tests](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/power/README.md) shows −5.17 mA on the low-bank step and 346 early ends in a separate high-bank startup. | A timing resistor and winding substitution alone is insufficient. |
| 18 µH, 21.5 kΩ, two 47 µF | Worst screened startup reserve −92.00 mA and step reserve +0.67 mA. | Drop this variant from the next focused pass. |
| 18 µH, 21.5 kΩ, two 10 µF | The 85-case group had no early cuts in normal operation. Interruption behavior is separate. I reproduced +5.707 mA step reserve at 0.3125 ns. The recorded worst write reserve is +40.61 mA. | Best trial. The step margin is only ~0.46% of 1.25 A. Quantify residual model and production uncertainty before relying on it. |

The [TI LM5164 data sheet](https://www.ti.com/lit/ds/symlink/lm5164.pdf) gives 1.25 A minimum and 1.50 A typical peak limits. Sections 6.3.4–6 describe soft start, on-time and current limiting. TI also describes minimum off-times during rapid startup and load steps. The project's per-cycle timing rule is conservative. Ask TI how the 1 MHz limit applies to alternating periods during current-limit recovery before claiming a silicon violation or granting any exception.

### New finding from the [edge traces](switching-summary-HOLD.csv)

I repeated `high-short-crank` at the same lumped topology and two integration steps. The source ramps from 10 to 5 V, then returns to 10 V beginning at 24 ms. The model uses the 150 mA idle load through the interruption. I counted every adjacent switching interval wholly within 24–29 ms. These counts use **strictly below 1 µs**, a subset of the project's timing failures. Both edges must follow the stated milestone. The last two count columns overlap.

| Load allocation | Step, ns | Total intervals | Below 1 µs | After U121 PG estimate | After all four nodes regained range | Longest consecutive run |
|---|---:|---:|---:|---:|---:|---:|
| Original | 1.25 | 3,045 | 719 | 39 | 17 | 1 |
| Original | 0.625 | 3,046 | 720 | 40 | 18 | 1 |
| Nonnegative | 1.25 | 3,046 | 720 | 40 | 18 | 1 |
| Nonnegative | 0.625 | 3,047 | 720 | 39 | 17 | 1 |

The shortest period was 775 ns in every run. In the original 1.25 ns case it was about 724.9 ns commanded on and 50.1 ns off, at 3.776 V output with PG low. **Short intervals continue for about 36–38 µs after the nodes regain range.** They alternate with longer intervals. Calling this sustained 1.29 MHz operation would overstate the evidence. Dismissing every short interval as occurring before power-good would also be wrong. U121 PG is an estimate. It does not establish the state of the shared power-good net or the MCU.

The [load split](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E913/tools/split_pair.py#L97) assigns a share of the load change to the oil sensor with zero baseline. Under the [crank stimulus](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/tools/timing.py#L218), demand falls below baseline. The branch reaches **−6.13 mA** in the original model. I removed this unsupported backfeed by distributing the same total across the three idle branches in proportion to 27/68/55 mA, with zero sensor current. The short periods persisted. This sensitivity isolates one assumption. Actual electronic loads, switch states and discharge paths still require validation.

### Startup and the crank requirement

The 27.36 mV drop is early. On the slow-start case the first pulse begins at 603.20 µs and the second at 892.17 µs. The inductor current drops to zero between them while the load continues discharging the reservoir. The 25 µs mean at S falls from 0.2623 to 0.2350 V. Estimated PG rises around 4.95 ms. The project monotonicity check fails. There is no demonstrated post-boot brownout from this event.

Keep the accepted requirement of automatic restart and a timestamped gap after crank. The independent replay regains the four-node voltage band near 27.07 ms in this stimulus. The logger still has to reinitialize, regain trustworthy time and resume durable writes. Inspect the delayed reset signals, SD and BLE at the system level. A recovered 5 V rail cannot prove resumed recording.

## 2. Operator and supplier findings

- **Provisioning.** [I04 and I05](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/operator/SEQUENCE.md) now put blank electrical inspection before programming, then both readbacks and station checks before a fresh loaded run. The representative dry test refused all 37 invalid cases. [The journal](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/operator/sequence.py#L86) stores only the final power removal. Add a logger-off timestamp between logger release and display read. Enforce a per-target all-FF check before writing, retaining the original dump. Validate an as-received Waveshare 28141. Quarantine a nonblank unit under the current procedure.
- **Factory fit.** The [proposed process](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/manufacturing/README.md) leaves only 0.010 mm diametric and 0.001 mm annular margin under its assumptions. A 0.980–1.000 mm finished hole needs written capability. [JLCPCB’s published through-hole range](https://jlcpcb.com/capabilities/pcb-capabilities) is wider. Keep the mating edges routed. Growing the pads to 1.70 mm projects 37 of 42 clearance conflicts before refill. Separate the 31 zone cases from six traces at F1 and J701–J704. Require an accepted stack, USB 81–99 Ω including uncertainty, coupons and mask disposition. A passing tight-tolerance calculation is conditional.
- **GNSS backup.** [C407](https://yageogroup.com/component-documentation/download/specsheet/FMR0H104ZF?lang=en) specifies 150 µA maximum continuous current. I counted 2,560 of 2,560 modeled 300 s empty charges and 512 of 2,560 repeated 300 s on / 10 s off cases with average charging current above that figure. The continuous rating alone cannot establish the allowed pulse duty. A hard 150 µA charging cap gives only 0.45 V rise on nominal 0.1 F in 300 s even without leakage. Require written waveform suitability or redesign the storage and charge path against the [300 s charge and 1,800 s retention test](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/bench/first-article/ATP.md#L13).
- **Buying and assembly.** I recounted the [162-line ledger](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E914/sourcing/preferred-lots-HOLD.csv). R155 and C407 have no confirmed code, 13 historical shortages total 439 pieces for 25 before losses, 28 stock entries are unknown, and no lot A receipts are recorded. Categories overlap. The $97.41 per start partial subtotal omits 60 component prices and other costs. Refresh against the [unsent RFQ](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/f4c828838075b42906d8e52d44cc10bdcd8d67c4/rev2/qualification/E915/manufacturing/RFQ.md). The requested split is 356 SMT plus ten manually fitted parts and USB stakes at the factory. Owner installation is U401 PA1616D alone, 20 joints each and 500 per batch, conditional on factory acceptance.

## 3. Local engineering pass

Follow [the E9.16 assignment](PERSISTENT.md) on `design/asc-r2d-e916-power-decision`. The [trace checker](verify_traces.py) independently recounts the stored intervals. It does not test a revised solver or a physical unit.
