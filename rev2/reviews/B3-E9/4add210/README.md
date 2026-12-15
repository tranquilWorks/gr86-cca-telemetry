# GR86 telemetry · E9 independent review

**15 December 2026 · Hold the board order. Make one local hardware correction before freezing the artwork.**

[Reviewed tree at 4add210](https://github.com/tranquilWorks/gr86-cca-telemetry/tree/4add2103da6b975fb8aa2f303ef913f2ef345d9a/rev2/qualification/E9) · [Changes since f1c75dd](https://github.com/tranquilWorks/gr86-cca-telemetry/compare/f1c75ddfea32505c20207908db9239027ecf014f...4add2103da6b975fb8aa2f303ef913f2ef345d9a) · [Implementation response](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/4add2103da6b975fb8aa2f303ef913f2ef345d9a/rev2/qualification/E9/ROUTING-RESPONSE.md)

36be2d0 implements the changes. 4add210 updates the review index. Native board, schematic, BOM, placements and original Gerbers are unchanged. All design experiments below used temporary copies. The owner accepts a crank reset and wants unattended recovery with an honest time gap. The target remains two lots of 25 boards a year with only U401 installed by the owner.

## 1 · Before releasing artwork

### H1 · Ground the unused power-good output on U153

The fitted TPS22953QDQCRQ1 charger has an explicit no-connect on U153 pin 7. See cad/Power_3V3.kicad_sch line 461, cad/GR86_Rev1.kicad_pcb line 115436 and checks/native.xml line 15421. [TI TPS22953-Q1 §9.3.3 and pin table](https://www.ti.com/lit/ds/symlink/tps22953-q1.pdf) specify grounding unused PG and the exposed pad. This pre-existing discrepancy is inexpensive to correct. No functional failure has been observed.

1. Change the source schematic and its generator so U153.7 is grounded. Preserve the separate U152.7 connection to 3V3_ENABLE. U153.8 and its existing sense function are outside this edit.
2. The scratch trial used one 0.160 mm back-layer segment from (80.05, −4.00) to (79.10, −4.00) mm in the reviewed PCB coordinates. This links pin 7 to the interior of exposed GND pad 11 with no extra via or part. Confirm the pad mapping on regenerated artwork.
3. KiCad 10.0.8 found zero DRC violations, disconnects or parity errors after the synchronized trial edit. Among 1,145 reference/pin assignments the sole net change was U153.7. KiCad 9.0.8 also found zero DRC violations on the base layout and only the existing nine on the 0.160 mm routing trial. The trial edit produced **one ERC error** between U153.7 open collector and F1.1 ground power output. Resolve that intentional connection with a narrowly documented pin-pair ERC disposition tied to the TI guidance, or a reviewed net-tie implementation. Preserve global drive checks and the actual pin types.
4. Assert the two PG nets independently. Refill using the pinned generator, rerun schematic parity, DRC and ERC, and regenerate electrical exports, checksums, CAM and manufacturing views. Rebase the alternate routing study and review any changed net counts. Do not use the old plots for a revised board.

### H2 · Get supplier process decisions before retuning USB

The checked-in plot archive and IPC test file reproduced the entire original-9.json report including hashes. The comparison matched 279 nets and 860 plated barrels, with zero opens, shorts, unmatched records or unprobed groups. The improved checker correctly caught the three tiny unlabelled In2.Cu regions on each KiCad 10 control. Keep the 9.0.9 production plot requirement. This review used the actual archived original plots, the previous 9.0.8 trial plots for unchanged geometry and 10.0.8 controls. It did not regenerate production plots with 9.0.9.

- Request DFM for the original E9 and quote the 7628B alternative separately. Resolve C532.2 to OIL_5V at 0.149800 mm on the original versus 0.160499 mm in the trial. Confirm the nine 0.150 mm pad gaps at U1301 and U1401, soldermask and stencil independently.
- L3 ground projects below 96.21% and 96.16% of the L4 pair centerlines. Check the rest, launches and manufacturing extremes with the supplier. The earlier 98 Ω L6 and 94 Ω L4 estimates for 7628B are only screening estimates. Require separate L4 and L6 TDR coupons at 81–99 Ω. Choose the stack and compensated geometries together.
- The 64 stack comparisons and 24 path extractions reproduced. The largest extra modeled loss is 3.467 mV to U801.1. Add U202.5 to the shared-load path analysis before choosing the thinner foil. The deliberately conservative method that puts the entire 773.44 mA on each path gives +2.46 mV falling-threshold margin on E9 and −0.56 mV on 7628B. An illustrative split gives +24.24 and +22.73 mV. These bound different assumptions. Measure SENSE against U202 ground during ramp, reset release, write and restart. Evaluate rising release separately. [TI TPS3808E-Q1 electrical characteristics](https://www.ti.com/lit/ds/symlink/tps3808e-q1.pdf).

## 2 · Power and production test decisions

### P1 · Keep the first-article load envelope explicit

The following estimates use 8 V at U121, 80% U151 efficiency, 60 °C ambient and 43.4 °C/W. The 930 mA cap is the project's proposed test limit. U121 is a [1 A LM5164-Q1](https://www.ti.com/lit/ds/symlink/lm5164-q1.pdf).

| Load case | U121 total | Margin to 930 mA |
|---|---:|---:|
| Recording | 684.87 mA | +245.13 mA |
| SD write after C206 settles, J401 empty | 910.94 mA | +19.06 mA |
| Same with 20 mA antenna | 930.94 mA | −0.94 mA |
| Charge overlap, J401 empty | 955.84 mA | −25.84 mA |
| Simultaneous modeled peaks | 1,213.27 mA | −283.27 mA |

Startup now isolates SD before BLE and starts the worker afterwards. This reduces one overlap. There is no enforced total-current ceiling. Demonstrate that peak combinations are bounded or add sequencing or load management. If the real workload still exceeds the rating, revisit the regulator. The settled estimate also reaches about 137 °C at 70 °C/W. Confirm in-dash temperature rise in the actual enclosure. Measure active antenna draw before including J401 in a supported configuration.

### P2 · Correct the F1 voltage claim

tools/review_power.py and REWORK.md still report 8.359 V as a required feed for the settled 8 V local case. The computation includes resistances but omits D101, D1111 and the two protection thresholds. The main divider, with the gate discharged, gives 0.525 × (1 + 3300/169 + 3300/40000) ≈ 10.82 V **after D101** for nominal UV release. F1 must also cover upstream losses. This is one enable condition. It does not guarantee complete startup. [ADI LTC4367 pp. 4 and 7](https://www.analog.com/media/en/technical-documentation/data-sheets/4367fb.pdf) · [Vishay S5J family](https://www.vishay.com/docs/88931/s5a.pdf).

Keep 8 V as a local converter stress test. Model cold start, running dropout and rising recovery separately for each branch. Sweep F1 down and up from normal operating voltage, recording both diode outputs, U121, U202, display enable and storage state. Require stable autonomous recovery, preserved prior files and a visible gap or explicit unknown duration.

### P3 · Separate transient settling from steady leakage

At 3.4 V across a 990 Ω R168, bleed alone draws 3.43434 mA. The current 3.44 mA total threshold leaves about 5.7 µA, or 1.7 µV across R158, before leakage and measurement error. [Panasonic 6TPE680MI table, page 4](https://industrial.panasonic.com/cdbs/www-data/pdf/AAA8000/AAA8000C36.pdf) specifies 428.4 µA maximum under its five-minute catalog test. This cannot establish the subsecond value at board voltage. Adding that full number as a sensitivity would add about 0.40 mA at U121. Characterize the time-dependent branch and shunt uncertainty. Gate transient decay relative to an independently bounded steady baseline, then enforce the total load limit. Define whether 180 ms is a fixed design guard in addition to the measured reset timing.

## 3 · Software and station work in parallel

| Area | Reproduced result | Next acceptance test |
|---|---|---|
| Commissioning | All 170 adverse-gain cases pass the original failure through the command handler and simulated UART. The suite also passes 10,880 endpoint pairs. However, 38 of 170 unshunted excitation levels fall below the measured calibration interval. A synthetic offset below 4.94 V produced a 6.37 mV miss against a 2.825 mV reported bound. | In station/calibrate.py open both trim relays after reboot and compare fresh EXC to the DMM at actual loads. Reject excessive residual or extrapolation. These case counts do not estimate yield. |
| Persistence | A simulated no-op reboot passed the electrical sweep with the same RAM state and CRC. | Require a changed boot identity or verified power cycle together with unchanged unit ID, revision and CRC. Reject a stuck relay. |
| GNSS alignment | The original 110 ms timestamp error is fixed. All 303 channel samples in a 10 Hz control aligned with a 100 µs test phase bound. With no bound, all 303 timed values were withheld as designed. | Characterize PPS phase on the actual module. Preserve raw, solution and arrival timing separately. |
| Clock continuity | At four consecutive 1 Hz PPS edges, fixes at UTC seconds 10, 11, 15, 16 produced six seconds of elapsed UTC in three boot seconds. A following session at second 20 still got a clean 4.000 s ±700 µs gap. Same-boot overlapping monotonic ranges also passed. | Cross-check elapsed UTC, PPS counts and monotonic time across anchor groups in desktop/reconstruct.py and desktop/trip.py. Mark jumps disputed, preserve raw evidence and withhold a precise gap until the mapping is trustworthy. |
| GNSS retraction | A valid GPRMC followed 10 ms later by void GNRMC for the same epoch removed live position. Desktop still exported latitude 33.75° as observed. | Persist same-epoch invalidations before the duplicate return in cca_telemetry.ino. Invalidate those observations on replay. Preserve benign duplicates. |
| Lap display | Normal and reverse-order partial updates passed. A queued lap arriving 1 µs before refresh and processed just after it showed lap 3 with lap 2’s −123 ms. A slow split could leave a delta visible at age 1.6 s. | In src/monitor.cpp reject pre-request events or stage a complete pair. Use the oldest contributing receipt for age through to the screen. |
| Screen cadence | 1,200 wire batches in 60 s. At a 5.05 ms service interval the simulated 40 ms renderer selected 18.75–19.33 distinct pressure updates/s. A 35 ms subscription trial produced 22.35–22.98, with 25 at 3 ms service. | Trial 35 ms in display/dash/dash.h. Repeat under load, with polling and jitter. Verify unique values and latency by camera on SKU 28141. The simulation is an estimate. |
| Evidence checker | bench/first-article/inspect_run.py admitted a one-second window crossing into the required 10 ms region and inconsistent 5.10/4.75 V oil rails with a claimed 95 mV drop. It rejected a valid 0.71 + 0.90 = 1.61 A boundary. Positive status still requires manual review. | Enforce interval overlap at both boundaries, reconcile synchronized rails against measured drop and compare currents in integer µA or decimal units. Keep manual review. |

## 4 · Release evidence

- All 963 E9 manifest entries, all five image-directory checksums and all 56 logger source entries matched. Recomputed source ID 9da9412be312e5e82930b3e626dc149c698a4847797838c8093159a26d950de2 matches the manifest and the embedded 64-bit prefix. Update the stale 871,779-byte figure in SOFTWARE.md to the build log’s 872,311 bytes. The host suite passed. The existing images were checked without rebuilding or flashing.
- Both 25 and 50 schedules still require supplier prices and allocation. Retain the factory plan of 356 SMT and 10 additional factory placements with U401 by owner. Resolve aliases, assembly process, landed cost and fit. The 31 missing fitted-body models, rear 12 mm C407 envelope, J705 mating and R1403 probe access still require physical review.
- Order a small instrumented first article only after H1 and the applicable process, power, fit and sourcing decisions. A 25-unit run needs measured electrical, recovery, fixture and vehicle evidence.

## Replaying the independent checks

Use a trusted checkout of the reviewed commit. Unpack the ZIP and run the command below from this review directory with Bash, Python 3.11+ and a C++17 compiler. The two optional sense checks need KiCad 10 pcbnew via PCB_PYTHON. Keep Python assertions enabled.

    bash replay.sh /absolute/path/to/rev2/qualification/E9

Compare the new logs with [evidence](evidence/). A zero exit means the probes completed. Several deliberately reproduce faults. The scripts extract parts of this revision’s firmware and use simulated inputs, so recheck extraction after source changes. See the repository’s VERIFICATION.md for the separate native build and CAM workflow. The PG experiment reports are included as evidence only. The archive contains no fabrication outputs or corrected board.
