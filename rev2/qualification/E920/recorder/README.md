# E9.20 recorder recovery · HOLD

These are deterministic host injections. Neither production lot has physical qualification.

[Worker](../firmware-source/firmware/rev1/cca_telemetry/src/recording/recorder.cpp) · [Socket gate](../firmware-source/firmware/rev1/cca_telemetry/src/recording/media_gate.h) · [Generation and status tests](recovery.py) · [Fault injections](dropouts.py)

## What changes for the driver

The loss warning now includes events rejected while offline after the first recording admission, queue overflow, abandoned entries and complete batches still unconfirmed when a session ends. Each group contributes its actual record count. The 32-bit wire and heartbeat counters wrap together. The dashboard retains its warning on the same boot through remount or link expiry and reconnect. A new boot clears its previous state. Ordinary traffic before the first admission stays in the diagnostic offline count only.

The original boot timestamp stays in `SD start us`. The new `SD session generation=2 first_data_sync_us=3540000` example refers to the active mount in the gap test. A new mount receives no sync credit from its predecessor. The session clock uses 64-bit microseconds. No active generation yields two zeros. A live generation awaiting telemetry sync has a nonzero generation and a zero stamp. Header synchronization never establishes data readiness. The station requires the successful attempt, summary, active generation, file identity and actual first data sync to agree during startup. A saturated boot stamp or a PG invalidation precludes offline acceptance.

### Independent reproductions converted to regressions

Run these from E920 with assertions enabled. Each worker uses a private temporary directory, host files and simulated time. A normal run compares regenerated rows with the retained results. Use `--write` only to update reviewed candidate results.

~~~bash
python3 -B recorder/dropouts.py
python3 -B recorder/recovery.py
python3 -B recorder/rollover.py
python3 -B recorder/continuity.py
python3 -B recorder/retirement.py
python3 -B firmware-source/firmware/rev1/tests/test_storage_worker.py
bash firmware-source/firmware/rev1/check.sh
bash ../E9/display/test.sh
~~~

In the [39 recovery cases](recovery-HOLD.csv) the harness omits the synthetic stale entry used in the separate dropout suite. The [compiled checks](recovery.cpp) use the actual acquisition path, logger status, wired encoder and decoder, dashboard state machine, sketch heartbeat packing and BLE payload decoder. The radio itself is simulated.

| Challenge | Observed result |
| --- | --- |
| PG alone or contact alone at worker 2,010–2,090 ms | File one ends at 49. File two starts at 58. Both paths report exactly eight losses. Boot first sync 1.970 s. Session 2 first sync 3.540 s. |
| Seven CAN FD records, three fix records and one single | Eleven lost records. The same eleven before first recording produce no warning. |
| Sequence and loss counter rollover | File continuity checked modulo 2³². A previously observed loss stays latched across a zero count. |
| Power cut after writes or inside sync | Fifty unconfirmed records and zero first-attempt sync credit. A readable tail can survive. Only later recovery can determine its contents. |
| Persistent mount failure with and without PG pulses | Exactly one 20 MHz and one 10 MHz attempt. No third attempt while seated. |
| EIO, full card, or EIO followed by PG loss during close | One attempt and a terminal fault. An 18 ms contact bounce cannot refresh a spent budget. |
| ETIMEDOUT or EAGAIN | One seated retry at 10 MHz after a fresh 500 ms backoff. Persistent failure locks out. Sustained removal and reinsertion restore the normal 20 MHz ceiling. |

The additional 12 contact challenges inject 19 and 31 ms openings during backoff, detect and powered warm-up after failed initialization or a mounted timeout. In every case the actual worker keeps 10 MHz and the spent retry. The staged inspector also replays a compiled timeout and 19 ms detect interruption. A forged 20 MHz restoration previously matched the inspector state. The corrected inspector retains contact HOLD and rejects that claim.

The one-shot budget covers a continuous MCU boot. A real reboot starts a new boot identity. A fresh contact requires 30 ms observed open plus the 2 ms timer guard. Reinsertion separately requires the 150 ms off interval, stable power and 30 ms closed qualification. ISR delivery and the contact channel's real bounce remain physical gates.

**Reconnect limit.** [STATUS](../firmware-source/firmware/rev1/protocol/README.md#status-20-bytes-bbhiiii) and the [BLE decoder](../firmware-source/firmware/rev1/protocol/rev1_codec.py) carry a per-boot unsigned 32-bit count. No extra status bit or BLE padding byte is legal in this protocol. A listener that has seen a nonzero count keeps the warning on this boot. A fresh receiver, or one that missed all nonzero samples, cannot distinguish no earlier loss from exactly 2³² lost records or any integer multiple. This can last until the next loss. Treat a zero at reconnect as unknown history. Keep the raw session files and count sequence gaps across consecutive families on the same boot.

[Three host replays](rollover-HOLD.csv) seed earlier counts around wrap, lose eight real events and reopen. The wired retained listener continues to warn at all three endpoints. A new wired receiver and a new five-fragment BLE reader can detect the two nonzero endpoints. At exact wrap, a fresh listener sees zero while adjacent recovered files still expose the missing eight sequence numbers between 4,294,967,292 and 5. The [test](rollover.py) also rejects each undefined health bit and each modified spare byte.

For continuous loss, one counter wrap takes 2³² divided by the lost records per second. [Classical CAN](https://www.can-cia.org/can-knowledge/can-cc) at 500 kbit/s with ideal 47-bit empty frames and intermission gives about 112.15 h. Three seven-record CAN2 groups per millisecond give 56.81 h. Combining both with 2,000 ADC, 442 IMU, 50 GNSS, one PPS, 300 oil and two diagnostic records each second gives 34.65 h. A deliberate overcount at 1,000 passes/s adds 96 CAN1, 21 CAN2, 13 flex, four IMU, 12 ADC, 96 oil or calibration and one PPS record per pass, plus two diagnostics per second and five records for each hypothetical eight-byte GNSS sentence at 115,200 bit/s 8N1. The resulting 250,202 records/s gives 4.77 h. These sensitivities combine incompatible traffic, omit operator actions and assume continuous loss. They establish neither achievable throughput nor a guaranteed warning interval.

## Independent continuous-traffic challenge

The worker could sync a sector ending after the header of a seven-record CAN FD event. That first record looked durable even though the file reader had to discard it after power loss. This escaped a check based only on individual sequence numbers.

The [restoration check](prior.py) first reconstructs source ID `250d2469375a2f16` using the [worker and gate patch](pre-retirement.patch). The [earlier control](pre-group-commit-control.patch) then restores the recorder before grouped commits in the same disposable tree. [The test](continuity.py) checks the exact prior worker hash and full GR1 source identity before compiling. It needs the standard patch utility. The [prior results](continuity-control-HOLD.csv) retain all 16 split prefixes among 160 runs. The [candidate results](continuity-HOLD.csv) retain zero in the same 160 runs. Sector-aligned writes remain available. When the sync timer expires after a split write, the worker drains the current group and writes its remaining records before declaring a durable prefix. The count for an interrupted group spans prior unconfirmed writes, a failed or pending batch and the remaining queue. CAN FD, oil calibration, oil calculations and provisional GPS groups each keep one commit boundary. A provisional fix still requires its later disposition.

The [producer](continuity.cpp) runs through insertion, every withdrawal, socket discharge and remount, with no fabricated queue entries. It crosses record-sequence rollover and independently aligns microsecond or millisecond rollover with 20 interruption times, both PG and card-only edges and both continuous and full-queue traffic. The ordinary 256-entry fallback queue reaches real capacity under the added burst. The two complete committed prefixes must retain only ordered original sequences, with no duplication, and the count difference must equal both wired and BLE loss reports. The maximum simulated interval from signal return to the replacement session's first durable telemetry sync is 1,338 ms. No card latency guarantee follows.

For each version, 1,160 calls to the actual file reader compare recovered bytes with independently located complete boundaries. Include the last successful sync, all bytes still readable on the host, cuts following a successful write before the next sync, partial records, partial groups and corrupted tails. A physical medium can lose pending writes. A readable tail may recover additional events. The warning conservatively counts everything still unconfirmed at the time of interruption. Exercise the same cases on authorized media and check prior files after each power cut.

The [host BLE decoder](../firmware-source/firmware/rev1/protocol/rev1_codec.py) ages all five fragments from the first observed packet. A delayed final fragment cannot leave an additional 800 ms of false freshness. The [clock tests](../firmware-source/firmware/rev1/tests/test_heartbeat.py) also refuse time regressions, age the three fields conservatively, exercise sequence rollover and expire a partial or stale beat. Account for the separate upstream radio delay on physical equipment.

## Interruptions, terminal errors and in-flight submissions

The [race tests](retirement.py) run the [worker harness](retirement.cpp) with a Linux C++17 compiler, pthreads and undefined-behavior checks. They deliberately pause the producer or a GPIO reader on another thread. Each of the 176 test points has a [prior result](retirement-control-HOLD.csv) and a [candidate result](retirement-HOLD.csv). The fixture verifies the older file stays unchanged and checks the second session’s confirmed writes when recovery succeeds. Each candidate case finishes with an empty queue and with losses equal to attempts minus confirmed writes. Check the independent wired and five-fragment BLE paths too.

* In 16 cases an EIO or full-card result came back with power and contact still valid. A later edge during latency measurement used to trigger another mount. The worker now retains that error through teardown. A hard close also takes precedence over a preceding timeout in eight paired cases. Sixteen timeout or EAGAIN cases still permit just one slow retry. Ten real in-call interruptions still recover automatically, and eight removals during retry prove the separate contact qualification path.
* Four stale GPIO observations used to disarm the next session, causing three mounts for one withdrawal. A reader can revoke only the lease it sampled. Each test now mounts twice and confirms both sets of 50 records.
* The producer now publishes its target generation, rechecks admission, then finishes the group with nonblocking sends. The worker closes admission and isolates the socket before waiting for the announced sender and draining the last entries. In 76 terminal or held-withdrawal cases the earlier worker left one to eight records stranded. For the largest case, only 14 of 22 losses were visible. All 22 now count. Another 38 controls allow a remount and verify that the next session writes 50 records with no stale entries.

These pauses force particular interleavings. They cannot establish worst-case FreeRTOS scheduling or cover electrical events invisible to both the GPIO reads and interrupts. On hardware retain PG and card-detect edges on either side of each error return, verify contact qualification, and compare the actual recording, queue, display and BLE counters after each withdrawal.

## Startup and shutdown

GPIO48 falling and GPIO10 rising invalidate the worker lease. GPIO42 controls the socket, with GPIO39/38/41 for CLK/CMD/DAT0. A withdrawn lease blocks new commands and prevents a returned transaction from establishing sync. Teardown isolates the socket and inhibits implicit FAT traffic. A second check cannot retract a command already issued. Neither the last check-to-command race nor card-internal busy time is bounded by these software tests.

The [ESP-IDF 5.5.2 initialization sequence](https://github.com/espressif/esp-idf/blob/v5.5.2/components/sdmmc/sdmmc_init.c#L48-L72) can request CMD52 before CMD0. The [S3 transaction driver](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_sdmmc/src/sdmmc_transaction.c#L233-L245) asserts the controller initialization sequence for CMD0. On the first transaction of **each** mount the candidate sets and reads back 320 kHz, issues CMD0 with its 80-clock preamble, then forwards the driver request only on success. A clock error, command failure or response error poisons that attempt even if a higher layer ignores the first failure. The 100 ms request timeout sets no physical shutdown guarantee. Initialization still requires bench confirmation at J801.

### SD clock controls

The [pinned IDF divider calculation](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_sdmmc/src/sdmmc_host.c#L205-L272) divides the PLL clock before the output delay, then divides again for the socket. The original low-frequency path uses a host divider of two at both 320 and 10,000 kHz. A [quarter-period output shift](https://www.synopsys.com/dw/dwtb.php?a=mobile_storage_timing) would then provide only 3.125 ns before skew. Check the [S3 registers](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=1309) and actual pad timing. This sensitivity is insufficient against a 5 ns card hold requirement.

| Operation | PLL divider H | Card divider D | Socket kHz | Nominal 90° shift at host |
|---|---:|---:|---:|---:|
| Early slot setup, IDF request 400 kHz | 10 | 25 | 320 | 15.625 ns |
| Identification, including first CMD0 | 10 | 25 | 320 | 15.625 ns |
| First transfer rate | 8 | 0 | 20,000 | 12.5 ns |
| One slower retry | 16 | 0 | 10,000 | 25 ns |

The [divider override](../firmware-source/firmware/rev1/cca_telemetry/src/recording/sd_dividers.h) uses the original source selection, two-stage control and exact transaction rates. D = 0 bypasses the second stage. Otherwise it divides by 2D. The stock 400 kHz initial slot request had no positive oscillator allowance. The shim changes that exact H10/D20 result to H10/D25 before [IDF programs the slot](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_sdmmc/src/sdmmc_host.c#L762-L781). Early pulses now target 320 kHz. The callback checks the actual setup registers and driver readback before explicitly programming 320 kHz and checking it again. The driver's [40,000-cycle initial data timeout](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_sdmmc/src/sdmmc_host.c#L313-L338) would last 125 ms in this command-free interval. Before CMD0 the explicit request restores 32,000 cycles and the correct cached single-slot frequency. No command gets a longer deadline. Early slot pulses and physical phase remain separate scope gates. Each clock change is followed by checks of PLL selection, phase, duty, both dividers, active slot and driver rate. The transaction callback checks the register pattern before and after each forwarded command. A rate-equivalent old divider pair still fails. Power and contact faults still invalidate the lease. The separate failed probe state blocks further commands on a clock fault while retaining the existing terminal failure policy.

The [41 fault and startup controls](worker-cases-HOLD.csv) and [ordered traces](worker-trace-HOLD.csv) exercise pulse, chatter, initialization, failed probe, ordinary transfer, write, sync, close, retry, reuse of old files and reboot cases. The new cases inject a live setup edge and reject a stock 400 kHz setup, wrong phase, source, slot and both rate-readback faults before any command. Zero interval fields denote no sustained low or a callback injection. In this adapter normal enable occurs at worker 639 ms and access at 754 ms. The latest recovered boot sync is 3.290 s. The [station fixture](../images/worker.csv) separately models a 1 ms task tick uncertainty, 1 ms enumeration interval and 200 ms boot offset. Its enable, first access, mount and data sync are 839, 953, 954 and 1,962 ms. These are synthetic cases with different queue timing. Both preserve the programmed 110 ms minimum. The clean station case uses a first 1 ms producer wait. Its superseded stale-queue injection yields the same seven timing values and now fails independently on abandoned data. The legacy non-E9 host profile, without the fractional-tick or bus adjustment, prints 954 ms access and 970 ms write. Its timing row cannot replace the compiled E9 row.

## Before physical acceptance

Capture F1, upstream warning, PG, power and contact edges, GPIO42, J801 supply and the full bus including activity before the first callback. Verify the 0.5 V to stable ramp independently of enable to 90%, continuous valid supply for at least 20 ms before access, the initial 74 full clock periods with CMD high and CMD0 first. Require real discharge, no rebound and no backfeed. Repeat at both transfer ceilings and all supported media and temperature corners. Use the per-access `bus.socket` capture schema in `tools/sd_forms.py` and independent time checks in `tools/sd_timing.py`.

Measure interrupt masking, last command, active and pending transactions, busy duration, partial power and actual inhibit behavior. Verify the two independent five-second deadlines from the applicable F1 crossing for BLE and first durable telemetry, including retries and uncertainty. Preserve old files and calibration, test interrupted families and demonstrate automatic recovery with a timestamped gap. A missing time anchor leaves the interval unknown. Complete candidate station binding, independent review and the physical inspection sequence before crediting any hardware result.
