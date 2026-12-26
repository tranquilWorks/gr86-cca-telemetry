> **E9 profile 7** introduces GB1 boot metadata, grouped oil records, USB file reads, recording status and automatic display startup. See the E9 SOFTWARE.md for overrides to these historical protocol notes.

# Rev1 logger wire protocol reference

The C header lives in [the sketch](../cca_telemetry/src/protocol/rev1_wire.h). Run the checks from `firmware/rev1/`. The following reference was supplied in November.

This folder freezes a small **version 1 host/reference protocol**, shared by a wired dash, an ESP32-P4 host, and an SBC/PC. It contains a Python 3.8+ standard-library codec, matching packed C11/C++11 definitions, fixed golden vectors, and a test script. It does **not** implement ESP32 firmware, a USB driver, UART timing, a display renderer, file storage, or a RaceChrono BLE stack.

## Files and quick check

| File | Purpose |
|---|---|
| `rev1_codec.py` | COBS framing, IEEE CRC32, bounded incremental decoding, payload codecs, command validation |
| `rev1_wire.h` | Constants, enums, packed layouts, size assertions, little-endian accessors, independent CRC implementation |
| `golden_vectors.json` | Fixed HELLO and sample-batch packets in decoded and complete wire form |
| `test_protocol.py` | Standard-library tests; also compiles/runs a C layout/CRC check when `cc`, `gcc`, or `clang` is available |

Run from the extracted package root:

```sh
python3 protocol/test_protocol.py
```

No package installation is required. A missing C compiler skips only the C check. Passing these tests verifies the reference formats and parser, not physical hardware or firmware integration.

## Electrical transport contract

### DISPLAY: six-position Micro-Fit 3.0, four conductors used

The current connector selection is **43025-0600 housing**, **43045-0602 right-angle PCB header**, and the user's **43030-0003 female contacts**. The header/contact combination uses 0.762 µm gold mating surfaces. The two unused positions remain unconnected. Four-position connectors remain reserved for identical analog input connections; they are not compatible display connections. Primary manufacturer pages: [housing](https://www.molex.com/en-us/products/part-detail/43025-0600), [header](https://www.molex.com/en-us/products/part-detail/430450602), [contacts](https://www.molex.com/en-us/products/part-detail/430300003).

| Proposed cavity | Signal | Meaning |
|---|---|---|
| 1 | VDISPLAY | Separately protected, switched vehicle-power branch; not regulated 5 V |
| 2 | GND | Display power return and RS-485 reference |
| 3 | A | THVD2410 non-inverting bus terminal |
| 4 | B | THVD2410 inverting bus terminal |
| 5 | NC | No connection; do not use as a hidden auxiliary supply |
| 6 | NC | No connection |

Confirm the cavity numbers against the actual mating-face drawing before releasing the harness. This table is not a mirrored PCB view. The display requires local power conversion. Preserve the separate branch-current/clamp review in `../../rev1_display_expansion_review.md`; this protocol does not increase the logger's existing 5 V power budget.

RS-485 is **250,000 baud, 8 data bits, no parity, one stop bit**, half duplex, point to point, with suitable twisted-pair cable and termination at its two endpoints. The logger controls the schedule. Private RS-485 wires do not connect to OEM CAN/J1962 diagnostic wiring. CAN2 remains reserved for a separate kit/bus.

### USB

Use the same complete frames over USB CDC ACM. USB packet boundaries have no significance. The logger is a self-powered USB device; a P4/SBC/PC is the host. Host VBUS is sensed but does not power the logger in the baseline design, and the logger must not source VBUS. The P4/SBC requires its own power budget. USB supplies no acquisition time synchronization by itself.

## Frame layout

Every wire frame is:

```text
COBS(header || payload || crc32_le) || 0x00
```

All multibyte fields use little endian. The **20-byte header** is equivalent to Python `struct.Struct('<HBBHHIQ')`:

| Offset | Bytes | Field | Definition |
|---:|---:|---|---|
| 0 | 2 | magic | `0x8653`, appearing on the wire as `53 86` before COBS |
| 2 | 1 | version | `1` |
| 3 | 1 | type | Message type below |
| 4 | 2 | payload_len | 0–256 bytes |
| 6 | 2 | flags | `0x0001` RESPONSE; `0x0002` REQUEST_REPLY; other bits zero |
| 8 | 4 | sequence | Sender/transport sequence number, increment modulo 2³² for each frame |
| 12 | 8 | mono_us | Sender monotonic microseconds; telemetry uses the logger's boot timebase |
| 20 | variable | payload | At most 256 bytes |
| 20 + payload_len | 4 | crc32 | IEEE CRC32 of the unencoded header and payload, stored little endian |

CRC is **CRC-32/ISO-HDLC (IEEE)**: polynomial `0x04C11DB7`, reflected implementation polynomial `0xEDB88320`, initial register `0xFFFFFFFF`, reflected input/output, final XOR `0xFFFFFFFF`. It equals `zlib.crc32(header + payload) & 0xFFFFFFFF`. The check value for ASCII `123456789` is `0xCBF43926`. It is **not CRC-32C**.

Maximum sizes are 280 decoded bytes, 282 COBS-encoded bytes, and **283 bytes including the delimiter**. Empty delimiters are ignored. A receiver discards an oversized packet through the next delimiter, then resumes parsing. A CRC error, unsupported version/type/flags, invalid length or malformed COBS packet is rejected. Transport validation does not replace typed payload validation.

The sender timestamp on a client COMMAND belongs to the client, not the logger; a client without a meaningful local clock may use zero. The logger must not subtract a client timestamp from its own clock. All sample ages refer to the logger timestamp in that same frame. This version does not convey a GNSS UTC-to-monotonic clock mapping.

Flags describe request/response intent, **not permission to drive RS-485**. Only the POLL command opens a display reply window. Normal telemetry flags are zero. ACKs and solicited STATUS/CATALOG replies use RESPONSE. COMMANDs expecting a result use REQUEST_REPLY.

| Type | Value | Payload |
|---|---:|---|
| HELLO | `0x01` | Boot and schema identity |
| CHANNEL_CATALOG | `0x02` | Paginated units/source metadata |
| SAMPLE_BATCH | `0x03` | Decoded channel values with validity and age |
| STATUS | `0x04` | Logger/SD health and drop counters |
| MONITOR_LAP | `0x05` | RaceChrono-derived lap fields |
| COMMAND | `0x20` | Bounded, enumerated request |
| ACK | `0x21` | Request result and optional bounded data |

## Payloads

### HELLO: 16 bytes, `<QIHH`

`boot_id:u64`, `schema_id:u32`, `schema_revision:u16`, `capabilities:u16`.

For this schema: ID **0x00008601**, revision **1**. Capability bits: SD 1, RaceChrono 2, RS-485 4, USB 8, CAN2 16. A bit describes an implemented capability, not merely an unpopulated footprint. Unknown capability bits may be ignored. A fresh boot ID is generated at each logger boot; it is distinct from a persistent device serial number. Consumers invalidate old samples, counters, subscriptions and file IDs when it changes.

Send HELLO on attachment and periodically (suggested once per second) so a receiver joining an already-running stream can identify it. A consumer waits for a compatible HELLO before interpreting telemetry, then acquires catalog pages. Seeing a timestamp reset without a new HELLO also invalidates the session. Receiving arbitrary framed bytes is not proof of the correct schema.

### CHANNEL_CATALOG: 8-byte prefix plus up to ten 24-byte entries

Prefix `<HHHH>`: `schema_revision`, `total_entries`, `start_index`, `count`.

Entry `<HBBbBH16s>`:

| Field | Type | Meaning |
|---|---|---|
| channel_id | u16 | Stable ID; zero invalid |
| encoding | u8 | 1 = signed int32 fixed point; no floating-point payloads in v1 |
| unit | u8 | Unit enum in the reference code/header |
| decimal_exponent | i8 | Physical value = integer × 10^exponent; allowed −9 through +9 |
| source | u8 | OEM_CAN 1; ADC 2; GNSS 3; FLEX 4; SYSTEM 5; IMU 6 |
| expected_period_ms | u16 | Ceiling of nominal source period in milliseconds; monitoring hint, not exact sample spacing; zero means unspecified |
| name | char[16] | 1–15 printable ASCII characters, followed/padded by zero |

Assigned channel meanings:

| ID | Name | Unit | Exponent |
|---:|---|---|---:|
| 1 | rpm | rpm | 0 |
| 2 | oil_pressure | Pa | 0 |
| 3 | oil_temp | °C | −2 |
| 4 | coolant_temp | °C | −2 |
| 5 | throttle | % | −2 |
| 6 | brake_pressure | Pa | 0 |
| 7 | steering | degrees | −2 |
| 8 | vehicle_speed | m/s | −3 |
| 9 | gps_speed | m/s | −3 |
| 10 | ethanol | % | −2 |
| 11 | supply_voltage | V | −3 |
| 12 | latitude | degrees | −7 |
| 13 | longitude | degrees | −7 |
| 14 | altitude | m | −3 |
| 15 | hdop | dimensionless | −2 |
| 16 | satellites | count | 0 |
| 17 | oil_sensor_v | V | −3 |
| 18 | accel_x | m/s² | −3 |
| 19 | accel_y | m/s² | −3 |
| 20 | accel_z | m/s² | −3 |
| 21 | gyro_x | rad/s | −6 |
| 22 | gyro_y | rad/s | −6 |
| 23 | gyro_z | rad/s | −6 |
| 24 | aux1_v | V | −3 |
| 25 | aux2_v | V | −3 |
| 26 | aux3_v | V | −3 |
| 27 | sensor_exc_v | V | −3 |
| 28 | fuel_temp | °C | −2 |
| 29 | ethanol_faults | bit mask | 0 |
| 30 | gnss_fix_qual | count/code | 0 |
| 31 | uptime | s | 0 |
| 32 | brake_raw | count | 0 |

These assignments do not claim every source is present, every ASC message is decoded, or flex-fuel acquisition is implemented. The logger advertises only implemented channels, sets source cadence from the real acquisition configuration, and sends UNAVAILABLE when a configured source is absent. The default `CHANNELS` tuple defines the names/units with unspecified cadence. A changed meaning/unit for an existing ID requires a schema revision change. Do not infer channel units from a display preference such as psi.

The added unit enum values are m/s² 11, rad/s 12, seconds 13 and bit mask 14. IDs 18–23 use source IMU, 24–27 ADC, 28–29 FLEX, 30 GNSS, 31 SYSTEM and 32 OEM_CAN. IDs 1–17 retain their original meanings and wire metadata. This additive expansion is part of the unreleased schema revision 1.

#### Calibration and channel interpretation

- **Brake:** ID 6 is pressure in pascals only after the exact vehicle/message mapping and pressure scale have been established. An uncalibrated OEM number must never be published as VALID Pa. Use CONFIG_ERROR for a configured but unverified conversion, or omit that engineering channel; a missing configured source is UNAVAILABLE. Optional ID 32 carries a known decoded integer field without a pressure conversion. Its bit layout, vehicle applicability and source message must still be documented. It is not a complete raw CAN frame.
- **Analog:** IDs 17 and 24–26 are calibrated voltages at the corresponding sensor/input connector, after undoing any input-divider gain. ID 27 is the measured sensor-excitation rail, not an assumed constant 5 V. Omit it if no acquisition path exists. Converting ID 17 into pressure additionally requires the correct sensor part/range, transfer function and excitation assumptions; the codec cannot establish those facts.
- **IMU:** acceleration is the scaled accelerometer output in native sensor axes, without gravity subtraction; gyro values are angular rates in those same axes. These are not vehicle-frame or fused-motion channels. Declare the IMU model, axes/signs, full-scale settings and applied bias/scale calibration in the board/session metadata before interpreting cornering or braking axes. For example, `9810` is 9.810 m/s² and `-125000` is −0.125000 rad/s.
- **Flex fuel:** ID 28 is decoded fuel temperature, if supported. ID 29 uses project fault bits: signal lost 1, invalid/out-of-range signal 2, external device reporting a fault 4; all other bits are zero. It is a normalized diagnostic mask, not an arbitrary kit-specific error word. A valid mask of zero means the implemented fault checks found no fault; an unimplemented/unavailable monitor must not assert zero as valid. A detected fault may itself be a VALID diagnostic sample while ethanol/temperature values are SENSOR_FAULT or UNAVAILABLE as appropriate.
- **GNSS/system:** ID 30 retains the receiver's integer GGA fix-quality code; a valid diagnostic code 0 reports no fix and does not make position/speed valid. ID 31 is whole seconds since this logger boot, derived from its monotonic clock. The frame's `mono_us` remains the precise clock; uptime is optional convenience telemetry.

Preserve the mapping/calibration revision with recorded sessions. A display must not substitute a different scale based on a familiar channel name. QUALITY_ESTIMATED indicates a deliberate estimate in already established units; it cannot make an unknown calibration valid. The host codec validates encoding, not the truth of sensor calibration. Firmware is responsible for these source-validity decisions.

#### Scope of live data and recorded raw data

V1 defines decoded channel values and the lap/status messages below. It defines **no live raw-CAN frame message and no PPS/UTC-to-monotonic mapping message**. The numeric channel catalog is not a lossless bus recorder, and `mono_us` is not UTC. Subscribing to every channel does not promise every CAN frame or every source sample; publication may be slower than acquisition.

The stopped-mode LIST_FILES/READ_FILE codecs provide an opaque byte-transfer path for recorded raw CAN, IMU and timing data **only after** logger file-command execution and a documented SD record format exist. They do not implement that logging or prove such records exist. The eventual SD format needs bus/ID/DLC/data plus acquisition timestamps for raw CAN, GNSS UTC validity and any PPS clock anchors/uncertainty, and the relevant mapping/calibration metadata. A P4/SBC can then perform offline decoding against those files. Adding lossless live raw-bus or clock-map transport later requires explicit bounded message types and tests; neither is implicitly tunneled in SAMPLE_BATCH.

### SAMPLE_BATCH: 4-byte prefix plus up to 21 records

Prefix `<HH>`: `count:u16`, `reserved:u16=0`.

Each 12-byte `<HBBiI>` record contains `channel_id:u16`, `validity:u8`, `quality:u8`, `value:i32`, `age_us:u32`. There is at most one record for each channel ID within a batch. Twenty-one records exactly fill the 256-byte payload.

`age_us = frame.mono_us − acquisition_mono_us`. It describes the underlying sample, not the last time the cached value was retransmitted. A known age cannot exceed the frame's logger timestamp. `0xFFFFFFFF` means age unknown/too old to represent, and is not allowed for VALID samples. The age range is about 71.6 minutes; retain older timestamps in SD records instead of pretending this compact field is unbounded.

Validity: UNAVAILABLE 0, VALID 1, STALE 2, SENSOR_FAULT 3, CONFIG_ERROR 4. Quality bit 0 denotes an estimated value; other bits are zero. No numerical sentinel means “invalid”: the validity field is authoritative. Invalid pressure is not a numerical zero. STALE may retain the last value for a clearly marked diagnostic view, but must not appear as current telemetry.

Examples: oil pressure `345000` means 345 kPa; temperature `9250` means 92.50 °C; ethanol `8500` means 85.00%; speed `27778` means 27.778 m/s. Display-specific conversions happen after decoding.

### STATUS: 20 bytes, `<BBHIIII`

`logging_state:u8`, `sd_state:u8`, `health_flags:u16`, `can_rx_dropped:u32`, `sd_samples_dropped:u32`, `stream_frames_dropped:u32`, `sd_free_kib:u32`.

Logging states: STOPPED 0, RECORDING 1, ERROR 2. SD states: ABSENT 0, READY 1, FULL 2, IO_ERROR 3. Health bits: CAN receive active 1, valid GNSS fix 2, BLE connected 4, Monitor responsive 8, display-power fault 16. Counters are per boot and wrap modulo 2³². Free space is in 1024-byte units; when SD is not READY its value is not a usable capacity claim. Counter validity/session identity follows HELLO.

### MONITOR_LAP: 28 bytes, `<HHiiiiiI`

`monitor_flags:u16`, `valid_mask:u16`, `lap_number:i32`, `current_ms:i32`, `delta_ms:i32`, `previous_ms:i32`, `best_ms:i32`, `refresh_age_us:u32`.

Monitor flags: BLE-connected 1, configured 2, responsive 4, session-active 8. Set session-active only when actually established; connectivity alone does not establish it. Valid-mask bits 0–4 correspond to the five i32 fields in order. Ignore fields whose validity bit is clear. Delta is signed; other valid values are nonnegative.

`refresh_age_us` is the age of the last completed forced refresh of the requested Monitor set, relative to the frame timestamp, or AGE_UNKNOWN. RaceChrono returns changed values, so an unchanged best lap does not imply failure. Track per-field successful responses while completing a forced refresh; do not mark the whole set refreshed after the first response packet. These fields are app-derived and are not raw sensor acquisition timestamps. On disconnect/staleness, clear current lap/delta validity as appropriate and keep local sensor telemetry working.

The Rev1 sketch implements the Monitor registration and receive state machine. Live phone validation is pending. Official integration references: [DIY BLE API](https://github.com/aollin/racechrono-ble-diy-device/blob/master/README.md), [equation syntax](https://racechrono.com/support/equations), [identifiers](https://racechrono.com/support/equations/identifiers).

## Commands and acknowledgments

COMMAND prefix `<IHH>`: `request_id:u32`, `opcode:u16`, `body_len:u16`, followed by exactly that many bytes. The closed opcode set below is validated by `validate_command`. Unknown opcodes/configuration keys are rejected. There are no memory writes, arbitrary GPIO operations, firmware execution, filesystem paths, file deletion, or OEM CAN-transmit commands.

ACK prefix `<IHHHH>`: `request_id:u32`, `opcode:u16`, `status:u16`, `data_len:u16`, `reserved:u16=0`, followed by up to **244 data bytes**. ACK opcode may echo an unsupported numeric opcode when reporting UNSUPPORTED. Status codes: OK 0, BAD_REQUEST 1, BAD_STATE 2, NOT_FOUND 3, UNSUPPORTED 4, BUSY 5, DENIED 6, RANGE 7, INTERNAL 8. An error ACK does not contain successful read data.

| Opcode | Value | Body | Receiver behavior |
|---|---:|---|---|
| GET_STATUS | 1 | Empty | Reply with STATUS, RESPONSE flag |
| SUBSCRIBE | 2 | `period_ms:u16`, `count:u16`, `channel_ids:u16[count]` | ACK; 20–5000 ms; 1–64 unique IDs. `(0,0)` unsubscribes. Reject unsupported IDs |
| GET_CATALOG | 3 | `start_index:u16`, `count:u16` | Reply with CHANNEL_CATALOG, RESPONSE flag; count 1–10 |
| READ_FILE | 4 | `file_id:u32`, `offset:u64`, `length:u16` | STOPPED only; length 1–244; ACK data is the returned bytes |
| LIST_FILES | 5 | `cursor:u16`, `count:u16` | STOPPED only; count 1–5; ACK data is file-list page below |
| MARK_EVENT | `0x10` | `kind:u16=1`, then 0–64 UTF-8 bytes | RECORDING only; printable label; record a manual marker and ACK |
| SET_CONFIG | `0x11` | `key:u16`, `reserved:u16=0`, `value:i32` | Only display brightness key 1 (0–100%) or page key 2 (0–15); apply validated settings and ACK |
| POLL | `0x7F` | `window_us:u32`, `max_reply_wire_bytes:u16`, `reserved:u16=0` | Logger-to-display only; grants one RS-485 reply frame |

Configuration here does not modify pressure calibration, warning thresholds, CAN mappings, acquisition rate, or SD format. A separate reviewed maintenance mechanism can later add specific operations with explicit semantics. The reference validates format and policy. The embedded implementation executes the subset listed in INTEGRATION.md.

SUBSCRIBE replaces the requesting transport's previous channel set. A set larger than 21 is split across multiple SAMPLE_BATCH frames; each frame retains its own logger timestamp/sequence and each sample its actual acquisition age. No atomic snapshot across batches is implied. Each selected ID should be published once per requested period, subject to an accepted transport budget. Reject an unsustainable request with RANGE or BUSY; do not accept it and silently omit later IDs. USB and RS-485 subscriptions/queues are independent. The 64-ID command cap is distinct from the 21-record payload cap, so a host can request all 32 currently assigned channels. The Python reference validates this request. The embedded endpoint schedules the currently advertised channel set.

For file listings, cursor 0 begins the list. ACK data is `<HH>` next_cursor/count followed by count 44-byte `<IQ32s>` entries: file ID, size in bytes, printable ASCII name (1–31 chars, zero-terminated/padded). `next_cursor=0xFFFF` means end. File IDs are opaque and valid within the current stopped-session snapshot/boot. Do not interpret them as paths. READ_FILE returns a short read only at EOF; an empty OK result means EOF. An invalid file ID gives NOT_FOUND; offset beyond file end gives RANGE. Snapshot/file IDs are invalidated if logging restarts. Firmware must recheck STOPPED atomically when accessing storage; a host-side check alone does not enforce this.

GET_STATUS/CATALOG use their own response types because a catalog page can exceed the ACK data allowance. Allow only one outstanding such query per transport; its RESPONSE frame completes the request, and an error is returned as ACK. Other requests correlate by request_id. Use bounded timeouts/retries. A logger must deduplicate mutating requests by client/boot/request ID so retrying MARK_EVENT does not insert duplicate markers. Read and configuration bounds must still be checked by actual firmware at execution time, including unknown subscription IDs.

### RS-485 scheduler

The logger may transmit telemetry and replies while it owns the bus. The remote display never transmits spontaneously. After a valid POLL, it waits **200 µs** after the end of the poll's last stop bit, sends at most one complete frame within the advertised byte limit, then releases the driver. It must finish before the window ends, leaving 200 µs guard before the logger resumes. An idle display may remain silent or send an empty OK ACK matching the POLL. A queued display COMMAND uses its own request ID; the logger answers during its next bus ownership period.

At 250 kbaud 8N1, one byte takes 40 µs. Require:

`window_us >= 400 + max_reply_wire_bytes * 40`

The validator permits 40–283 reply bytes and a window at most 20,000 µs. Example: a 6000 µs window permits up to 128 bytes (5120 µs on wire plus guards). This is a protocol budget, not a promise that an unqualified FreeRTOS task meets it. Measure DE timing with the actual UART driver.

Start at 20 Hz for the full 32-channel catalog, or use a smaller selected set for a 50 Hz dash update. A 32-channel publication needs two sample frames, up to 445 wire bytes / 17.8 ms at 250 kbaud, before polls, status and guard times. Its sample traffic alone therefore occupies about 36% of the bus at 20 Hz and 89% at 50 Hz. Include all framing and reply windows in the accepted subscription budget. A client's queued command must also fit the granted reply-byte limit; the maximum 64-ID subscription needs a larger grant than the example 128-byte window.

No retransmission of every live sample is needed; newer data supersedes old data. Keep logging and acquisition queues independent from link queues. Raw CAN bus forwarding and large live SD transfers are not part of this dash link. USB is preferable for stopped-mode file reads.

## Integration outline

Transport decoder example, called whenever bytes arrive from a configured serial/USB transport:

```python
import rev1_codec as wire

decoder = wire.StreamDecoder()
session = None

def accept_bytes(received_bytes):
    global session
    for frame in decoder.feed(received_bytes):
        try:
            payload = wire.decode_payload(frame)
        except wire.ProtocolError:
            continue  # Also increment a payload error counter in a real client.
        if frame.message_type == wire.MessageType.HELLO:
            if (payload.schema_id, payload.schema_revision) != (wire.SCHEMA_ID, 1):
                session = None
                continue
            if session is None or session.boot_id != payload.boot_id:
                # Clear cached values/catalog, mark UI unavailable, request catalog.
                pass
            session = payload
        elif session is not None and frame.message_type == wire.MessageType.SAMPLE_BATCH:
            for sample in payload:
                if sample.validity == wire.Validity.VALID:
                    # Look up unit/exponent from the compatible catalog.
                    print(sample.channel_id, sample.value, sample.age_us)
```

Production consumers also need to check sequence gaps, monotonic regression, source age, and host arrival-time link timeout. A live stream that keeps retransmitting an old sample must show STALE; a disconnected stream must not freeze a safe-looking number. Suggested initial UI handling is degraded link at 250 ms and missing values at 1 s, with source-specific thresholds for slow channels. On reconnect call `decoder.reset()`, invalidate the session, and wait for HELLO. Do not use a queued backlog of old telemetry to animate a delayed “live” display.

`rev1_wire.h` structures are layout references. Validate framing/length/CRC first, then use byte accessors or copy individual fields safely. Unaligned struct casts and native-memory serialization are not portable even when `sizeof` matches. A C/P4 integration still needs its COBS stream parser, bounded buffers, scheduler, command execution, and SDK drivers.

## Golden vector and scope of verification

HELLO with sequence 1, monotonic time 1,000,000 µs, boot ID `0x0102030405060708`, schema `0x8601` revision 1 and capabilities 15:

```text
0653860101100101020101010440420f010101010b08070605040302010186010201020f057c533d8200
```

The JSON file also contains a sample batch for RPM and oil pressure. Keep these bytes fixed when porting: regenerating both expected and actual output with the same code would hide a shared serialization bug.

Tests cover fragmented reads at every boundary, byte-at-a-time and concatenated frames, known COBS vectors, CRC corruption and resynchronization, oversized input recovery, header/payload bounds, fixed golden bytes, signed sample limits/age/validity, catalog pagination, command policy, file restrictions and C layout/CRC agreement. They do not measure CAN acquisition, BLE coexistence, RaceChrono behavior, SD durability, physical RS-485 timing, USB role circuitry, or display power faults.


### Fractional-period sources

`expected_period_ms` is rounded up:400Hz oil uses3ms and208Hz IMU uses5ms as monitoring hints. These are not claims of333Hz or200Hz acquisition. Actual sample ages/timestamps remain authoritative; exact rate/clock metadata belongs in the session format. Do not generate timestamps by repeatedly adding the rounded period.
