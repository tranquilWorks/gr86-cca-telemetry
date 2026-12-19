# GR86 Rev 2 E9.15 • HOLD both lots

**[Preferred review entry](../../../qualification/E915/README.md)** · [Independent findings](INDEPENDENT.md) · [Execution record](PROGRESS.md) · [Reproduction](../../../qualification/E915/VERIFICATION.md)

The blank inspection sequence is corrected and tested. The regulator remains a **design blocker**. Do not order the held board. Do not install trial parts as a production workaround. Retain E9.13 hardware, firmware, BOM/CPL, plots and the E9.14 physical review archive. Use E9.15 for inspection and the current unsent supplier request. No purchase, upload to a supplier, reservation, manufacturing authorization, vehicle use or physical approval.

## Power decision

[259 cases and 1,606 windows](../../../qualification/E915/power/README.md) · [Signed phase margins](../../../qualification/E915/power/worst-HOLD.csv) · [Independent comparison](../../../qualification/E915/power/independent-HOLD.csv)

The issued 6 µH / 23.7 kΩ control at 14 V reproduced 138 early switch turnoffs in 566 complete write periods. Startup, step, write and release margins to 1.25 A were −269.43, −170.80, −170.92 and −166.30 mA. All 12 supplied trials reproduced on the issued CAM inputs at the corresponding time steps. The 18 µH / 23.7 kΩ low-bank step missed by 16.49 mA with 41 detects and no early ends. The 22.1 and 21.5 kΩ alternatives reached +1.36 and +8.91 mA respectively, but still cut 27 and 13 startup pulses at 0.625 ns. Increasing the two reservoirs from the screen's 145.45 µF effective total to nominal 200 µF changed the 21.5 kΩ low-bank step to **−5.17 mA** and high-bank startup to 346 early ends.

Worst signed headroom in mA for the 18 µH / 21.5 kΩ trials with the complete 8 mA local and 10 mA error allocations follows. Each column can come from a different case. The unchanged C507 is separate.

| Each C131/C136 | Startup | Pre | Step | Write | Release | Settled | 5 V interruption | Recovery |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 µF | −113.34 | +658.35 | −30.20 | +40.83 | +55.82 | +658.65 | −84.00 | +733.14 |
| 47 µF | −92.00 | +658.36 | +0.67 | +40.96 | +58.72 | +658.62 | −83.94 | +733.14 |
| 10 µF | +92.19 | +658.85 | +5.71 | +40.61 | +45.15 | +659.10 | −83.97 | +723.57 |

The 10 µF trial showed no normal cuts in 85 samples. A low-bank rising rail fell 27.36 mV on 25 µs means at two resolutions and 30.72 mV in the separate-leg test. Hot 5 V crank recovery produced a 775 ns period at both 1.25 and 0.625 ns in related lumped and separate-branch trials, equivalent to 1.29 MHz. The 8 V dip retained positive reserve. All 20 deep interruptions violated continuous operation yet reached a guarded final converter window. Logger and BOX recovery and a truthful timestamp gap remain physical tests. No exception or derating. No estimate of field failure probability.

## Operator correction verified

Use [the traveler](../../../qualification/E915/operator/TRAVELER.md) and [evidence contract](../../../qualification/E915/operator/SEQUENCE.md). I04 is isolated electrical testing on a blank unit with shutdown. I05 verifies both targets, captures all erased bytes, holds ROM through full readback, then requires two independently challenged station boots, verified CRC, both paired residuals and ratio ≤0.006. Power off and prove K1/K2 open before the receipt. A nonblank BOX stops for controlled disposition. Preserve NVS on service updates.

Use a fresh loaded run with media and arm the capture before power. Require BLE and first durable telemetry sync within 5 s from that run's F1 crossing including uncertainty and retries. Representatives require cold and restored A01 through A06, a separate installed phase then A07/A08, independent I06/I07 and separate A09. Routine serials require the signed qualification and distinct functional evidence. Valid dry runs stop at manual review. The [37 representative refusals](../../../qualification/E915/checks/sequence-HOLD.txt) include both missing readbacks and four actual boot replays. [Routine controls](../../../qualification/E915/checks/routine-check-HOLD.txt) include 11 new refusals for failed or late sync, BLE, timing, setup and renewed charging. All forms are unfilled.

## Exactly what remains

| Owner and gate | Next action and exit criterion |
|---|---|
| Design, before ordering | Resolve the 10 µF ramp and prebiased hot restart with supported L, C, delay, loop and sequencing bounds or select a controlled-start converter. Preserve strictly positive peak reserve including errors, monotonic startup, correct PG/reset, no recurrent service limiting, 4.9005–5.0995 V, ≥13 mV FB ripple, minimum off time, ≥1001 ns plus two solver steps and ≤1 MHz. Keep the 930 mA inclusive limit. Prove inlet duty, fuse RMS and thermal resistance under the [full limits](../../../qualification/E915/power/README.md). Reissue all affected design and production files and repeat scoped qualification on the selected build. |
| Supplier, before ordering | Obtain [one signed process and supply return](../../../qualification/E915/manufacturing/RFQ.md). Confirm 42 plated pins and nine latch bores, registration, annulus, seating, actual mates, rear access and tool clearance. The generic pin interval misses both ends. The 1.70 mm pad alternative puts 37 of 42 sites below clearance. Require the compensated six-layer 2/1 oz stack and 81–99 Ω including uncertainty, tee, masks, via treatment, coupon and TDR plan. Require D101 SMT and drop limits, C407 pulse duty and shipping approval. Redesign unsupported features. |
| Purchasing and owner, before ordering | Secure both 25-start dates through JLCPCB. Confirm all 162 exact factory MPNs including R155 and C407 intake, placement, pack, loss, minimums, allocation, shelf life and month-six coverage. Historical shortfalls are 439 pieces for 25 and 927 for 50 before losses. Another 28 stock levels are unknown. The $97.41 partial per start lacks 60 lines and services. Require the total landed cost per good unit and owner budget approval. No live receipts. |
| Independent reviewers, before ordering | Check the corrected physical package, schematic, layout, polarity, harness, thermal/EMC, enclosure, supplier overlays, actual production identities, fixture, blank supply and safe test plans. Close and sign [I01](../../../qualification/E915/manufacturing/SIGNOFF.md) for that exact revision and lot. Obtain explicit separate purchase authority. Any diagnostic build requires its own limited authorization. |
| Physical qualification, after separately authorized hardware exists | Commission probes and fixture, verify both blank readbacks and station. First article for each lot must pass the [ITP](../../../qualification/E915/bench/first-article/ITP.md) and [ATP](../../../qualification/E915/bench/first-article/ATP.md), including retained gates on input protection, power under load and crank, thermal, GNSS duty and retention, SD/BLE, USB/TDR, passive CAN, display, pressure, loom, vibration, EMC and recovery. Require independent A09 and serial checks. No vehicle or production release by inference. |

JLCPCB sources and fits **356 SMT and ten manual components** and solders all four USB shell stakes, totaling 52 listed factory joints. C407 stays at the factory. The sole owner solder operation is **U401 PA1616D, 20 joints per board, 500 per lot**. Then flash, calibrate, inspect and accept each unit. No consignment or recurring rework.

## Scope and custody

Branch `design/asc-r2d-e915-closure` from `2ca0b0f3d068c2d1c625b8c1187ee411682c1984`. Began 22:25:53 UTC on 19 Dec 2026. All nine solver groups and four final operator suites completed by 23:11:40 (45 min 47 s elapsed). Signed margins, physical trial land compatibility and supply readback were checked again at 23:13:38 (47 min 45 s). Native Git transport could not resolve GitHub. Fetched the branch and handoff through the authenticated GitHub connector. Verified the parent and the prior full remote tree plus exactly the three incoming blobs. The isolated local mirror has a different history root. Publish against the exact remote parent with an expected-head check and no force. Remote publication SHA and final wall time are reported after readback.

Ran the parent offline baseline once. Reused the hash-matched CAM export. Reopened both archive levels, checked all manufacturing rows, gauges and USB sections, compared the controlled replay, exercised the staged operator CLI, inherited refusals, supply arithmetic and signed fixture controls. See the [verification instructions](../../../qualification/E915/VERIFICATION.md) and [execution record](PROGRESS.md). No 18-hour campaign. No new CAD or firmware was issued.

* E9.13 hardware tree `c86669ae021b219a9b6e173f3a81fd9aea3e728e`
* Retained review ZIP `835ea0dba9e1f5492a1632689fced7099fd87a1a55992becd88219dc9834a7f3`
* Nested fabrication ZIP `b2bdd61c8b79e77604c823f2919817cc9d675d52c8597371109aae01f0e07aaf`
* [E9.15 inventory](../../../qualification/E915/SHA256SUMS) SHA-256 `690c66af100234659d21c6bbfc59c44e43eecc21af2b12551be1b4b10aaaef93`
