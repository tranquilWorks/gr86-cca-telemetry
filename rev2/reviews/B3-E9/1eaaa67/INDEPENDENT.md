# GR86 Rev 2 · E9.20 issue 257 independent review

**Keep the routed design as the engineering baseline. Hold first-article fabrication and both 25-board production lots.** The next revision should resolve the power decisions and repair the confirmed software defects. Additional layouts that reproduce an unchanged failure do not move the board closer to an order.

Reviewed December 26, 2026. [Board commit](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/1eaaa67cd644b84a7d65050fec17459eff42790c) · [Local results](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/1eaaa67cd644b84a7d65050fec17459eff42790c/rev2/reviews/B3-E9/7459032/RESULTS.md) · [Candidate](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/1eaaa67cd644b84a7d65050fec17459eff42790c/rev2/qualification/E920) · [Dash branch tested separately](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/ea14c508dd44d042ea2622d2eb12616e29f0beec/rev2/dash-link)

## What the new push accomplished

The work log records offline closure. Both main and the E9.20 design branch point to the reviewed commit. I compared Git objects. The issue 257 native CAD, parts file, firmware sources and images are identical to issue 256. The final commit leaves the E920 tree at `0f08dd988f34d1598c30dbab50de7a8d5fdcc8ec`. The new experiments rule out proposed alternatives. They do not change the fitted circuit.

| Independent check | Result |
|---|---|
| Native board | Refilled zones and ran KiCad 10.0.8 ERC, all-track DRC and parity on the issued PCB and libraries. Zero reported violations, opens or parity issues under the project rules. All 87 inherited opens on 34 nets are accounted for. |
| Drawing and assembly | All 1,390 net/reference/pin tuples on 324 nets match the saved netlist. All 450 factory positions agree on reference, package, side, location and rotation. The assembly plan has 440 SMT and 10 through-hole placements, including C407. U401 is the sole owner installation. |
| Original recorder issues | Reproduced 40 misses in the earlier first-admission control and zero in 154 candidate orders. The worker passed 39 recovery, 176 retirement, 295 debounce, 160 continuous-traffic, 171 retained-card and 133 BLE scheduler cases. The earlier lost-group and write-fault controls are useful closures. |
| Previous inspection failures | Both original R412 and C407 adverse traces were rejected. The missing-owner archive control was rejected. The new cases below exercise different paths. |
| Original power work | Recalculating the selected primary tables gives +11.415 mA at R128, +99.798 mA winding and +4.674 mV minimum monitored rail spare. The U151 selected sweep reaches 51.741° phase and 7.482 dB gain. These are conditional subset results. |
| Qualification | All 16 physical records remain blocked. The digital checks establish neither hardware performance nor factory acceptance. |

## Newly reproduced issues

Paths are relative to `rev2/qualification/E920` unless otherwise stated. Each named probe is in `replay/probes/` with the original output in `replay/evidence/`.

### 1. SD current still exceeds its allocation with separated host releases

**Electrical decision required.** I rebuilt the eight-port model from `auxiliary/pcmc.cpp` and `experiments/ten-mesh/transfer.py`. All 24 stimuli meeting the installed capacitance floors matched their saved stimulus digests. At the 183.67 mA card load, the U801 feed reached 261.883–279.235 mA. All 24 missed 244 mA and six also missed the distinct 50 mV limit. The worst drop was 54.263 mV. The two extremes need not occur together.

The additional `u801_spacing.py` probe keeps the rising edges and staggers the 230 and 227.93 mA load withdrawals in both orders. At 4.84 V, 25 °C, 90 mΩ switch plus 6.5 mΩ path, 15.404 µF switched storage, 750 kHz and 100 ns edges, ±15 µs separation still gave 245.802 and 247.083 mA. The 10, 5 and 2.5 ns integration steps agree within 0.002 mA. At ±25 µs that point cleared. With 570 kHz and 3.12 µF additional storage all eight ±25 µs cases across four phases failed at 244.230–245.383 mA. These are constructed load cases, with no inferred field probability.

**Decision.** Trace the 244 mA allocation to rail regulation, protection, receiver and simultaneous-load requirements. [TI lists the TPS22917 at 2 A continuous](https://www.ti.com/product/TPS22917). The current miss alone does not establish switch damage. Retain the existing gate until a documented system analysis supports a change. Even eliminating that current comparison would leave six drop failures. Model the actual host and card current trajectories with the installed capacitance. A fixed delay, moving R816 or the 8.16 µF interruption fixture cannot close this result on its own.

### 2. A hard SD read fault bypasses terminal handling

**High priority.** `read_fault_probe.py` requests an existing closed session via the production file API with card contact and power valid. Injecting EIO at read-only open produced a USB error, yet the worker reported healthy state 2, zero errors and no saved errno. A 20 ms PG pulse remounted the same seated card as session 2. The write-EIO control stayed in fault state 7 with socket power off.

In `firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp`, FileExchange returns without propagating the read-side media fault and restores the caller's errno. Follow the documented policy in `RECORDING.md`. Distinguish hard media errors on a live lease from a missing filename, refusal, EOF and interrupted operation. Cover directory open/read/close and file open/seek/read/close. Prove a PG dip cannot rearm a confirmed hard fault and qualified removal can. Retain all write-side controls.

### 3. The wired dash can display a healthy recorder after progress expired

`dash_probe.py` drops the status transition at 2,110 ms. At 2,272 and 2,871 ms the progress ages were 1,363 and 1,962 ms. The worker, BLE decoder and clean wired control reported DEGRADED. The one-drop renderer still selected RECORDING. The displays converged by 3,120 ms. The existing two-second packet expiry still works.

In the issued `rev2/qualification/E9/display/dash` receiver and renderer, age progress, sync and free-space health locally, with the same limits as the logger. Retain the loss latch across same-boot reconnects. Test a missed transition, recovery, rollover and reboot, then rebuild and bind the actual display image.

### 4. The three-mode dash and current logger do not build together

The separate feature head `ea14c508` forked at `2f4d5034`. Its original host checks passed, including the three modes. Overlaying its dash sources onto issue 257 failed at the explicit source check in `rev2/dash-link/stage.py`. The previous logger digest starts `ecbc5f54`, the issued one `acd3aaa2`. In a temporary copy, updating only that pin still failed compilation. The extracted cache now uses CAN_MAX_CACHE_AGE_MS before declaration. The oil block lacks freshness, time, fault and first-pressure context.

Keep the identity check. Update the extraction boundaries or share a compiled publisher module. Reconcile the actual CAN admission logic and oil validity path. Run the original feature control, then MONITOR, HYBRID, WIRED and the bench sender on the same current logger source. Rebind the selected display image. This is an integration gap between branches, separate from the issued wired display issue.

### 5. Three inspection checks can accept contradictory evidence

| Probe and path | Synthetic evidence accepted | Required correction |
|---|---|---|
| A03 · `e920_inspection.py` · `operator/rails.py` | During 301–303 ms, the retained trace requires ≥38.165 µC through R413. The changed 1 µs maximum allows only 2.20 µC from U405. Even emptying a full 7.332 µF at 3.78 V could contribute at most 27.715 µC. The accepted gap exceeds 8.24 µC. Both first and retained fixtures passed the inconsistent data. | Bound each fully observed interval using source peak, moving averages, actual storage and signed branch demand with opposing uncertainty. Reject physically impossible combinations while preserving the healthy traces. |
| I05 · `e920_inspection.py` · `operator/custody.py` | A nonblank display observation on an isolated logger-only failed parent was admitted at five separate insertion points, including before registered review. The procedure explicitly forbids that history. | Define the allowed station files by phase. Recheck every retained parent before begin, each claim, packing and readback. Run the full product CLI in addition to the direct function probe. |
| A08 · `pg_overlap.py` · `experiments/overlap.py` | The PG supplement credited a rise ending 13.3004 ms before cutoff and clock-before-bus ordering separated by 10 ns with ±50 ns per marker. It also returned HOLD without flagging a 350 mA pre-cut feed. | Require a bounded adjacent rise, and prove opening order after relative timing uncertainty. Explicitly assign or document the PG ramp peak criterion. The 244 mA ceiling is explicit in the separate card survey. |

These are gaps in evidence screening. No physical measurement, release or custody breach is implied. The readers retain HOLD.

## Other electrical work before a first article

1. **U1401 and the inlet.** The supplied nominal sensor startup row gives 644.106 mA and 535.969 nC against 480 mA and 480 nC. Reconcile internal cycle current with actual R128 and outlet response. For the 12.6 to 12.2 V and return case at 20 µs, recalculated main, display and common peak margins are −237.80, −111.03 and −163.68 mA. The 1 ms version clears. Establish actual cable, source, remote reservoir and load behavior. Check peak, RMS, pulse energy and thermal limits separately.
2. **Shutdown and clock.** [U152 blocking is specified when disabled](https://www.ti.com/product/TPS22953). Bound the enabled and partial-power path through rejoin. The proposed early detector still allows 41.501 µC reverse in the 100 µs challenge. In the submitted U806 waveform I counted 24 upward crossings of 1.790 V during the 30 ns open interval and another at 30.05 ns as clamping begins. Cover the complete handover. These are voltage crossings, not confirmed card clock events.
3. **Installed limits.** Verify capacitance, ESR, startup charge, wear and temperature jointly. The U151 storage alternatives, force-driven shunt and separate sensor supply remain experiments. Preserve GNSS charge and 1,800 s retention, fast restart discharge, clock isolation, rail guards, five-second BLE and durable-sync criteria. Allow crank dropout while preserving honest sync and loss reporting.
4. **Factory and physical evidence.** Obtain accepted outer copper, stack, registration, stencil, via, connector, secondary C407 assembly, passive thermal path and two-lot terms. Verify the final stencil suppression for 31 dry lands and four J1201 stakes. Re-extract after any population, routing or process change. An independent build decision must precede physical first-article tests.

## Cost and orderability

I recalculated all 217 factory lines from the repository's dated public prices and setup assumptions. Of the public counters, 61 are zero, 76 fall short for one setup and 79 fall short pooled. The groups overlap. The 79 pooled deficiencies account for $136.52 per board of modeled cost. No supplier allocation follows from these numbers.

| Pooled sensitivity | USD per board |
|---|---:|
| Component estimate with two setups | 220.79 |
| Cheapest displayed tiers with all required excess purchased, availability ignored | 209.97 |
| R-designator share of the $220.79 estimate | 100.03 |
| Stackpole RNCF subset included in that share | 51.25 |
| Eight identical 10 kΩ RNCF positions alone | 24.57 |

The pooled estimate excludes PCB, assembly, U401, test, freight and tax. Even setting the whole RNCF subset to zero in the base calculation leaves $169.54 per board. Treat $150 as an objective. Start cost recovery now. Prioritize the input-monitor and analog accuracy architecture. Preserve error budgets and avoid blanket substitution. Reprice R203 and R1407 separately from precision sense positions.

[Würth lists 7443551221 as active](https://www.we-online.com/en/components/products/WE-HCI), while the archived JLC record disables purchase. Confirm the exact channel or obtain accepted Global intake before replacing L121. [Nexperia lists BZT52H-A24-QX as active, GJ, SOD123F](https://www.nexperia.com/products/diodes/automotive-diodes/automotive-zener-diodes/series/BZT52H-Q-SERIES.html). Verify D122 reel and factory orientation. Resolve automated assembly for C177, F1101 and D101. Keep U401 as the sole owner installation.

## Recommended next assignment

Run the seven probes against the original revision first. Preserve their controls. Fix the confirmed firmware, display and evidence paths in parallel with the electrical decision. For each current limit, identify the source requirement, actual load envelope, justified uncertainty and the consequence of crossing it. Keep all current bounds until that review is complete. Require one selected implementation or one clearly identified missing measurement for each failing mechanism before another board-wide reroute. Return signed worst margins and an explicit decision on the next engineering prototype. A production release remains separate.

## Evidence boundary

The board SHA-256 is `6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328`. The selected review workspace verified 395 files against the E920 manifest before and after the targeted checks. Native design checks used KiCad 10.0.8 with repository rules including the documented ignores. Host control reconstruction used committed identities for uncompiled vendored BLE files. The I05 probe exercised actual functions with synthetic station records, excluding the additional full product precheck. The 24 service simulations and added load-separation probes were run here. Other power comparisons are independent table or waveform checks and review of the submitted evidence. I did not regenerate the entire 4,821-file suite, rebuild target binaries, run proprietary models, verify hardware, obtain a manufacturer quote or modify the repository.
