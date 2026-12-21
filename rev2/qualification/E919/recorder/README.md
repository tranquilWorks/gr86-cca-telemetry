# Recorder power-loss verification • HOLD

[Worker](../firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) · [Media gate](../firmware-source/firmware/rev1/cca_telemetry/src/recording/media_gate.h) · [Host injections](dropouts.py) · [Case summary](worker-cases-HOLD.csv) · [Ordered events](worker-trace-HOLD.csv) · [Pin map](../auxiliary/logger-pins-HOLD.csv)

GPIO48 monitors CORE_GOOD_MCU through R510. GPIO42 enables the socket, GPIO10 senses insertion and GPIO39/38/41 carry CLK/CMD/DAT0. The [sketch](../firmware-source/firmware/rev1/cca_telemetry/cca_telemetry.ino) isolates the socket before BLE and starts the worker after BLE initialization. Installation of both interrupt handlers must succeed. Falling PG and rising detect increment separate counters. A worker snapshots them before each 30 ms contact and rail dwell. Any observed low or changed counter blocks access, even after the level has recovered. This includes the fresh 20 ms PG requirement. Socket settling and the 150 ms off interval have independent monotonic deadlines with 2 ms guards. Actual discharge and signal integrity still require measurement.

The producer tags groups by mount. Work from prior mounts cannot enter new files. The E9 target mounts FAT without formatting and wraps the IDF SDMMC host transaction callback. The callback checks eligibility before and after commands, including retries inside a filesystem call. The worker checks write, partial write, sync and generation boundaries. On observed invalidity, pins return to inputs and socket power goes low. Closing and unmounting can reclaim resources, but the invalid transaction gate refuses another command. An interrupted sync gets no durability credit. A new family starts with a new header and calibration snapshots. Preserve broken tails and show gaps between families using the [global timeline checks](../tools/gap_test.py). A missing anchor leaves gap duration unknown.

## What the host test establishes

Run `python3 -B recorder/dropouts.py` from E919. It compiles the actual GR86_E9 worker with the source ID from its manifest and instruments the existing host adapter. Each test runs in an external directory with real host files, simulated time, and no connected device. The healthy [station fixture](../images/worker.csv) has a 200 ms synthetic boot offset. It starts access 95 ms after enable and reports sync at boot time 1.942 s. The fault fixture uses a different sample cadence and reaches 1.951 s on its healthy run. These are file sync returns in the simulator.

| GPIO48 low relative to worker entry | Observed response in ms from worker entry |
|---|---|
| 630–700 | No enable until 739. Access starts at 834. |
| 640–655 | Initial enable 639. Aborted ramp. Re-enable 831, first access 926. |
| 800–940 with an initial mount failure | First mount 734. Retry enable 976, next mount 1,071. |
| 1,600–1,800 | Old generation loses sync eligibility. New enable 1,836 and access 1,931. Data sync returns at boot time 3.148 s. |

The 13 cases also cover a 1 ms pulse between polls, chatter, interrupt during a host transaction, write or sync, a detect edge, exhausted initialization retries, and a fresh process reusing the earlier files with a different boot ID. The tick wraps on each run. In cases with injected edges and no sustained low, the zero interval fields indicate event-driven injection. The trace distinguishes sync requests from the first credited sync. Retry exhaustion correctly ends in an error. Existing files remain byte-identical across the reboot control.

## What still requires a board

The adapter supplies ideal interrupt delivery. An ISR increments a counter, it cannot retract an issued command. Neither the minimum captured pulse width nor the worst interval from electrical warning through the last command is measured here. A busy SD transaction, the final check-to-command interval, cache-disabled time, PG delay, contact bounce and clamp injection all matter. Test at 20 and 10 MHz with the actual card. [Warning and isolation studies](../auxiliary/README.md#warning-and-shutdown-limits) show why PG may arrive too late even at zero software latency. Resolve an upstream indication or independent interlock if needed before routing. Bound both BLE and the first durable telemetry sync independently from the applicable F1 crossing, including retries and measurement uncertainty, to five seconds each. Prove old files, calibration, autonomous recovery and timestamped gaps using the [acceptance procedure](../bench/first-article/ATP.md).
