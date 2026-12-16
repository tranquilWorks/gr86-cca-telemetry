# GR86 Rev 2 · B3-E9.6 independent review

16 December 2026 · [design/asc-r2d-e9 at 6311d34](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/6311d344da386272392efb4046358f2cb6e07169) · [Engineering change 378258c](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/378258cdc098440ee0ae0adb3ab7bb9f732af92f) · [19-item register](https://github.com/tranquilWorks/gr86-cca-telemetry/blob/6311d344da386272392efb4046358f2cb6e07169/rev2/qualification/E9/checks/82e/ACTIONS.csv)

**Keep the current PCB for supplier review. Hold the order.** The change addresses the original examples. Extended testing found a desktop timing bug, two optimistic display tests and several ways the acceptance tools can reach the wrong conclusion. None currently establishes that the PCB needs a reroute. The limiting electrical question is automatic restart with the actual cold input path. A reset during crank is an accepted behavior.

## What I checked

I compared the branch tip with the prior handoff at `0b99a56`. The CAD, schematic PDF, assembly data, plotted fabrication archive and test netlist are unchanged. I ran the complete `bash tools/test.sh` in a disposable copy and checked all 1,079 manifest entries before and after. I also ran independent probes against the public entry points and host-compiled portions of the firmware. The exact project reports are under `rev2/qualification/E9`, abbreviated below as E9.

KiCad CLI 10.0.8 with zone refill and schematic parity gave zero DRC violations, unconnected pads or footprint errors under the project rules. ERC reported zero errors and one scoped exclusion on grounded U153.7 PG and F1.1. The included reports show the ignored categories. I checked the committed image identities and read the project's repeated-build evidence. I did not independently rebuild either ESP32 image, regenerate the controlled KiCad 9 output, test physical hardware or obtain supplier quotes. All new traces, grants, clocks and instrument records here are synthetic. A successful synthetic inspection sends a case to a human reviewer. It cannot authorize release.

## First changes to make

### 1. T1 — Preserve time spent running before SD logging begins

`desktop/trip.py` around line 101 subtracts the first recorded boot time when entering a different boot. This discards time spent starting up, waiting for a card or recovering storage. The original 4 s positive and 12/35 s negative controls pass. Delaying the first recorded observation exposes the problem.

| First B observation | First verified time on B | Prior tail plus B uptime | E9.6 treatment of a 9 s UTC gap |
|---|---|---|---|
| 2 s | 4 or 8 s | 4.21 or 8.21 s | Correctly retained |
| 2 s | 9 or 10 s | 9.21 or 10.21 s | Incorrectly retained |
| 27 s | 35 s | 35.21 s | Incorrectly retained with ±700 µs and no review flag |
| 2 s | 35 s | 35.21 s | Correctly rejected |

These intentionally conflicting clocks test the decoder's response to bad time evidence. A late mount alone does not create a false GPS fix. Nor does the lower bound establish an exact outage duration.

**Close when** distinct boots with known boot-relative timestamps count uptime from zero once, including intermediate boots. Stay relative to the prior high-water mark on a same-boot remount. Preserve drift and both clock error allowances. Reject impossible joins or leave the duration unknown and visibly flagged. Keep the raw sessions. Treat unproven clock origins conservatively. Repeat against independently timed power cuts and late media.

`late_mount.py` reproduces the issue. `trial_time.py` tests a candidate change in a temporary copy. It corrects one synthetic rollover fixture that put a second boot roughly 4,295 seconds into a nine-second gap. The first boot still crosses rollover and the assertions remain. All four impossible cases then reject, both controls pass and all nine desktop scripts pass. No source change was published.

### 2. D1 and D2 — Count only pressure the dash can use

The repeat fix works. At 4,970 µs service, 1,857 batches contain 1,759 acquisitions and 98 repeats. The 30 ms renderer produces 1,628 modeled changes over 60 s. The original 145 timings, six controls and 170 additional schedules were exercised by the project suite. Its supported-case minima of 25 wire and 22 visible changes/s depend on valid pressure and a favorable reconnect.

* **CPU stall.** `display/rate.py` around lines 119–125 injects valid oil after a blackout. The actual service watchdog in `cca_telemetry.ino` limits gaps to 5 ms. In `lcd_stall.py`, a 1 ms loop plus 6 ms every 100 ms gave a 7 ms gap, 754 invalid batches out of 1,875, and minima of 16 wire and 14 modeled visible changes/s. The 3 ms control gave zero invalid batches and minima of 27 and 26. This host model uses the service monitor, fault recovery and scheduler with ideal fresh conversions. The numbers depend on phase and do not establish a real storage stall.
* **Rejoin.** The model resets at HELLO and credits decoded batches even before the receiver accepts pressure. Moving reset just after HELLO in `lcd_rejoin.py` at 4,970 µs left the receiver without valid pressure for 1.00394 s and 32 batches. The existing score still reported a 23-change minimum. A reconnect delay can be normal. A rate score that includes those batches is misleading.

**Close when** the test separates a storage-only delay with continuing oil service from a blocked CPU. Keep the 5 ms fault check, model recovery and exclude invalid, stale, repeated or unaccepted samples from useful rate. Sweep reset phase and report time to first valid indication separately. Ensure unavailable data is visibly invalid. On the installed Waveshare 28141 BOX, correlate acquisition, decoded wire traffic and camera frames under simultaneous storage, BLE, CAN and screen load. For healthy operation require ≥20 distinct changes in every full second and ≥20 Hz over at least 60 s on each stream, ≤250 ms gap and source-to-frame latency with uncertainty, and ≥200 µs bus guard. Retain the failure controls.

### 3. C2 — Check both the raw conversion and the displayed pressure

`bench/first-article/inspect_run.py` around lines 329–332 expects the displayed value within 0.05 psi of one instantaneous conversion. The logger filters every 10 ms with a coefficient of 0.5. In `filtered.py`, SIG codes 3362 then 3330 with REF 16096 give 0.4850 then 0.3019 psi. Both are consistent with one 510.5 mV stimulus. The compiled filter publishes 0.4 psi. The tool accepts 0.3 and rejects 0.4 even though installed error including reference uncertainty is 0.5 psi against the fixture's 1 psi limit.

**Close when** A07 binds the correct J/W/O record group, acquisition, calibration and flags. Check instantaneous conversion against W, initialization and age against J, and actual indication and installed error against O. Keep the signed unclamped residual separate. If proving the filter numerically, capture every update and reset. Default 20 ms publication can skip a 10 ms calculation. Accept the genuine 0.4 and reject substituted digits, stale or mispaired records and the original invalid 0.0799 ratio. Keep the limits unchanged.

### 4. P3 — Make the restart model and the test use the same events

The independent-sign screen gives 11.95051 V worst rising threshold at −20 °C with a discharged gate and 0.75 V starting D101 drop. At a 12 V F1 lower bound that leaves **49.49 mV**. With 1.15 V from cold the threshold rises to 12.35051 V. The earlier fixed-drop 12 V control still misses 18 of 108 cases. The new 144-case set contains 120 claimed passes and 24 explicitly unsupported cases. These are deterministic corners, not failure probabilities.

`tools/front.py` switches to the loaded threshold after gate turn-on. `bench/first-article/CAPTURES.md` and `inspect_run.py` hold the 0.75 V limit until SENSE below 12.5 V. In `power_trace.py` a claimed −20 °C 6→12 V ramp over 1 s puts the gate 36 ms after F1 good. With an illustrative 3 ms gate-to-SENSE interval, shifting the drop to 1.15 V on the next tick after the gate changes just two samples and flips the inspector from manual review to rejection.

**Close when** one documented state sequence drives the model, capture definitions and inspector. Cover before gate, gate-to-SENSE, loaded running and ramps passing 12–12.5 V. Keep the stricter limit pending evidence. Measure D101, F1, gate, local U121 input, SENSE and reset together over fast, slow and repeated returns at 12, 12.5 and 14 V. Require ≥8 V at U121 from SENSE, at most one reset per dip, none at steady input, automatic mount, synced telemetry and BLE within 5 s of F1 good including timing error. Check display rejoin, GPS reacquisition and an honest global gap separately. Revisit the input hardware only if measured limits cannot meet the agreed recovery range.

## Manufacturing and qualification controls

Each of these cases reached the next review stage without evidence required by the written process. The signatures in the tests are temporary. No production records were altered and no unit was released.

| ID and reproduction | Observation | Correction and closure test |
|---|---|---|
| Q2 · `qa_probe2.py` | The write event at 20,050 µs has 0 ±5 mA. Only 20,040 µs shows 170 ±5 mA. The combined timing error is ±8 µs. The checker adds an entire 10 µs sample period and admits the isolated earlier pulse. | In `inspect_run.py` around lines 258–278, require time-correlated current above uncertainty at the event, with bracketing evidence or faster acquisition if timing is unresolved. Reject the displaced pulse, retain loaded positive controls and accept verified isolated boot. |
| S3 · `qa_probe2.py` | Byte tampering is detected. Independently resealed parent records can each contradict operator, date, boot or instrument metadata. The sample A01 failure also permits a child I07 first-pass declaration. | Apply the same identity and chronology checks at every ancestor, allowing genuinely unperformed steps in partial runs. Reject each inconsistency. Preserve valid failures and traceable retries. Derive first-pass accounting from history and distinguish an independently voided equipment run from a unit failure. |
| V2 · `qa_probe.py` | A new serial can reuse the representative's MAC, boots and evidence. A changed DMM also passes. A Dec 16 unit passes with Dec 15 power-probe expiry because the declared expiry is Jan 1. | In `routine.py`, validate a lot register of serials and MACs, detect replay of unit-specific evidence, and explicitly handle representative retest. Bind actual instrument identities and earliest applicable certificate expiry. Require a real second identity for the positive test. Reject reused evidence, changed DMM, expired or conflicting dates, and unsupported transfer to lot B. Retain independent A09 approval. |
| S1 and S4 · `date_check.py` | A signed synthetic allocation expiring on A+1 day fails for day 180 but passes if the caller changes delivery B to A+1 while the schedule still says month six. | Bind both requested dates to the approved purchase calendar. Check allocations, shelf life and pool availability through B. Accept an approved cadence change only when the schedule and quote agree. Reject stale labels and one-day coverage for the six-month plan. |

### Remaining evidence by action

| ID | Result and remaining decision |
|---|---|
| T2 | All eight GZ1/GG1 withdrawal cases, including loss and rollover, suppress the disputed data. PPS 4–5 disappears and 7–8 remains. The existing cut study keeps 11 supported joins and eight explicit unknowns. Keep those controls as T1 changes. |
| C1 | Station v4 preserves the 441-byte LF response and rejects a substituted 440-byte canonical copy. The paired pressure and invalid-flag checks pass. Demonstrate actual fixture contact, power cycle, release and readback. |
| Q1 | The host worker starts at 200 ms, enables at 839 ms, accesses at 864 ms, writes at 879 ms and syncs at 1,872 ms. The 639 and 25 ms intervals clear the guards after timing uncertainty. This does not measure vehicle recovery. Repeat under cold and restored load including failed attempts. |
| P1 | Settled U121 current models at 811.10 mA against 930 mA. At 816 µF renewed overlap it is 855.85 mA. The wider sensitivity case gives 890.35 mA. Prove 0 dBm operation, module plus BLE ≤240 mA, SD ≤180 mA, both efficiencies ≥80%, J401 empty, screen ≤0.90 A, and thermal limits together. Reject renewed charging during writes. |
| P2 | A provisional 3.28 V source floor gives 31.43 mV rising and 76.91 mV falling supervisor margins. Scope the rail, local sense relative to return, MR and reset. Demonstrate release within 180–420 ms with uncertainty and ≤5 mA settled branch through writes. |
| H1 | The F96 trial passes on all four contact points. R1403 has 32.54 µm reserve, only 7.54 µm above the strict 25 µm screen. Keeping every other assumption fixed requires total registration error below 27.54 µm. Show alignment to actual lands, contact resistance, force, wear and repeated seating on assembled samples before buying production tooling. |
| H2 | Keep the controlled KiCad 9 artwork. Obtain written disposition of the selected stack and tolerances, 708 narrow tracks, C532.2 at 0.149800 mm, common IMU mask opening, paste and fit. Keep alternate exports and the wider experiment separate. Require layer-specific USB coupon TDR at 81–99 Ω and assembled checks. The prior 100-section model contains 26 misses. |
| S2 | Default population reconciles to 356 SMT, 10 factory manual, one owner-installed U401 per board. Keep the exact split across the BOM, paste, placement, quote and inspection. Confirm factory acceptance of those ten manual positions and the actual enclosure fit. |
| V1 | Host suite and pinned checks passed. Preserve the source, binaries, station, decoder and current traveler as one revision. Promote these cases into the normal test suite with corrected expectations. Repeat image builds for firmware changes and regenerate only affected outputs. |

[JLCPCB's capability table](https://jlcpcb.com/capabilities/Capabilities?type=1) lists 0.15/0.15 mm for 2 oz multilayer traces and spacing. The narrow tracks alone do not justify a spin. Confirm the actual C532 geometry with CAM without rounding it up. The same table lists ±0.075 mm hole position tolerance. That is a different quantity from the F96 tip-to-land accuracy. Do not assume tooling holes alone guarantee it. The 75 µm trial in `fixture_registration.py` is a sensitivity check.

### Orderability at two 25-start lots per year

| Historical material estimate | Per start | Annual partial | Over $4,800 before missing charges |
|---|---:|---:|---:|
| Separate A and B | $109.15 | $5,457.59 | $657.59 |
| One 50-start pool | $97.30 | $4,864.84 | $64.84 |

The three alternate schedules include 169 rows each. All 507 remain unsigned. Each schedule has 41 unpriced materials, 13 unquoted services and 17 factory MPNs without a code covering 20 placements. These categories overlap. A missing code needs a confirmed purchasing route. It does not establish obsolescence. The historical 25-start shortages were C907, U101/U1103 and R1205. The pool also showed F101, R513/R523 and U152/U153 short. [TE lists RQ73C2A200KBTD as active](https://www.te.com/de/product-1-2176382-8.html). This establishes an identity and lifecycle lead only.

Obtain a current, lot-specific quote for the chosen process, allocations and manual work before approving spend. Compare complete cost per accepted unit including test, yield, owner labor, freight and rework. If a supplier rejects a geometry or cannot place a part, address that specific item and repeat the affected checks. Keep the first-article decision separate from the two production lots.

## Reproduce the independent checks

Use an unmodified, trusted checkout of the pinned commit on Linux with Python 3.12, a C++17 compiler, OpenSSL and the project's host dependencies. The synthetic qualification fixture uses December 2026 dates. Run with assertions enabled. From the extracted review directory run

```sh
python3 replay.py /path/to/gr86-cca-telemetry
```

The runner verifies the E9 manifest, copies inputs to temporary directories and runs project code, including synthetic signatures and negative fixtures. Its successful exit means it reproduced the observations on this version. Several PASS lines describe acceptance of bad evidence. See `results.txt` for the run and `diagnostics.txt` for negative-control output. `trial_time.py` is the only proposed decoder change and modifies a disposable copy only.

The separate full host transcript is `host-suite.txt`. The native reports are `drc.txt` and `erc.txt`. Reproduce on a disposable checkout with the board and matching project files together. Run from the E9 directory.

```sh
sha256sum -c SHA256SUMS
bash tools/test.sh
sha256sum -c SHA256SUMS
kicad-cli sch erc --severity-all -o /tmp/e96-erc.txt cad/GR86_Rev1.kicad_sch
kicad-cli pcb drc --refill-zones --severity-all --all-track-errors --schematic-parity -o /tmp/e96-drc.txt cad/GR86_Rev1.kicad_pcb
```

Review environment used Python 3.12.16, GCC 14.2.0, OpenSSL 3.5.10 and KiCad 10.0.8. File locations above are relative to E9 or this extracted review. No quote, order, branch update or release action was taken.
