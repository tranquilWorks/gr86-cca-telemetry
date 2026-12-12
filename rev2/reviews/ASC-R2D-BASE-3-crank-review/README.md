# BASE-3 follow-up · crank acceptance and recovery review

**Allow a recording gap and one clean reboot during cranking.** For the H2 logger, uninterrupted operation through starter engagement is unnecessary. Keep the [instrumented control](../ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/README.md) for the first measurement. Do not add ride-through hardware just to fill that gap. Hold production until an assembled unit demonstrates automatic recovery and the sourcing and factory gates close.

Reviewed [9cb5afe](https://github.com/tranquilWorks/gr86-cca-telemetry/commit/9cb5afeb1d37c8102bb48aebe7b24386af2f24e1), PCB SHA-256 `0d8e5f676846cfb9301099ec459a6f382ae98212f143487818d11fd61c585e8d`. The new U123 footprint and procurement fields are in the factory package. The electrical power circuit remains BASE-3. The higher cutoff and restart memory are model proposals only.

## What matters for release

1. **FA16, FA23 and FA24 together.** With the real card seated and recording, run the actual H2 loom through a normal start, a slow return, a marginal dwell, repeated starts and an ignition feed that drops out. Include cold and hot losses, both specified loads, actual boot/recording current and the 0.25 Ω loop. Capture battery, ignition, U121 VIN and EN, TP122, PG, 3V3, U202 reset, ESP_EN and SD power. Measure the achieved stimulus, actual supply current during reset, time to first valid record and time to sustained logging. Avoid USB or fixture backfeed. Retain FA26 limits while regulating and the separate protected-feed 8.00 V start and 6.50 V stop.
2. **Accept a clean stop.** No useful samples are required while power is unavailable. Keep the one-transition and stable-dwell checks for a monotonic dip. Distinguish regulator cycling, processor resets and interrupted records. Verify protection, component stress and temperatures through repeated events. A hold that causes continuing regulator oscillation remains an electrical finding even if the processor stays reset.
3. **Require automatic return.** Once power and ignition are stable in the supported range, require one clean startup, valid rails and continuing records without another key cycle, card removal, phone or manual intervention. Hash and decode a previously closed recording before and after. Check the valid prefix of the interrupted recording under FA16, document any lost tail, then require a new synchronized header, unique CAN witness and subsequent increasing records. If power never dropped, continuing the active session is fine. A recovered voltage alone cannot show this.
4. **Use FA30 to capture the actual crank and replay it on the bench.** No change to the specified normal operating range, input resistance or current is implied. The 12 V test endpoint below is a synthetic stimulus. Establish any new minimum battery or maximum restart time separately. No fabricated board or vehicle data were available in this review.

## What I verified

I reran the shipped 48 dynamic events in ngspice. All fields agreed. For the actual control design, the three 13.5 → 6.5 → 13.5 V crank models each shut down once and restarted once. The 3,234 saved control boundary cases still include 295 failed criteria, all with ultimate modeled recovery. These deliberately targeted samples do not estimate field probability. The finer input-loss sweeps supersede my earlier 22-point trials. Reducing the modeled series resistance alone can move the unstable region to a different voltage.

[72 new return profiles](return-sweep.csv) use the submitted averaged front end, an initial 12 V supply, a 1 ms fall to 6.5 V and recovery beginning 120 ms after the fall starts. Each of the three designs gets 24 cases. All 72 returned to simulated regulation at 12 V. Results below are **U121 enable transitions**, with no inference of processor resets or damage.

| Recovery after the dip | Factory control | Interpretation |
| --- | --- | --- |
| 1 ms or 100 ms directly to 12 V | 8/8 clean | A direct recovery did not reproduce the issue. |
| 80 ms at 8.260 V, then 12 V | 4/8 clean | With ignition held, 0.99 A and 0.25 Ω, the stress and R135 +1% cases cycle. At the finer 1.25 µs step there are 115 and 61 return edges respectively. Both ultimately regulate. |
| Same 8.260 V pause, ignition off until 12 V | 4/4 clean | Capture what the car actually supplies to the ignition input. |
| 80 ms at 11 V, then 12 V | 4/4 clean | The combined trial stayed off at 11 V in two corners before starting at 12 V. |

[Load sensitivity](boot-load.csv) is important. With the 8.260 V pause, the two failing corners cycled at 0.99 A demand. All 14 repeats at the seven lower demands from 0.15 through 0.95 A were clean at that particular plateau. Other battery levels can still fail. Keep 0.99 A on the fixture. Measure what is drawn during reset before concluding the logger itself repeatedly reboots. U202 CT is pulled to 3V3 via R204, 100 kΩ. [TI TPS3808E-Q1 §8.3.2 and timing table](https://www.ti.com/lit/ds/symlink/tps3808e-q1.pdf) give a nominal 300 ms release delay, 180–420 ms for CT high. A full reset may keep the MCU held through the entire 80 ms step. The averaged model does not simulate this behavior or the SD card. The firmware [starts a new recording on successful mount](../../../firmware/rev1/cca_telemetry/src/recording/recorder.cpp). Persistent failures can leave it waiting for card removal, so test the seated card on hardware.

## Choosing the next circuit

- Test the control first. If the physical board cycles under the supported conditions, evaluate the restart-memory proposal alongside the combined trial. Each passed 24/24 new returns. The two saved restart-memory failures at 8.317 V were single late shutdowns. [12 repeat cases](late-stop.csv) reproduce the late edge in the original window and show a stable stop in the longer dwell. Retain the original failures and check delayed cutoff under load. An actual latch needs defined cold start, supply collapse, key reset and quiescent current behavior.
- The combined proposal has stronger broad coverage, including 3,408/3,408 saved boundary cases. Across its 72 rising brackets, full-H2 rearm ranged from about 10.83 to **11.22 V battery**. The falling brackets range from about 9.99 to 10.51 V. Accepting an interruption during crank does not by itself approve losing logging during ordinary low-voltage operation. Keep the upper rearm corner visible.
- Verification passed for the six archive manifests, KiCad 10.0.8 ERC, DRC and parity, 276 CAM nets, 799 plated barrels and all 315 factory placements. U401 remains the only owner-fit part. All six service host suites passed, including the nine factory-recovery tests. All 35 physical traveler rows remain untested. Resolve U101, R1404, the unallocated R125 candidate and the two precision-resistor quotes before an article order. The snapshot has five short and twenty unknown lines for 25, with no confirmed allocations. Retain the stack and DFM checks.

## Test-station correction

The supplied FA24 reducer accepts a synthetic 1.90 V dropout lasting 13 samples in the recovered 3.3 V rail, even with a healthy 5 V reading. [Reproducer](test_reducer_gap.py) and [tested patch](rail-check.patch) are included. The patch uses the project's 3.0–3.6 V downstream window with an independent expanded uncertainty in volts, checks the on-state hold and recovered window, and permits collapse while off. The patch leaves the factory ZIP untouched. Also verify battery and load against the commanded test and inspect the raw reset timing. Run FA16 alongside the station's closed-session and new-marker checks.

[Reproduction and patch instructions](REPLAY.md) · [Control traveler](../ASC-R2D-U121-E4-native/base-logger/base-3-follow-up/first-article.csv)
