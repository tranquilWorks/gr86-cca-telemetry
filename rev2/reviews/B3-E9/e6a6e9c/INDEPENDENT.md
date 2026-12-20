# GR86 Rev 2 | Independent review of E9.16

20 December 2026 · [e6a6e9c](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/e6a6e9c6355325e79b450f044093fbc212917817) · **HOLD both lots of 25**

The new analysis supports replacing the 5 V regulator. The existing board still contains the LM5164DDAR and 6 µH inductor. Current limiting recurs during a simulated ordinary SD write at 14 V. Accepting a recording interruption during cranking does nothing to address this case. There is no measured SD corruption or board failure in this evidence.

## Which version to continue

The [E9.16 update][results] and the [E9.17 assignment][assignment] are sibling commits, each one commit past `8d9e71d`. The 59 changed files in E9.16 cover qualification and review. No schematic, layout, fitted BOM, placement file or device firmware changed. E9.17 remains at `c741fca` with three handoff files.

Continue on `design/asc-r2d-e917-power-redesign`. Run its original preflight at the handoff commit. Verify the E9.16 update in a separate worktree and carry its results and applicable tool improvements into E9.17. A direct merge changes two identities checked by the original preflight. Preserve the historical checks and explicitly verify both inputs before combining them.

| Git tree | At E9.17 handoff | At E9.16 update |
|---|---|---|
| rev2/qualification/E913 | `c86669ae` | `c86669ae` |
| rev2/qualification/E916 | `934c9421` | `ad009727` |
| rev2/reviews/B3-E9/f4c8288 | `ad431376` | `92357d6b` |

## What I verified

- Opened the native E9.13 project with KiCad CLI 10.0.8 in scratch. Exported 279 nets, with identical reference and pin membership to the archived native netlist. ERC, DRC, unconnected items and schematic parity each reported zero under the configured checks. The project ignores some checks, including missing courtyards and footprint filter mismatches. Supplier tolerances and physical fit remain separate.
- Verified the E9.16 checksum manifest and ran `tools/verify.py`, `tools/bench.py sequence` and `tools/bench.py integrated`. All returned zero. All 16 physical dispositions remain blocked. The historical timestamp reproducer still returns its expected failure.
- Recounted the ten [updated power archives][charge] independently from adjacent switching pairs. This review used saved switching runs. I did not rerun the switching solver, operate hardware, contact a supplier or change any branch.

## Hardware decisions

| Priority | Finding | Closure test |
|---|---|---|
| 1 · Replace U121 | 187 of 566 complete write periods ended early under current limit at the 821.142 mA external command. Two additional endings were inside the 1 ms window on boundary periods. This is 33.0% of complete switching periods in that window, **not a write failure probability**. | Implement a new editable supply schematic, footprint set and connectivity. Demonstrate positive current margin, no recurrent limiting in service, monotonic startup, voltage accuracy, protection, thermal and fuse margin at the documented load corners. |
| 2 · Retire the passive trial | The 18 µH trial shows a 7.400 mV startup fall and only 5.701 mA step reserve before remaining uncertainty. Loaded 10 → 5 → 10 V recovery has 516 short intervals among 2,669 pairs, 14 after the voltage guard and zero with CORE asserted. | Preserve the crank dropout allowance. Prove controlled shutdown, restart and a truthful gap, with durable recording and BLE recovery within the specified five seconds from each qualifying F1 crossing. |
| 3 · Control U153 | The fitted 816 µF upper screen has about 35 µs calculated spare for discharge. A separate oversized local-bank stress takes 5.183 ms against 4.2 ms. The oversized bank is a sensitivity case. | Coordinate turnoff with RUN, quantify reverse current and verify local decay below 0.30 V within 4.2 ms without rebound. Verify the actual fitted bounds and Q152/R165 pulse energy. |
| 4 · Revise GNSS backup | The existing C407 misses first-rest retention in 1,560 of 2,560 modeled combinations. The proposed PHV device needs a different footprint, controlled charging and new placement. | Show charge and retention limits at temperature and end of life, repeated starts, mechanical clearance and factory assembly. Confirm retention on hardware. |

**Regulator selection.** The [LM76002-Q1 proposal][replacement] is still an engineering candidate. Resolve the basis for the inherited 13 mV feedback ripple rule before using it to reject a plain divider. TI documents ripple injection for the [LM5164, sections 6.3 and 7.2.2.6](https://www.ti.com/lit/ds/symlink/lm5164.pdf). The [LM76002-Q1, sections 7.3.1 and 7.3.9](https://www.ti.com/lit/ds/symlink/lm76002-q1.pdf) uses peak current-mode control and describes CFF as a compensation element. Select it from actual loop response and capacitor characteristics. Explicitly retain or supersede the old criterion with engineering rationale. Compare automatic and forced PWM operation at the actual minimum load. Keep output tolerance, input transient, PGOOD and stability checks.

## New sensitivity in the 3.3 V branch

The [powered rail model][loads] ramps U151 to a flat 3.36 V. The [leakage update][model] computes charging from the voltage difference through 0.33 Ω. Its sub-nanoampere steady charging result cannot establish the 0.5 mA traffic limit under dynamic SD load.

For a settled capacitor with constant leakage, 997.5 Ω bleed and a hypothetical **1 mV linear rail recovery in 1 ms**, the incremental current at the end of the ramp is `(ΔV/T) × (τ/Rs) × (1 − exp(−T/τ))`, where `τ = C × (Rs ∥ Rbleed)`. This isolates sensitivity to rail movement and makes no claim about the real waveform.

| C206 | End charging current | Rise in 1 ms reaching 0.5 mA |
|---|---|---|
| 544 µF | 0.542 mA | 0.923 mV |
| 680 µF | 0.672 mA | 0.744 mV |
| 816 µF | 0.796 mA | 0.628 mV |

At 3.46 V and the [inspection budget][captures] of 990 Ω, allocating 428.4 + 11 µA for leakage and other draw, 500 µA for charging and 500 µA for measurement leaves **65.65 µA** of the 5 mA total. The 997.5 Ω model gives 91.93 µA. Doubling capacitor leakage makes both negative. Exercise the actual U151 load response, bandwidth and uncertainty while logging SD traffic, R158 current, rail voltage and C206 voltage on a common clock. Distinguish total current from incremental charging. Do not take the steady model as a pass.

## Two reproduced validation defects

The fixtures were disposable and synthetic. The actual production validators were unchanged. **No automatic release occurred.**

1. **Out-of-window CAN data.** The integrated [gap check][gap] now rejects an outage missing guarded F1 recovery. The standalone check and archive sealing still accept an outage beginning 6.7 s after the inferred restart. Separately, a staged A01 test added valid chained CAN records at boot-relative 3,155,000 µs in A and 60,000,000 µs in B. The first maps to 3.346 s when B's reset is asserted. The second maps to 64.096 s in a 40 s acquisition. The result still reached manual review with all 77 existing negative controls intact. Validate the entire decoded range of each session with alignment and clock uncertainty against its powered, reset-permitted interval. Reject each bad case independently and together. Retain valid edge cases and the guarded F1 test. Require independent evidence for attribution wherever the standalone tool lacks it.
2. **Incomplete initial flash read.** The [prewrite check][prewrite] rejects an undersized dump before quarantine. With one byte missing and byte zero nonblank, the correct length rejection left no lock. A replacement erased dump and matching capture under the same request then reached claim and packaging for both logger and display. Existing full-length nonblank captures still quarantine correctly. Preserve the incomplete first acquisition and its metadata. Invalidate that request across both targets and require a fresh controlled acquisition. Test missing, truncated, oversized, changed, and valid captures through claim and pack.

## Ordering

The [sourcing ledger][factory] still has 13 historical shortages for 25 boards, 28 stock unknowns, 60 missing prices and zero confirmed lot receipts. These are ledger counts, not a live inventory check. C4360891 is a lead for the existing C407. R155 candidate C6195386 is the W grade, distinct from the issued Y grade. Neither approves a substitution. Rebuild this ledger against the redesigned BOM.

Before routing, establish the supplier-supported six-layer stack, copper, USB impedance tolerance, hole and registration limits. Check the 27 affected trace segments at 14 pins before changing connector lands. For both lots require factory fitting of all board parts except U401 PA1616D, including C407 or its replacement and USB stakes. Confirm actual assembly acceptance, loss allowance, allocations and landed cost before ordering.

## Reproduce the independent checks

Use Python 3.11 or later in a clean, trusted checkout at `e6a6e9c6355325e79b450f044093fbc212917817`. Keep the companion script outside the checkout. From the repository root run the following, adjusting the script path.

~~~bash
python3 -B ../GR86_E916_Checks_e6a6e9c.py --fixtures
~~~

The script verifies the E9.16 tree and manifest, recounts the ten cases, computes the RC sensitivity and runs both disposable tests. It deliberately exits 1 with three FINDING messages on this baseline. A traceback means the reproduction was incomplete. Omit `--fixtures` for the quick power-only check. The script is pinned to the historical evidence. Add corrected negative tests to E9.17 separately.

[results]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/reviews/B3-E9/f4c8288/RESULTS.md
[assignment]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/c741fca2bb015a334017f6bfa97537aedb3ef293/rev2/reviews/B3-E9/8d9e71d/PERSISTENT.md
[charge]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/power/charge/README.md
[replacement]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/power/REPLACEMENT.md
[loads]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/tools/loads.inc#L32
[model]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/tools/charge.py#L42
[captures]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/bench/first-article/CAPTURES.md#L114
[gap]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/operator/gap_archive.py#L139-L157
[prewrite]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/operator/prewrite.py#L137-L154
[factory]: https://github.com/tranquilWorks/gr86-cca-telemetry/blob/e6a6e9c6355325e79b450f044093fbc212917817/rev2/qualification/E916/manufacturing/README.md
