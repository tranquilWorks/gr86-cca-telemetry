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
python3 -B firmware-source/firmware/rev1/tests/test_storage_worker.py
bash firmware-source/firmware/rev1/check.sh
bash ../E9/display/test.sh
~~~

In the [27 recovery cases](recovery-HOLD.csv) the harness omits the synthetic stale entry used in the separate dropout suite. The [compiled checks](recovery.cpp) use the actual acquisition path, logger status, wired encoder and decoder, dashboard state machine, sketch heartbeat packing and BLE payload decoder. The radio itself is simulated.

| Challenge | Observed result |
| --- | --- |
| PG alone or contact alone at worker 2,010–2,090 ms | File one ends at 49. File two starts at 58. Both paths report exactly eight losses. Boot first sync 1.970 s. Session 2 first sync 3.540 s. |
| Seven CAN FD records, three fix records and one single | Eleven lost records. The same eleven before first recording produce no warning. |
| Sequence and loss counter rollover | File continuity checked modulo 2³². A previously observed loss stays latched across a zero count. |
| Power cut after writes or inside sync | Fifty unconfirmed records and zero first-attempt sync credit. A readable tail can survive. Only later recovery can determine its contents. |
| Persistent mount failure with and without PG pulses | Exactly one 20 MHz and one 10 MHz attempt. No third attempt while seated. |
| EIO, full card, or EIO followed by PG loss during close | One attempt and a terminal fault. An 18 ms contact bounce cannot refresh a spent budget. |
| ETIMEDOUT or EAGAIN | One seated retry at 10 MHz after a fresh 500 ms backoff. Persistent failure locks out. Sustained removal and reinsertion restore the normal 20 MHz ceiling. |

The one-shot budget covers a continuous MCU boot. A real reboot starts a new boot identity. A fresh contact requires 30 ms observed open plus the 2 ms timer guard. Reinsertion separately requires the 150 ms off interval, stable power and 30 ms closed qualification. ISR delivery and the contact channel's real bounce remain physical gates.

## Startup and shutdown

GPIO48 falling and GPIO10 rising invalidate the worker lease. GPIO42 controls the socket, with GPIO39/38/41 for CLK/CMD/DAT0. A withdrawn lease blocks new commands and prevents a returned transaction from establishing sync. Teardown isolates the socket and inhibits implicit FAT traffic. A second check cannot retract a command already issued. Neither the last check-to-command race nor card-internal busy time is bounded by these software tests.

The [ESP-IDF 5.5.2 initialization sequence](https://github.com/espressif/esp-idf/blob/v5.5.2/components/sdmmc/sdmmc_init.c#L48-L72) can request CMD52 before CMD0. The [S3 transaction driver](https://github.com/espressif/esp-idf/blob/v5.5.2/components/esp_driver_sdmmc/src/sdmmc_transaction.c#L233-L245) asserts the controller initialization sequence for CMD0. On the first transaction of **each** mount the candidate sets and reads back 320 kHz, issues CMD0 with its 80-clock preamble, then forwards the driver request only on success. A clock error, command failure or response error poisons that attempt even if a higher layer ignores the first failure. The 100 ms request timeout sets no physical shutdown guarantee. Initialization still requires bench confirmation at J801.

The [18 fault and startup controls](worker-cases-HOLD.csv) and [ordered traces](worker-trace-HOLD.csv) exercise pulse, chatter, initialization, failed probe, ordinary transfer, write, sync, close, retry, reuse of old files and reboot cases. Zero interval fields denote no sustained low or a callback injection. In this adapter normal enable occurs at worker 639 ms and access at 754 ms. The latest recovered boot sync is 3.290 s. The [station fixture](../images/worker.csv) separately models a 1 ms task tick uncertainty, 1 ms enumeration interval and 200 ms boot offset. Its enable, first access, mount and data sync are 839, 953, 954 and 1,962 ms. These are synthetic cases with different queue timing. Both preserve the programmed 110 ms minimum.

## Before physical acceptance

Capture F1, upstream warning, PG, power and contact edges, GPIO42, J801 supply and the full bus including activity before the first callback. Verify the 0.5 V to stable ramp independently of enable to 90%, continuous valid supply for at least 20 ms before access, the initial 74 full clock periods with CMD high and CMD0 first. Require real discharge, no rebound and no backfeed. Repeat at both transfer ceilings and all supported media and temperature corners. Use the per-access `bus.socket` capture schema in `tools/sd_forms.py` and independent time checks in `tools/sd_timing.py`.

Measure interrupt masking, last command, active and pending transactions, busy duration, partial power and actual inhibit behavior. Verify the two independent five-second deadlines from the applicable F1 crossing for BLE and first durable telemetry, including retries and uncertainty. Preserve old files and calibration, test interrupted families and demonstrate automatic recovery with a timestamped gap. A missing time anchor leaves the interval unknown. Complete candidate station binding, independent review and the physical inspection sequence before crediting any hardware result.
